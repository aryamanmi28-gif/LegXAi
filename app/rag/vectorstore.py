from typing import List
from langchain_core.documents import Document
from app.database.chroma import get_vectorstore
from app.rag.embedder import get_embeddings
from app.utils.logging import logger

class VectorStoreManager:
    def __init__(self, collection_name: str = "legal_documents"):
        self.embeddings = get_embeddings()
        self.collection_name = collection_name
        self._vectorstore = None

    @property
    def vectorstore(self):
        if self._vectorstore is None:
            self._vectorstore = get_vectorstore(self.embeddings, self.collection_name)
        return self._vectorstore

    def add_documents(self, documents: List[Document]) -> List[str]:
        """
        Add LangChain Documents to ChromaDB.
        """
        logger.info(f"Adding {len(documents)} document chunks to vector store.")
        ids = self.vectorstore.add_documents(documents)
        logger.info(f"Successfully added document chunks with ids: {ids[:5]}...")
        return ids

    def similarity_search(self, query: str, k: int = 4, filter: dict = None) -> List[Document]:
        """
        Search for documents matching query.
        """
        logger.info(f"Performing similarity search for query: '{query}' with k={k}")
        results = self.vectorstore.similarity_search(query, k=k, filter=filter)
        logger.info(f"Retrieved {len(results)} candidate documents.")
        return results

    def delete_by_source(self, source_name: str):
        """
        Deletes all documents that have the specified source in their metadata.
        """
        logger.info(f"Attempting to delete documents with source metadata matching: {source_name}")
        try:
            collection = self.vectorstore._collection
            collection.delete(where={"source": source_name})
            logger.info(f"Deleted documents from collection where source = {source_name}")
        except Exception as e:
            logger.error(f"Error deleting documents by source: {str(e)}")
            raise e

    def get_all_sources(self) -> List[str]:
        """
        Retrieve a list of unique source filenames present in the collection metadata.
        """
        try:
            collection = self.vectorstore._collection
            results = collection.get(include=["metadatas"])
            metadatas = results.get("metadatas", []) or []
            sources = set()
            for meta in metadatas:
                if meta and "source" in meta:
                    sources.add(meta["source"])
            return list(sources)
        except Exception as e:
            logger.error(f"Error getting sources: {str(e)}")
            return []
