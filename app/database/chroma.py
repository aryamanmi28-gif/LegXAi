import os
from langchain_chroma import Chroma
from app.utils.config import settings
from app.utils.logging import logger

def get_vectorstore(embeddings, collection_name: str = "legal_documents") -> Chroma:
    """
    Returns an initialized Chroma vectorstore instance configured with the specified embeddings.
    """
    db_path = os.path.abspath(settings.chroma_db_dir)
    logger.info(f"Accessing Chroma VectorStore at: {db_path} with collection: {collection_name}")
    os.makedirs(db_path, exist_ok=True)
    return Chroma(
        persist_directory=db_path,
        embedding_function=embeddings,
        collection_name=collection_name
    )
