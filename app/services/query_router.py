from typing import Dict, Any, List, Optional
from app.services.intent_classifier import IntentClassifier
from app.services.rag_service import RAGService
from app.services.database_agent import DatabaseAgent
from app.services.response_formatter import ResponseFormatter
from app.services.query_contextualizer import contextualize_query
from app.utils.logging import logger

class QueryRouter:
    def __init__(self):
        self.intent_classifier = IntentClassifier()
        self.rag_service = RAGService()
        self.db_agent = DatabaseAgent()
        self.formatter = ResponseFormatter()

    def route_query(self, question: str, history: Optional[List[Dict[str, str]]] = None, collection_name: Optional[str] = "legal_documents", top_k: Optional[int] = 5) -> Dict[str, Any]:
        """
        Main query orchestration point. Determines query intent and executes RAG, SQL, or both.
        """
        # Prune history to keep only the last 5 exchanges (last 10 messages)
        pruned_history = history[-10:] if history else []

        # Contextualize user question using the pruned history
        contextualized_question = contextualize_query(question, pruned_history)

        # Check for Mode 1: SQL Generation Mode
        is_sql_gen_mode = any(phrase in contextualized_question.lower() or phrase in question.lower() for phrase in ["generate sql", "write sql", "show sql", "give me sql", "sql query for", "sql query to"])
        
        if is_sql_gen_mode:
            logger.info("SQL Generation Mode detected. Generating SQL without execution.")
            sql, reasoning = self.db_agent.generate_sql(contextualized_question)
            if not sql:
                answer = f"⚠️ Could not generate a valid SQL query. Reasoning: {reasoning}"
            else:
                # Build copy-pasteable CLI prompt
                from app.utils.config import settings
                pw_part = f" -p\"{settings.mysql_password}\"" if settings.mysql_password else ""
                cli_command = f"mysql -h {settings.mysql_host} -u {settings.mysql_user}{pw_part} -D {settings.mysql_database} -e \"{sql};\""
                
                answer = (
                    f"### 📋 Generated SQL Query\n"
                    f"```sql\n"
                    f"{sql};\n"
                    f"```\n\n"
                    f"### 💻 Copy-Pasteable Command Line Prompt\n"
                    f"You can copy and run this directly in your command prompt (CMD):\n"
                    f"```cmd\n"
                    f"{cli_command}\n"
                    f"```\n\n"
                    f"### 🔍 Reasoning\n"
                    f"{reasoning}"
                )
                
            return {
                "answer": answer,
                "intent": "DATABASE_SQL",
                "sources": [],
                "db_results": {
                    "sql": sql,
                    "columns": [],
                    "rows": [],
                    "error": None
                },
                "follow_ups": [
                    "Can you run this query in Direct Database Mode?",
                    "How would we add sorting to this query?"
                ]
            }

        # 1. Classify intent
        intent = self.intent_classifier.classify_intent(contextualized_question)
        logger.info(f"Query Router classified intent as '{intent}' for query: '{contextualized_question}'")

        # 2. Execute corresponding path
        if intent == "GENERAL":
            # Delegate to existing RAGService since it has greeting and off-topic handlers
            logger.info("Routing query to RAGService for general chat/off-topic response.")
            rag_res = self.rag_service.answer_question(contextualized_question, pruned_history, top_k)
            return {
                "answer": rag_res["answer"],
                "intent": "GENERAL",
                "sources": [],
                "db_results": None,
                "follow_ups": rag_res.get("follow_ups", [])
            }

        elif intent == "DATABASE_SQL":
            logger.info("Routing query to Database Agent.")
            db_res = self.db_agent.query_database(contextualized_question)
            return {
                "answer": db_res["answer"],
                "intent": "DATABASE_SQL",
                "sources": [],
                "db_results": {
                    "sql": db_res["sql"],
                    "columns": db_res["columns"],
                    "rows": db_res["rows"],
                    "error": db_res["error"]
                },
                "follow_ups": [
                    "Can you generate the query for this?",
                    "How many records match this criteria in total?",
                    "Can you filter these results further?"
                ]
            }

        elif intent == "HYBRID":
            logger.info("Executing HYBRID flow (Retrieving from documents + querying database)...")
            
            # Step A: Run RAG search
            rag_res = {"answer": "No relevant documents found.", "sources": [], "follow_ups": []}
            try:
                rag_res = self.rag_service.answer_question(contextualized_question, pruned_history, top_k)
            except Exception as e:
                logger.error(f"RAG search failed in Hybrid flow: {str(e)}")
                
            # Step B: Run Database query
            db_res = {"sql": "", "columns": [], "rows": [], "answer": "", "error": "Database query not run."}
            try:
                db_res = self.db_agent.query_database(contextualized_question)
            except Exception as e:
                logger.error(f"Database query failed in Hybrid flow: {str(e)}")
                db_res["error"] = str(e)

            # Step C: Synthesize & Merge answers
            merged_answer = ""
            if not db_res.get("error") and db_res.get("rows"):
                logger.info("Synthesizing hybrid answer using LLM merger.")
                try:
                    merged_answer = self.formatter.merge_hybrid_responses(
                        question=contextualized_question,
                        rag_answer=rag_res["answer"],
                        rag_sources=rag_res.get("sources", []),
                        db_sql=db_res["sql"],
                        db_columns=db_res["columns"],
                        db_rows=db_res["rows"]
                    )
                except Exception as e:
                    logger.error(f"Failed to merge answers with LLM: {str(e)}. Falling back to simple append.")
                    
            if not merged_answer:
                # Fallback concatenation
                merged_answer = (
                    f"{rag_res['answer']}\n\n"
                    f"**Database Context:**\n{db_res['answer']}"
                )

            # Combine follow-ups
            follow_ups = rag_res.get("follow_ups", [])[:2]
            if db_res.get("sql"):
                follow_ups.append("Can we modify this database filter?")
            if len(follow_ups) < 3:
                follow_ups.append("What other legal acts are relevant?")
                
            return {
                "answer": merged_answer,
                "intent": "HYBRID",
                "sources": rag_res.get("sources", []),
                "db_results": {
                    "sql": db_res["sql"],
                    "columns": db_res["columns"],
                    "rows": db_res["rows"],
                    "error": db_res["error"]
                },
                "follow_ups": follow_ups
            }

        else: # DEFAULT / LEGAL_RAG
            logger.info("Routing query to standard RAGService.")
            rag_res = self.rag_service.answer_question(contextualized_question, pruned_history, top_k)
            return {
                "answer": rag_res["answer"],
                "intent": "LEGAL_RAG",
                "sources": rag_res["sources"],
                "db_results": None,
                "follow_ups": rag_res.get("follow_ups", [])
            }
