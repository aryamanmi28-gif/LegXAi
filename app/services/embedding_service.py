import time
from typing import List
from app.rag.embedder import get_embeddings
from app.utils.config import settings
from app.utils.logging import logger
from tenacity import retry, stop_after_attempt, wait_random_exponential, retry_if_exception_type
import openai

class EmbeddingService:
    def __init__(self, batch_size: int = 128):
        """
        Initializes the EmbeddingService.
        
        Args:
            batch_size: Number of text chunks to send in a single OpenAI API payload request.
        """
        self.batch_size = batch_size
        self._embeddings = get_embeddings()
        if hasattr(self._embeddings, "model"):
            self.model_name = self._embeddings.model
        elif hasattr(self._embeddings, "model_name"):
            self.model_name = self._embeddings.model_name
        else:
            self.model_name = settings.embedding_model_name


    @retry(
        retry=retry_if_exception_type((openai.RateLimitError, openai.APIConnectionError)),
        wait=wait_random_exponential(min=1, max=60),
        stop=stop_after_attempt(5),
        reraise=True
    )
    def _embed_batch_with_retry(self, batch: List[str]) -> List[List[float]]:
        """
        Embeds a single batch of text chunks, retrying with exponential backoff on rate limits or network issues.
        """
        logger.debug(f"Sending batch of {len(batch)} chunks to OpenAI embedding API...")
        return self._embeddings.embed_documents(batch)

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """
        Generates embeddings for a list of texts by processing them in batches.
        Handles API failures, rate-limiting, and logs timing metadata.
        
        Args:
            texts: List of text chunk strings.
            
        Returns:
            List of embedding vectors (list of floats).
        """
        if not texts:
            return []

        logger.info(f"Generating embeddings for {len(texts)} chunks using model '{self.model_name}'...")
        start_time = time.time()
        all_embeddings = []

        # Process texts sequentially in batches
        for i in range(0, len(texts), self.batch_size):
            batch = texts[i:i + self.batch_size]
            logger.info(f"Processing batch {i // self.batch_size + 1} (chunks {i} to {i + len(batch)})...")
            try:
                batch_embeddings = self._embed_batch_with_retry(batch)
                all_embeddings.extend(batch_embeddings)
            except Exception as e:
                logger.error(f"Failed to generate embeddings at batch starting at index {i}: {str(e)}")
                raise e

        duration = time.time() - start_time
        logger.info(f"Successfully generated embeddings for {len(texts)} texts in {duration:.2f} seconds.")
        return all_embeddings

    def embed_query(self, query: str) -> List[float]:
        """
        Generates embedding for a single search query text.
        
        Args:
            query: Question or search query string.
            
        Returns:
            The embedding vector (list of floats).
        """
        try:
            logger.debug(f"Generating embedding for query: '{query}'")
            return self._embeddings.embed_query(query)
        except Exception as e:
            logger.error(f"Failed to generate embedding for query: {str(e)}")
            raise e
