import os
from typing import List
from langchain_community.document_loaders import PyPDFLoader, TextLoader
from app.rag.chunker import chunk_documents
from app.rag.vectorstore import VectorStoreManager
from app.utils.logging import logger

UPLOAD_DIR = os.path.abspath("legal_documents")

class DocumentService:
    def __init__(self):
        self.vector_manager = VectorStoreManager()
        os.makedirs(UPLOAD_DIR, exist_ok=True)

    def ingest_file(self, file_content: bytes, filename: str) -> int:
        """
        Saves file to legal_documents, processes (loads and splits), and indexes it in Chroma DB.
        """
        logger.info(f"Ingesting file: {filename}")
        
        # Save file locally to UPLOAD_DIR
        file_path = os.path.join(UPLOAD_DIR, filename)
        with open(file_path, "wb") as f:
            f.write(file_content)
        logger.info(f"File saved to: {file_path}")

        # Choose loader based on extension
        ext = os.path.splitext(filename)[1].lower()
        try:
            if ext == ".pdf":
                loader = PyPDFLoader(file_path)
                docs = loader.load()
            elif ext in [".txt", ".md"]:
                loader = TextLoader(file_path, encoding="utf-8")
                docs = loader.load()
            else:
                raise ValueError(f"Unsupported file format: {ext}. Only PDF, TXT, and MD are supported.")
            
            # Enrich metadata
            for doc in docs:
                doc.metadata["source"] = filename
                if "page" not in doc.metadata:
                    doc.metadata["page"] = 0

            # Split document into chunks using the custom legal chunker
            chunks = chunk_documents(docs)
            logger.info(f"Split {filename} into {len(chunks)} chunks.")

            # Store in Chroma
            if chunks:
                self.vector_manager.add_documents(chunks)
            return len(chunks)

        except Exception as e:
            logger.error(f"Error processing file {filename}: {str(e)}")
            # Cleanup saved file on ingestion failure
            if os.path.exists(file_path):
                os.remove(file_path)
            raise e

    def list_documents(self) -> List[str]:
        """
        List all source filenames currently indexed in the vector store.
        """
        return self.vector_manager.get_all_sources()

    def delete_document(self, filename: str):
        """
        Deletes the file metadata from vectorstore and deletes local copy.
        """
        logger.info(f"Deleting document: {filename}")
        # Delete from DB
        self.vector_manager.delete_by_source(filename)

        # Delete local copy if exists
        file_path = os.path.join(UPLOAD_DIR, filename)
        if os.path.exists(file_path):
            os.remove(file_path)
            logger.info(f"Local file deleted: {file_path}")
