import os
import glob
from typing import Dict, Any, List
from app.rag.document_loader import load_all_pdfs
from app.rag.chunker import chunk_documents
from app.rag.vectorstore import VectorStoreManager
from app.utils.logging import logger

def run_ingestion_pipeline(directory_path: str, collection_name: str = "legal_documents") -> Dict[str, Any]:
    """
    Executes the complete document ingestion pipeline:
    1. Scans the directory to locate PDF files.
    2. Loads and extracts text from PDFs concurrently.
    3. Chunks the documents using the legal text splitter.
    4. Generates embeddings and stores the chunks in ChromaDB.
    
    Returns a dictionary of execution metrics:
        - pdfs_found (int): Number of PDFs identified in the directory.
        - pdfs_loaded (int): Number of PDFs successfully loaded.
        - chunks_generated (int): Number of text chunks generated.
        - vectors_stored (int): Number of vectors successfully stored in ChromaDB.
    """
    logger.info("=========================================")
    logger.info("Starting LegXAI Document Ingestion Pipeline")
    logger.info(f"Target Directory: {directory_path}")
    logger.info(f"Chroma Collection: {collection_name}")
    logger.info("=========================================")

    # Stage 1: Scan and Locate PDFs
    logger.info("Stage 1: Scanning target directory for PDF files...")
    if not os.path.exists(directory_path):
        logger.error(f"Directory path does not exist: {directory_path}")
        return {
            "pdfs_found": 0,
            "pdfs_loaded": 0,
            "chunks_generated": 0,
            "vectors_stored": 0
        }

    search_pattern = os.path.join(directory_path, "*.pdf")
    pdf_files = glob.glob(search_pattern)
    pdfs_found_count = len(pdf_files)
    logger.info(f"Located {pdfs_found_count} PDF files in '{directory_path}'.")

    if pdfs_found_count == 0:
        logger.warning("No PDF files found to ingest.")
        return {
            "pdfs_found": 0,
            "pdfs_loaded": 0,
            "chunks_generated": 0,
            "vectors_stored": 0
        }

    # Stage 2: Load PDFs and Extract Text
    logger.info("Stage 2: Loading PDFs and extracting text concurrently...")
    documents = load_all_pdfs(directory_path)
    
    # Identify unique files successfully loaded
    loaded_filenames = set()
    for doc in documents:
        source_name = doc.metadata.get("source")
        if source_name:
            loaded_filenames.add(os.path.basename(source_name))
            
    pdfs_loaded_count = len(loaded_filenames)
    logger.info(f"Successfully loaded and extracted text from {pdfs_loaded_count} / {pdfs_found_count} PDFs.")

    if not documents:
        logger.warning("No text was extracted from the PDFs. Aborting pipeline.")
        return {
            "pdfs_found": pdfs_found_count,
            "pdfs_loaded": 0,
            "chunks_generated": 0,
            "vectors_stored": 0
        }

    # Stage 3: Chunk Documents
    logger.info("Stage 3: Splitting text into semantic chunks...")
    chunks = chunk_documents(documents)
    chunks_generated_count = len(chunks)
    logger.info(f"Generated {chunks_generated_count} chunks from loaded documents.")

    if not chunks:
        logger.warning("No chunks were generated. Aborting pipeline.")
        return {
            "pdfs_found": pdfs_found_count,
            "pdfs_loaded": pdfs_loaded_count,
            "chunks_generated": 0,
            "vectors_stored": 0
        }

    # Stage 4: Generate Embeddings and Store in ChromaDB
    logger.info("Stage 4: Generating embeddings and storing in ChromaDB...")
    vector_manager = VectorStoreManager(collection_name=collection_name)
    stored_ids = vector_manager.add_documents(chunks)
    vectors_stored_count = len(stored_ids)
    
    logger.info("=========================================")
    logger.info("Pipeline Execution Summary:")
    logger.info(f"  - Number of PDFs found:    {pdfs_found_count}")
    logger.info(f"  - Number of PDFs loaded:   {pdfs_loaded_count}")
    logger.info(f"  - Number of chunks generated: {chunks_generated_count}")
    logger.info(f"  - Number of vectors stored:   {vectors_stored_count}")
    logger.info("=========================================")

    return {
        "pdfs_found": pdfs_found_count,
        "pdfs_loaded": pdfs_loaded_count,
        "chunks_generated": chunks_generated_count,
        "vectors_stored": vectors_stored_count
    }
