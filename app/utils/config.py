import os
from pydantic_settings import BaseSettings, SettingsConfigDict

from typing import Optional

# Always resolve .env relative to project root (parent of app/)
_BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_ENV_FILE = os.path.join(_BASE_DIR, ".env")

class Settings(BaseSettings):
    openai_api_key: Optional[str] = None
    groq_api_key: Optional[str] = None
    google_api_key: Optional[str] = None
    chroma_db_dir: str = "chroma_db"
    model_name: str = "gpt-4o-mini"
    embedding_model_name: str = "local"
    chunk_size: int = 1000
    chunk_overlap: int = 200
    log_level: str = "INFO"
    host: str = "0.0.0.0"
    port: int = 8000

    # MySQL Configuration
    mysql_host: str = "localhost"
    mysql_port: int = 3306
    mysql_user: str = "root"
    mysql_password: str = ""
    mysql_database: str = "LegXAI"

    model_config = SettingsConfigDict(
        env_file=_ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()
