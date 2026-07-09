import re
from typing import Optional, Tuple
from app.services.llm_router import get_routed_llm
from app.utils.logging import logger

class SQLGenerator:
    def __init__(self):
        self.llm = get_routed_llm()

    def generate_sql(self, question: str, schema_info: str) -> Tuple[str, str]:
        """
        Translates natural language to SQL based on dynamic schema.
        Returns a tuple of (sql_query, reasoning).
        """
        # Define prompt to convert natural language to MySQL SELECT query
        system_prompt = (
            "You are a professional database analyst and SQL writer for LegXAI.\n"
            "Your task is to translate natural language questions into clean, valid, standard MySQL SELECT queries.\n"
            "Here is the database schema information containing the tables and their columns:\n"
            "--------------------------------------------------\n"
            f"{schema_info}\n"
            "--------------------------------------------------\n\n"
            "Strict SQL Generation Rules:\n"
            "1. ONLY generate read-only queries (SELECT, SHOW, DESCRIBE).\n"
            "2. Never use DROP, DELETE, UPDATE, INSERT, ALTER, TRUNCATE, CREATE, or REPLACE. If a query requires editing data, respond with a statement explaining that write operations are not allowed.\n"
            "3. Ensure the SQL code is correct for MySQL syntax.\n"
            "4. Return the response in a structured XML format EXACTLY like below:\n"
            "<sql_response>\n"
            "  <reasoning>Explain the database tables and columns used to answer this query.</reasoning>\n"
            "  <sql>SELECT ...</sql>\n"
            "</sql_response>\n\n"
            "Do NOT wrap the SQL query in markdown blocks (like ```sql) inside the xml tags.\n"
            "Do NOT write any extra text outside the <sql_response> tags."
        )

        prompt = [
            ("system", system_prompt),
            ("human", f"Translate this question into a safe MySQL query: '{question}'")
        ]

        logger.info(f"Generating SQL for question: '{question}'")
        try:
            from langchain_core.prompts import ChatPromptTemplate
            from langchain_core.output_parsers import StrOutputParser
            
            chain = ChatPromptTemplate.from_messages(prompt) | self.llm | StrOutputParser()
            response_text = chain.invoke({}).strip()
            
            logger.info(f"SQL Generator Response:\n{response_text}")
            
            # Parse XML response
            sql_match = re.search(r'<sql>([\s\S]*?)</sql>', response_text)
            reasoning_match = re.search(r'<reasoning>([\s\S]*?)</reasoning>', response_text)
            
            sql = sql_match.group(1).strip() if sql_match else ""
            reasoning = reasoning_match.group(1).strip() if reasoning_match else "Generated SQL query based on database schema."
            
            # Clean SQL from any accidental markdown wraps
            sql = re.sub(r'^```sql\s*', '', sql, flags=re.IGNORECASE)
            sql = re.sub(r'\s*```$', '', sql)
            sql = sql.strip().rstrip(';')  # mysql connector runs better without trailing semicolons in some versions
            
            # Validate
            if not self.validate_sql(sql):
                logger.warning(f"Generated SQL failed safety check: {sql}")
                return "", "The generated SQL query contains unsafe modification commands or is not a read-only SELECT query."
                
            return sql, reasoning
            
        except Exception as e:
            logger.error(f"Error generating SQL: {str(e)}")
            return "", f"Error generating SQL query: {str(e)}"

    @staticmethod
    def validate_sql(sql: str) -> bool:
        """
        Validates the SQL to ensure it is a safe, read-only SELECT query.
        """
        if not sql:
            return False
            
        # Remove comments to avoid hidden keywords
        cleaned = re.sub(r'(--.*)|(/\*[\s\S]*?\*/)', '', sql).upper()
        
        # Forbidden modification keywords
        forbidden = ["DROP", "DELETE", "UPDATE", "INSERT", "ALTER", "TRUNCATE", "CREATE", "REPLACE", "GRANT", "REVOKE"]
        for word in forbidden:
            pattern = r'\b' + re.escape(word) + r'\b'
            if re.search(pattern, cleaned):
                logger.warning(f"Unsafe keyword detected: '{word}' in query '{sql}'")
                return False
                
        # Ensure it starts with select/show/describe/with
        stripped = cleaned.strip()
        allowed_starts = ["SELECT", "WITH", "SHOW", "DESCRIBE", "EXPLAIN"]
        if not any(stripped.startswith(start) for start in allowed_starts):
            logger.warning(f"Query does not start with an allowed keyword. Query: '{sql}'")
            return False
            
        return True
