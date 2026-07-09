import time
from typing import Dict, Any, List, Tuple, Optional
import mysql.connector
from app.services.mysql_service import MySQLService
from app.services.sql_generator import SQLGenerator
from app.services.response_formatter import ResponseFormatter
from app.utils.logging import logger

class DatabaseAgent:
    def __init__(self):
        self.db_service = MySQLService()
        self.sql_generator = SQLGenerator()
        self.formatter = ResponseFormatter()
        self._schema_cache: Optional[str] = None
        self._schema_timestamp: float = 0.0
        self._cache_ttl = 300.0  # cache schema for 5 minutes

    def get_schema_info(self, force_refresh: bool = False) -> str:
        """
        Retrieves the formatted schema info, using local cache if valid.
        """
        now = time.time()
        if force_refresh or not self._schema_cache or (now - self._schema_timestamp > self._cache_ttl):
            try:
                logger.info("Discovering database schema for prompt injection...")
                self._schema_cache = self.db_service.get_schema_formatted()
                self._schema_timestamp = now
            except Exception as e:
                logger.error(f"Error refreshing database schema cache: {str(e)}")
                if not self._schema_cache:
                    self._schema_cache = "No schema loaded due to database connection issue."
        return self._schema_cache

    def generate_sql(self, question: str) -> Tuple[str, str]:
        """
        Generates SQL without execution.
        """
        schema_info = self.get_schema_info()
        sql, reasoning = self.sql_generator.generate_sql(question, schema_info)
        return sql, reasoning

    def query_database(self, question: str) -> Dict[str, Any]:
        """
        Translates query to SQL, executes it, and formats the response.
        """
        start_time = time.time()
        sql = ""
        reasoning = ""
        columns: List[str] = []
        rows: List[List[Any]] = []
        formatted_answer = ""
        error_msg = None
        execution_time_ms = 0.0

        try:
            # 1. SQL Generation
            sql, reasoning = self.generate_sql(question)
            if not sql:
                raise ValueError(f"Could not generate a valid SQL query. Reasoning: {reasoning}")

            # Double-check SQL safety
            if not SQLGenerator.validate_sql(sql):
                sql = ""
                raise ValueError("Security violation: Generated SQL query failed safety verification checks.")

            # 2. SQL Execution
            exec_start = time.time()
            columns, rows = self.db_service.execute_query(sql)
            execution_time_ms = (time.time() - exec_start) * 1000

            # 3. Response Formatting
            formatted_answer = self.formatter.format_database_results(question, sql, columns, rows)

        except mysql.connector.Error as e:
            error_msg = f"Database Execution Error: {e.msg} (Code: {e.errno})"
            logger.error(f"MySQL error during database agent execution: {error_msg}")
            formatted_answer = self._get_friendly_error_message(e)
            
        except ValueError as e:
            error_msg = str(e)
            logger.error(f"Validation/Generation error in database agent: {error_msg}")
            formatted_answer = f"⚠️ **Query Processing Error**\n\n{error_msg}"
            
        except Exception as e:
            error_msg = f"Unexpected Error: {str(e)}"
            logger.error(f"Unexpected error in database agent: {error_msg}")
            formatted_answer = "⚠️ **An unexpected system error occurred** while fetching database records. Please try again later."

        # 4. Structured Logging
        total_time_ms = (time.time() - start_time) * 1000
        self._log_transaction(
            question=question,
            sql=sql,
            execution_time_ms=execution_time_ms,
            total_time_ms=total_time_ms,
            rows_count=len(rows),
            error=error_msg
        )

        return {
            "sql": sql,
            "columns": columns,
            "rows": rows,
            "answer": formatted_answer,
            "error": error_msg
        }

    def _get_friendly_error_message(self, error: mysql.connector.Error) -> str:
        """
        Converts raw MySQL errors into user-friendly diagnostic messages.
        """
        # Common MySQL Error numbers
        # 1146: Table doesn't exist
        # 1054: Unknown column
        # 2003: Can't connect to MySQL server
        # 1064: SQL syntax error
        
        errno = error.errno
        msg = error.msg
        
        if errno == 1146:
            return "⚠️ **Table Not Found**\n\nThe query referenced a table that does not exist in the database. Our schema might need refreshing."
        elif errno == 1054:
            return f"⚠️ **Column Not Found**\n\n{msg}. Please make sure you are asking about valid directory attributes."
        elif errno == 2003 or errno == 2002:
            return "⚠️ **Connection Failure**\n\nCould not connect to the MySQL database server. Please ensure the MySQL database service is running and accessible."
        elif errno == 1064:
            return "⚠️ **Database Query Format Error**\n\nThe system encountered a syntax parsing issue while generating the database instruction."
        
        return f"⚠️ **Database Query Failed**\n\n{msg} (Error Code: {errno})"

    def _log_transaction(self, question: str, sql: str, execution_time_ms: float, total_time_ms: float, rows_count: int, error: Optional[str]) -> None:
        """
        Logs complete details of a database transaction.
        """
        log_message = (
            "\n----- DATABASE TRANSACTION LOG -----\n"
            f"User Question  : {question}\n"
            f"Generated SQL  : {sql}\n"
            f"DB Exec Time   : {execution_time_ms:.2f}ms\n"
            f"Total Agent Time: {total_time_ms:.2f}ms\n"
            f"Rows Returned  : {rows_count}\n"
            f"Status         : {'FAILED' if error else 'SUCCESS'}\n"
        )
        if error:
            log_message += f"Error Details  : {error}\n"
        log_message += "------------------------------------"
        logger.info(log_message)
