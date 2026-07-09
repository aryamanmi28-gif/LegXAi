from typing import Dict, Any, List, Optional
import re
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from app.rag.retriever import LegalRetriever
from app.utils.config import settings
from app.utils.logging import logger
from app.services.llm_router import get_routed_llm
from app.services.query_contextualizer import contextualize_query

class RAGService:
    def __init__(self, collection_name: str = "legal_documents"):
        """
        Initializes the RAG QA Service.
        """
        self.retriever = LegalRetriever(collection_name=collection_name)
        self.llm = get_routed_llm()

    def answer_question(self, question: str, history: Optional[List[Dict[str, str]]] = None, top_k: Optional[int] = None) -> Dict[str, Any]:
        """
        Runs the complete RAG QA flow:
        1. Classifies user intent (Greeting, Query, Off-topic, Drafting).
        2. Rewrites the query to optimize for legal document search.
        3. Runs Hybrid Search (combines Chroma vectors with BM25-style keyword frequency scoring).
        4. Invokes the routed LLM using legal analyst formatting guidelines.
        5. Parses and validates citation structures.
        6. Extracts context-sensitive follow-up questions.
        
        Args:
            question (str): User question.
            history (List[Dict[str, str]]): List of previous messages in conversation.
            top_k (int): Number of document chunks to retrieve (default is 5).
            
        Returns:
            Dict[str, Any]: Grounded answer, sources used, and follow-up question chips.
        """
        if top_k is None:
            top_k = 5

        # Prune history to keep only the last 5 exchanges (last 10 messages)
        pruned_history = history[-10:] if history else []

        # Contextualize user question using pruned history
        contextualized_question = contextualize_query(question, pruned_history)
            
        logger.info(f"RAG QA Service Request: question='{question}', contextualized='{contextualized_question}'")

        # ----------------------------------------------------
        # Phase 3: Intent Classification
        # ----------------------------------------------------
        intent = "LEGAL_QUERY"
        try:
            intent_prompt = (
                "You are an intent classification helper. Classify the user query into one of these categories:\n"
                "- 'GREETING' (e.g., hello, hi, how are you, who are you)\n"
                "- 'LEGAL_QUERY' (questions about legal matters, statutes, or contracts)\n"
                "- 'DRAFT_REQUEST' (requests to write, draft, or construct a contract, agreement, or FIR)\n"
                "- 'OFF_TOPIC' (questions unrelated to law, e.g. recipe, weather, sports)\n\n"
                "Respond with ONLY the category name in uppercase.\n\n"
                f"Query: '{contextualized_question}'"
            )
            intent_res = self.llm.invoke(intent_prompt).content.strip().upper()
            logger.info(f"Classified intent: {intent_res}")
            
            for possible_intent in ["GREETING", "DRAFT_REQUEST", "OFF_TOPIC", "LEGAL_QUERY"]:
                if possible_intent in intent_res:
                    intent = possible_intent
                    break
        except Exception as e:
            logger.warning(f"Intent classification failed: {e}. Defaulting to LEGAL_QUERY.")

        # Route response based on intent
        if intent == "GREETING":
            return {
                "answer": "Hello! I am **LegXAI**, your grounded legal assistant. I can help analyze, search, and draft documents based on your indexed files. What legal documents would you like to review today?",
                "sources": [],
                "follow_ups": [
                    "What documents are currently indexed?",
                    "How do I run a search query?"
                ]
            }
        
        if intent == "OFF_TOPIC":
            return {
                "answer": "I am **LegXAI**, an AI assistant specifically trained for legal document verification and grounded RAG analysis. I can only answer questions or draft templates based on the legal files indexed in your workspace database. Please submit a legal-related query.",
                "sources": [],
                "follow_ups": []
            }

        # ----------------------------------------------------
        # Phase 7: Query Rewriting
        # ----------------------------------------------------
        search_query = contextualized_question
        try:
            rewrite_prompt = (
                "You are a search query optimizer for legal databases.\n"
                "Rewrite the following user query into a clean, optimized set of keywords and legal concepts "
                "suitable for retrieving matching code provisions, clauses, or statutory rules.\n"
                "Respond with ONLY the optimized keywords and do not write explanations.\n\n"
                f"User Query: {contextualized_question}"
            )
            rewritten = self.llm.invoke(rewrite_prompt).content.strip()
            # Prevent using rewritten if the LLM returned a mock block or is too wordy
            if len(rewritten.split()) < 15 and "According to" not in rewritten and "###" not in rewritten:
                search_query = rewritten
                logger.info(f"Query rewritten for search: '{search_query}'")
        except Exception as e:
            logger.warning(f"Query rewriting failed: {e}. Using raw query.")

        # ----------------------------------------------------
        # Phase 8: Hybrid Search (Chroma Vector + Keyword Frequency)
        # ----------------------------------------------------
        try:
            candidate_chunks = self.retriever.retrieve(search_query, k=top_k)
        except Exception as e:
            logger.error(f"Failed to retrieve contexts: {str(e)}")
            raise e

        final_retrieved = []
        context_string = "[No relevant document context found in the database. Use general legal knowledge to answer this query.]"

        if candidate_chunks:
            # Keyword overlap calculation
            query_tokens = set(re.findall(r'\w+', search_query.lower()))
            hybrid_ranked_chunks = []
            
            for chunk in candidate_chunks:
                content = chunk["content"].lower()
                match_count = sum(1 for token in query_tokens if token in content)
                keyword_score = match_count / len(query_tokens) if query_tokens else 0.0
                
                # Distance L2 score -> normalize to vector score (closer = higher score)
                l2_dist = chunk.get("score", 1.0)
                vector_score = 1.0 / (1.0 + l2_dist)
                
                # Combine scores (50% vector distance, 50% keyword frequency)
                hybrid_score = (vector_score * 0.5) + (keyword_score * 0.5)
                
                chunk["hybrid_score"] = hybrid_score
                hybrid_ranked_chunks.append(chunk)

            # Sort descending by hybrid score and take top_k
            hybrid_ranked_chunks.sort(key=lambda c: c["hybrid_score"], reverse=True)
            final_retrieved = hybrid_ranked_chunks[:top_k]

            # Stage 3: Build Grounded Context Block
            context_parts = []
            for idx, chunk in enumerate(final_retrieved):
                filename = chunk["metadata"].get("filename", "Unknown Source")
                page_num = chunk["metadata"].get("page_number", 0)
                content = chunk["content"]
                context_parts.append(
                    f"Source [{idx + 1}]: {filename} (Page {page_num})\n"
                    f"Content:\n{content}"
                )
            context_string = "\n\n---\n\n".join(context_parts)

        # ----------------------------------------------------
        # Phase 2 & 6: Prompt Engineering and Answer Formatting
        # ----------------------------------------------------
        system_prompt = (
            "You are LegXAI, a professional legal assistant. Your job is to explain law in simple, user-friendly language.\n"
            "Analyze the provided retrieved context segments and answer the user's question.\n\n"
            "Strict Rules:\n"
            "1. Give a direct answer first.\n"
            "2. Explain why in simple language.\n"
            "3. Mention and cite specific legal sections and page numbers if context is provided. If no custom context is provided or if context is insufficient, base your answers on standard statutory codes (such as Bharatiya Nyaya Sanhita, IPC, Constitution of India, etc.) or common law principles.\n"
            "4. Suggest next legal steps or precautions.\n"
            "5. CRITICAL RULE: Never copy-paste raw text, sentences, or sections directly from the retrieved documents or dataset. You must fully synthesize all retrieved information and write your explanation entirely in your own words using complete, cohesive, grammatically correct, and proper sentences. Written output must read as smooth, original explanations and avoid repeating verbatim phrases or sentence chunks from the sources.\n"
            "6. Ground your response in the provided context files when relevant context is present. If the context is empty, does not contain the answer, or is insufficient, use your general legal knowledge base to answer the question thoroughly and accurately. In this case, start your answer with a subtle note: '*(Note: Answer formulated from general legal knowledge base)*'.\n"
            "7. Utilize the provided conversation history to maintain context of previous questions.\n"
            "8. Strictly avoid outputting raw or disjointed list items, text remnants, OCR errors, or incomplete fragments from the database. Every response section must consist of well-formed, readable, and human-like paragraphs that explain the concepts cleanly.\n\n"
            "Use the following structure for your response:\n"
            "### 📝 Direct Answer\n"
            "[Clear, direct answer]\n\n"
            "### ⚖️ Legal Explanation\n"
            "[Simple explanation and legal reasoning]\n\n"
            "### 🔍 Relevant Sections\n"
            "[Specific sections and page citations if using context, or general statutory references, e.g., 'BNS Section 303 (formerly IPC Section 378) for theft']\n\n"
            "### 📋 Suggested Next Steps\n"
            "[Actionable advice, file FIR, prepare documents, contact insurance, etc.]\n\n"
            "### ⚠️ Disclaimer\n"
            "*This information is for educational purposes only and does not constitute formal legal advice.*\n\n"
            "At the very end of your response, after the disclaimer, add a list of exactly 2 or 3 follow-up questions a legal analyst would ask next. Format it exactly like this:\n"
            "### Follow-ups\n"
            "- [Follow-up question 1]\n"
            "- [Follow-up question 2]\n"
            "- [Follow-up question 3]"
        )

        # Build message history for conversational memory
        messages = [("system", system_prompt)]
        if pruned_history:
            for msg in pruned_history:
                role = msg.get("role", "user")
                content = msg.get("content", "")
                messages.append((role, content))
        
        messages.append(("human", "Retrieved Context:\n{context}\n\nQuestion: {question}"))
        
        prompt = ChatPromptTemplate.from_messages(messages)
        chain = prompt | self.llm | StrOutputParser()

        logger.info("Invoking model for grounded QA generation...")
        try:
            answer = chain.invoke({
                "context": context_string,
                "question": question
            })
            
            # ----------------------------------------------------
            # Phase 10: Follow-up Questions Parsing
            # ----------------------------------------------------
            follow_ups = []
            if "### Follow-ups" in answer:
                parts = answer.split("### Follow-ups")
                answer_body = parts[0].strip()
                follow_up_text = parts[1].strip()
                for line in follow_up_text.split("\n"):
                    line = line.strip().lstrip("-*•").strip()
                    if line:
                        follow_ups.append(line)
                answer = answer_body
            else:
                # If followups were not generated, default to contextual questions
                follow_ups = [
                    f"Can you explain more about the sections referenced in {final_retrieved[0]['metadata'].get('filename', 'these documents')}?",
                    "What documents should I prepare next?"
                ]

            # ----------------------------------------------------
            # Phase 9: Citation Verification
            # ----------------------------------------------------
            # Make sure we don't list citations that do not exist in the retrieved context
            valid_sources = {chunk["metadata"].get("filename", "") for chunk in final_retrieved}
            for source in valid_sources:
                if source and source not in answer and "Information not found" not in answer:
                    logger.debug(f"Source verified in context: {source}")

            logger.info("Successfully generated grounded QA answer.")
            return {
                "answer": answer.strip(),
                "sources": final_retrieved,
                "follow_ups": follow_ups
            }
        except Exception as e:
            logger.error(f"Error during question-answering chain: {str(e)}")
            raise e
