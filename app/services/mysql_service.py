import time
from typing import List, Dict, Any, Tuple, Optional
import mysql.connector
from mysql.connector import pooling
from app.utils.config import settings
from app.utils.logging import logger

class MySQLService:
    _instance = None
    _pool: Optional[pooling.MySQLConnectionPool] = None

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super(MySQLService, cls).__new__(cls, *args, **kwargs)
        return cls._instance

    def __init__(self):
        # Prevent re-initialization if pool already exists
        if self._pool is not None:
            return
        
        self.host = settings.mysql_host
        self.port = settings.mysql_port
        self.user = settings.mysql_user
        self.password = settings.mysql_password
        self.database = settings.mysql_database
        
        self._initialize_pool()

    def _initialize_pool(self) -> None:
        """
        Initializes the MySQL connection pool.
        """
        db_config = {
            "host": self.host,
            "port": self.port,
            "user": self.user,
            "password": self.password,
            "database": self.database,
            "charset": "utf8mb4",
            "collation": "utf8mb4_general_ci"
        }
        try:
            logger.info(f"Initializing MySQL Connection Pool (Host: {self.host}:{self.port}, User: {self.user}, Database: {self.database})")
            self._pool = pooling.MySQLConnectionPool(
                pool_name="legxai_pool",
                pool_size=5,
                pool_reset_session=True,
                **db_config
            )
            logger.info("MySQL Connection Pool initialized successfully.")
        except Exception as e:
            logger.error(f"Failed to initialize MySQL connection pool: {str(e)}")
            self._pool = None

    def connect(self) -> mysql.connector.connection.MySQLConnection:
        """
        Retrieves a connection from the pool. Re-initializes pool if necessary.
        """
        if self._pool is None:
            self._initialize_pool()
            if self._pool is None:
                raise mysql.connector.Error(
                    msg="Database connection pool is not initialized. Please verify if the MySQL service is running.",
                    errno=2003
                )
        try:
            return self._pool.get_connection()
        except mysql.connector.Error as e:
            logger.error(f"Error getting connection from pool: {str(e)}")
            # If connection issue, try resetting pool
            if e.errno in (2003, 2006, 2013):
                logger.info("Attempting to re-initialize connection pool...")
                self._initialize_pool()
                if self._pool:
                    return self._pool.get_connection()
            raise e

    def execute_query(self, query: str, params: Optional[Tuple[Any, ...]] = None) -> Tuple[List[str], List[List[Any]]]:
        """
        Executes a SELECT query and returns the column names and result rows.
        
        Args:
            query (str): SQL SELECT query.
            params (Tuple): Query parameters.
            
        Returns:
            Tuple[List[str], List[List[Any]]]: Columns list and rows list.
        """
        start_time = time.time()
        conn = None
        cursor = None
        try:
            conn = self.connect()
            cursor = conn.cursor()
            
            logger.info(f"Executing SQL Query: {query} | Params: {params}")
            cursor.execute(query, params or ())
            
            # Fetch results
            rows = cursor.fetchall()
            columns = [desc[0] for desc in cursor.description] if cursor.description else []
            
            execution_time = (time.time() - start_time) * 1000
            logger.info(f"SQL Execution completed in {execution_time:.2f}ms. Returned {len(rows)} rows.")
            
            # Map elements to standard python types for JSON serialization
            serializable_rows = []
            for row in rows:
                serializable_rows.append(list(row))
                
            return columns, serializable_rows

        except mysql.connector.Error as e:
            logger.error(f"Database error executing query: {str(e)}")
            raise e
        except Exception as e:
            logger.error(f"Unexpected error executing query: {str(e)}")
            raise e
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()  # Returns connection to pool

    def get_tables(self) -> List[str]:
        """
        Returns a list of all tables in the database.
        """
        try:
            cols, rows = self.execute_query("SHOW TABLES;")
            return [row[0] for row in rows]
        except Exception as e:
            logger.error(f"Error fetching tables: {str(e)}")
            return []

    def get_schema(self) -> Dict[str, List[Dict[str, str]]]:
        """
        Inspects the database schema dynamically and returns a mapping from table names
        to lists of column descriptions (column_name, data_type).
        """
        schema: Dict[str, List[Dict[str, str]]] = {}
        try:
            query = """
                SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE, COLUMN_KEY
                FROM INFORMATION_SCHEMA.COLUMNS
                WHERE TABLE_SCHEMA = %s
                ORDER BY TABLE_NAME, ORDINAL_POSITION;
            """
            cols, rows = self.execute_query(query, (self.database,))
            for row in rows:
                table_name = row[0]
                column_name = row[1]
                data_type = row[2]
                key_type = row[3]
                
                if table_name not in schema:
                    schema[table_name] = []
                    
                schema[table_name].append({
                    "column_name": column_name,
                    "data_type": data_type,
                    "key_type": key_type
                })
            
            # If no schema returned and tables exist, fall back to basic DESCRIBE for each table
            if not schema:
                tables = self.get_tables()
                for table in tables:
                    schema[table] = []
                    _, desc_rows = self.execute_query(f"DESCRIBE `{table}`")
                    for r in desc_rows:
                        schema[table].append({
                            "column_name": r[0],
                            "data_type": str(r[1]),
                            "key_type": r[3]
                        })
            
            return schema
        except Exception as e:
            logger.error(f"Error discovering schema: {str(e)}")
            return {}

    def get_schema_formatted(self) -> str:
        """
        Formats the dynamic database schema into a readable text block for LLM prompts.
        """
        schema = self.get_schema()
        if not schema:
            return "No tables or columns discovered in the database."
            
        formatted = []
        for table_name, columns in schema.items():
            formatted.append(f"Table: {table_name}")
            col_strings = []
            for col in columns:
                key_str = f" ({col['key_type']})" if col['key_type'] else ""
                col_strings.append(f"  - {col['column_name']}: {col['data_type']}{key_str}")
            formatted.extend(col_strings)
            formatted.append("")  # Empty line separator
            
        return "\n".join(formatted)

    def close(self) -> None:
        """
        Closes all connections in the pool.
        """
        if self._pool:
            logger.info("Closing MySQL connection pool...")
            # MySQLConnectionPool doesn't have a direct close() method in all library versions, 
            # but we can dereference it and set it to None.
            self._pool = None
