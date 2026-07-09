import os
import glob
from typing import List
from concurrent.futures import ThreadPoolExecutor, as_completed
from langchain_core.documents import Document
from langchain_community.document_loaders import PyPDFLoader
from app.utils.logging import logger

def load_single_pdf(file_path: str) -> List[Document]:
    """
    Loads a single PDF file using PyPDFLoader.
    Handles exceptions (corrupted files, read errors) gracefully.
    """
    filename = os.path.basename(file_path)
    try:
        loader = PyPDFLoader(file_path)
        docs = loader.load()
        page_count = len(docs)
        logger.info(f"Successfully loaded '{filename}': {page_count} pages.")
        
        # Standardize source metadata to the base filename
        for doc in docs:
            doc.metadata["source"] = filename
            if "page" not in doc.metadata:
                doc.metadata["page"] = 0
                
        return docs
    except Exception as e:
        logger.error(f"Failed to load PDF '{filename}'. It may be corrupted or unreadable. Error: {str(e)}")
        return []

def load_all_pdfs(directory_path: str, max_workers: int = 8) -> List[Document]:
    """
    Reads all PDF files from directory_path and extracts their content concurrently.
    Supports hundreds of files, handles corrupted PDFs gracefully, and logs results.
    """
    # Ensure directory exists
    if not os.path.exists(directory_path):
        logger.warning(f"Directory '{directory_path}' does not exist.")
        return []

    # Find all pdf files
    search_pattern = os.path.join(directory_path, "*.pdf")
    pdf_files = glob.glob(search_pattern)
    
    logger.info(f"Found {len(pdf_files)} PDF files in directory: '{directory_path}'. Starting concurrent ingestion...")
    
    all_documents = []
    
    # Use ThreadPoolExecutor to parse files concurrently
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(load_single_pdf, path): path for path in pdf_files}
        
        for future in as_completed(futures):
            path = futures[future]
            try:
                docs = future.result()
                all_documents.extend(docs)
            except Exception as e:
                filename = os.path.basename(path)
                logger.error(f"Unexpected error processing future for '{filename}': {str(e)}")
                
    logger.info(f"Ingestion completed. Total extracted chunks/pages: {len(all_documents)}")
    return all_documents
