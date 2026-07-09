from typing import Dict, Any, List, Optional
from app.services.llm_router import get_routed_llm
from app.utils.logging import logger

class ResponseFormatter:
    def __init__(self):
        self.llm = get_routed_llm()

    def format_database_results(self, question: str, sql: str, columns: List[str], rows: List[List[Any]]) -> str:
        """
        Formats raw SQL results into a user-friendly, professional response.
        """
        if not rows:
            return "No matching records were found in the database for your query."

        # Format results as a markdown table
        markdown_table = self._build_markdown_table(columns, rows)
        
        system_prompt = (
            "You are a professional legal assistant and data analyst for LegXAI.\n"
            "Your task is to present database query results to the user in a clear, polished, and professional manner.\n"
            "Here is the database query results context:\n"
            f"User Question: {question}\n"
            f"Executed SQL: {sql}\n"
            f"Query Results:\n{markdown_table}\n\n"
            "Instructions:\n"
            "1. Write a clear, natural language summary of the results. You must formulate proper, complete sentences to explain what the results show.\n"
            "2. Underneath your explanation, include a neatly formatted Markdown table of the results.\n"
            "3. If there are many rows, summarize the key findings or list them clearly in a synthesized paragraph.\n"
            "4. Maintain a professional, neutral tone.\n"
            "5. Do not copy-paste or dump database elements directly without contextualizing them in proper sentences.\n"
            "6. Always add a disclaimer at the end: '*Note: This data is retrieved from the active database system. Information is for reference only.*'"
        )

        prompt = [
            ("system", system_prompt),
            ("human", "Please explain and format the database query results.")
        ]

        logger.info(f"Formatting database results for question: '{question}'")
        try:
            from langchain_core.prompts import ChatPromptTemplate
            from langchain_core.output_parsers import StrOutputParser
            
            chain = ChatPromptTemplate.from_messages(prompt) | self.llm | StrOutputParser()
            formatted_response = chain.invoke({}).strip()
            return formatted_response
        except Exception as e:
            logger.error(f"Error formatting database results with LLM: {str(e)}")
            # Fallback to standard Markdown table if LLM fails
            return f"Here is the query output:\n\n{markdown_table}"

    def merge_hybrid_responses(self, question: str, rag_answer: str, rag_sources: List[Dict[str, Any]], db_sql: str, db_columns: List[str], db_rows: List[List[Any]]) -> str:
        """
        Merges a RAG document answer and a SQL database answer into a single, seamless, professional response.
        """
        db_table = self._build_markdown_table(db_columns, db_rows) if db_rows else "No database records found."

        system_prompt = (
            "You are LegXAI, a professional hybrid AI legal assistant.\n"
            "You have just received answers from two separate search components for the user's question:\n"
            "1. RAG search (grounded document context details)\n"
            "2. Structured database query (SQL table search details)\n\n"
            "Your objective is to merge these answers naturally into a single, cohesive, authoritative, and professional legal analysis.\n\n"
            "--------------------------------------------------\n"
            f"User Question: {question}\n\n"
            f"RAG Document Answer:\n{rag_answer}\n\n"
            f"Database SQL Query: {db_sql}\n"
            f"Database Results:\n{db_table}\n"
            "--------------------------------------------------\n\n"
            "Formatting & Structured Rules:\n"
            "1. Start with a clear, direct summary answering the user's question by combining both document logic and database statistics/data.\n"
            "2. Create logical subsections (using Markdown headings) to separate the explanation, e.g., legal provisions vs. directories/lists.\n"
            "3. Render the database tables nicely within the response if database records exist.\n"
            "4. Cite section numbers and source documents from the RAG answer where appropriate.\n"
            "5. Maintain a polished, professional tone.\n"
            "6. Make sure the transition between RAG information and Database information is seamless and doesn't sound disjointed.\n"
            "7. CRITICAL RULE: Do not copy-paste raw text or sentences directly from the RAG answer or database outputs. You must fully synthesize all data and explain it in your own words using complete, cohesive, grammatically correct, and proper sentences."
        )

        prompt = [
            ("system", system_prompt),
            ("human", "Synthesize the RAG document analysis and SQL database results into a single cohesive response.")
        ]

        logger.info(f"Synthesizing hybrid responses for: '{question}'")
        try:
            from langchain_core.prompts import ChatPromptTemplate
            from langchain_core.output_parsers import StrOutputParser
            
            chain = ChatPromptTemplate.from_messages(prompt) | self.llm | StrOutputParser()
            synthesized_response = chain.invoke({}).strip()
            return synthesized_response
        except Exception as e:
            logger.error(f"Error merging hybrid responses with LLM: {str(e)}")
            # Fallback basic merge
            return (
                f"### ⚖️ Legal Document Context\n{rag_answer}\n\n"
                f"### 📊 Database Records (SQL: `{db_sql}`)\n{db_table}"
            )

    @staticmethod
    def _build_markdown_table(columns: List[str], rows: List[List[Any]]) -> str:
        """
        Helper method to construct a markdown table from columns and rows.
        """
        if not columns:
            return ""
        
        # Header
        header = "| " + " | ".join(columns) + " |"
        separator = "| " + " | ".join(["---"] * len(columns)) + " |"
        
        # Rows
        row_strings = []
        for row in rows:
            row_str = "| " + " | ".join(str(cell) if cell is not None else "NULL" for cell in row) + " |"
            row_strings.append(row_str)
            
        return "\n".join([header, separator] + row_strings)
