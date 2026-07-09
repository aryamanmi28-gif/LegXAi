from app.services.llm_router import get_routed_llm
from app.utils.logging import logger

class IntentClassifier:
    def __init__(self):
        self.llm = get_routed_llm()

    def classify_intent(self, question: str) -> str:
        """
        Classifies the user query into: LEGAL_RAG, DATABASE_SQL, HYBRID, or GENERAL.
        """
        system_prompt = (
            "You are a routing helper for an AI legal assistant named LegXAI.\n"
            "Your task is to classify the user's query into exactly one of the following categories:\n\n"
            "1. 'LEGAL_RAG': Questions about legal knowledge, statutes, articles, laws, constitutions, or case rulings "
            "that require consulting unstructured legal reference books, documents, or PDF text. (e.g., 'What is Article 21?', 'Explain Section 302 of the IPC').\n"
            "2. 'DATABASE_SQL': Questions asking for structured directories, statistics, facts, or attributes stored "
            "in database tables (such as lists of lawyers, court locations, crime counts/statistics, cases, act metadata). "
            "(e.g., 'Show lawyers in Delhi', 'List crime statistics for robbery in 2024', 'What tables are in the database?', 'Search lawyers specializing in criminal law in Bangalore').\n"
            "3. 'HYBRID': Questions that require both explaining legal concepts/knowledge (RAG) AND querying structured records, lists, "
            "or statistics (Database) in the same query. (e.g., 'What is Section 302 and who are the best criminal lawyers in Delhi?', 'Explain the laws on robbery and show crime statistics for Bangalore').\n"
            "4. 'GENERAL': General conversational greetings, casual chat, off-topic questions, or pleasantries. "
            "(e.g., 'Hello', 'Hi', 'How are you?', 'Who are you?', 'What is the weather today?').\n\n"
            "Respond with ONLY the classification key: LEGAL_RAG, DATABASE_SQL, HYBRID, or GENERAL.\n"
            "Do not include any other explanations, formatting, or tokens."
        )

        prompt = [
            ("system", system_prompt),
            ("human", f"Query: '{question}'")
        ]

        logger.info(f"Classifying intent for query: '{question}'")
        try:
            from langchain_core.prompts import ChatPromptTemplate
            from langchain_core.output_parsers import StrOutputParser
            
            chain = ChatPromptTemplate.from_messages(prompt) | self.llm | StrOutputParser()
            res = chain.invoke({}).strip().upper()
            
            logger.info(f"Classifier raw output: '{res}'")
            
            # Extract intent
            for category in ["LEGAL_RAG", "DATABASE_SQL", "HYBRID", "GENERAL"]:
                if category in res:
                    return category
                    
            # Fallback based on simple rule-matching if LLM output is noisy
            q_clean = question.lower().strip()
            if any(greet in q_clean for greet in ["hello", "hi", "hey", "how are you", "who are you"]):
                return "GENERAL"
                
            return "LEGAL_RAG"
        except Exception as e:
            logger.warning(f"LLM intent classification failed: {str(e)}. Defaulting to LEGAL_RAG.")
            return "LEGAL_RAG"
