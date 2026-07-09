import os
import shutil
import pytest
from unittest.mock import MagicMock, patch

# Force test configurations
os.environ["OPENAI_API_KEY"] = "sk-test-key-openai-123"
os.environ["GROQ_API_KEY"] = "gsk-test-key-groq-123"
os.environ["CHROMA_DB_DIR"] = "test_chroma_db"
os.environ["LOG_LEVEL"] = "WARNING"
os.environ["EMBEDDING_MODEL_NAME"] = "text-embedding-3-small"

from app.utils.config import settings

@pytest.fixture(scope="session", autouse=True)
def setup_test_dirs():
    """
    Setup clean temporary database and upload directories for tests, cleaning up after execution.
    """
    test_db_dir = os.path.abspath(settings.chroma_db_dir)
    test_upload_dir = os.path.abspath("test_legal_documents")
    
    for folder in [test_db_dir, test_upload_dir]:
        if os.path.exists(folder):
            shutil.rmtree(folder, ignore_errors=True)
        os.makedirs(folder, exist_ok=True)
        
    # Patch the document service upload directory
    with patch("app.services.document_service.UPLOAD_DIR", test_upload_dir):
        yield
        
    # Cleanup (ignore permission errors on Windows due to file locks)
    for folder in [test_db_dir, test_upload_dir]:
        if os.path.exists(folder):
            shutil.rmtree(folder, ignore_errors=True)

@pytest.fixture(autouse=True)
def mock_openai():
    """
    Mock OpenAI embeddings and ChatOpenAI LLM calls to prevent actual API billing and ensure offline test execution.
    """
    # Patch the bound functions where they are imported and used by consumers
    with patch("app.rag.vectorstore.get_embeddings") as mock_get_embeddings, \
         patch("app.services.embedding_service.get_embeddings") as mock_embedding_service_class, \
         patch("app.services.qa_service.get_qa_chain") as mock_get_qa_chain:
        
        # Mock embeddings instance returning distinct vectors based on text content
        def get_mock_vector(text: str):
            vec = [0.1] * 1536
            text_lower = text.lower()
            if "termination" in text_lower:
                vec[0] = 1.0
            if "payment" in text_lower:
                vec[1] = 1.0
            return vec

        mock_embeddings = MagicMock()
        mock_embeddings.embed_documents.side_effect = lambda texts: [get_mock_vector(t) for t in texts]
        mock_embeddings.embed_query.side_effect = lambda q: get_mock_vector(q)
        
        # Assign mock embeddings to both locations
        mock_get_embeddings.return_value = mock_embeddings
        mock_embedding_service_class.return_value = mock_embeddings
        
        # Mock QA Chain directly to return string
        mock_chain = MagicMock()
        mock_chain.invoke.return_value = "Mocked answer from AI model based on context."
        mock_get_qa_chain.return_value = mock_chain
        
        yield mock_embeddings, mock_chain
