from typing import List, Dict, Any
from app.rag.vectorstore import VectorStoreManager
from app.utils.logging import logger

class LegalRetriever:
    def __init__(self, collection_name: str = "legal_documents"):
        """
        Initializes the LegalRetriever with a VectorStoreManager.
        """
        self.vector_manager = VectorStoreManager(collection_name=collection_name)

    def retrieve(self, query: str, k: int = 5) -> List[Dict[str, Any]]:
        """
        Converts the user query into an embedding internally and performs a similarity
        search against ChromaDB to retrieve the top k relevant chunks with similarity scores.
        
        Args:
            query (str): The search query string.
            k (int): Number of relevant document chunks to retrieve (default is 5).
            
        Returns:
            List[Dict[str, Any]]: List of dictionary structures containing:
                - content (str): Text content of the chunk.
                - score (float): The similarity/distance score.
                - metadata (dict): Dictionary of metadata associated with the chunk.
        """
        logger.info(f"Retrieval Request: query='{query}', k={k}")
        
        import time
        retries = 5
        delay = 2
        results = None
        for attempt in range(retries):
            try:
                logger.debug(f"Accessing ChromaDB to run similarity search with scores (attempt {attempt + 1})...")
                results = self.vector_manager.vectorstore.similarity_search_with_score(query, k=k)
                break
            except Exception as e:
                if attempt == retries - 1:
                    logger.error(f"Failed to retrieve chunks for query '{query}' after {retries} attempts: {str(e)}")
                    raise e
                logger.warning(f"ChromaDB search failed (attempt {attempt + 1}): {str(e)}. Retrying in {delay} seconds...")
                time.sleep(delay)
                delay *= 2

        try:
            retrieved_chunks = []
            for doc, score in results:
                logger.debug(f"Retrieved chunk from source: {doc.metadata.get('source')} with score: {score}")
                retrieved_chunks.append({
                    "content": doc.page_content,
                    "score": float(score),
                    "metadata": doc.metadata
                })
                
            logger.info(f"Successfully retrieved {len(retrieved_chunks)} relevant chunks from ChromaDB.")
            return retrieved_chunks
            
        except Exception as e:
            logger.error(f"Failed to parse search results for query '{query}': {str(e)}")
            raise e
