import os
from langchain_openai import OpenAIEmbeddings
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_core.embeddings import Embeddings
from chromadb.utils import embedding_functions
from app.utils.config import settings

class LocalONNXEmbeddings(Embeddings):
    """
    A local embedding class using Chroma's default ONNX MiniLM-L6-v2 model.
    """
    def __init__(self):
        self._ef = embedding_functions.ONNXMiniLM_L6_V2()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        vectors = self._ef(texts)
        return [list(map(float, vec)) for vec in vectors]

    def embed_query(self, text: str) -> list[float]:
        vector = self._ef([text])[0]
        return list(map(float, vector))

def get_embeddings():
    """
    Initialize and return appropriate Embeddings instance (OpenAI, Google, or Local).
    """
    if getattr(settings, "embedding_model_name", "").lower() == "local":
        return LocalONNXEmbeddings()

    openai_key = settings.openai_api_key
    has_openai = openai_key and "your-openai" not in openai_key.lower() and "mock" not in openai_key.lower()
    
    if has_openai:
        return OpenAIEmbeddings(
            openai_api_key=openai_key,
            model=settings.embedding_model_name
        )
    else:
        google_key = settings.google_api_key or os.environ.get("GOOGLE_API_KEY")
        if not google_key:
            raise ValueError("Google API Key is missing and OpenAI Key is not configured/valid.")
        
        # Use embedding_model_name from settings, but fallback to models/gemini-embedding-001
        # if the configured name is empty, OpenAI-specific, or legacy Google embedding-001.
        model_name = settings.embedding_model_name
        if (not model_name or 
            "openai" in model_name.lower() or 
            "text-embedding-3" in model_name.lower() or 
            "embedding-001" in model_name.lower()):
            model_name = "models/gemini-embedding-2"
            
        return GoogleGenerativeAIEmbeddings(
            model=model_name,
            google_api_key=google_key
        )


