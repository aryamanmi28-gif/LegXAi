import os
from typing import List
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from app.utils.config import settings
from app.utils.logging import logger

def get_legal_text_splitter() -> RecursiveCharacterTextSplitter:
    """
    Initialize a RecursiveCharacterTextSplitter tailored for legal documents.
    It uses prioritized separators to split at major structural divisions (paragraphs, sections, 
    articles, etc.) before falling back to sentence or word level breaks.
    """
    # Prioritized separator list:
    # 1. Paragraph breaks (\n\n)
    # 2. Main legal headers (\nSection, \nArticle, \n§, \nClause)
    # 3. Line breaks (\n)
    # 4. Sentence boundaries (". ")
    # 5. Word boundaries (" ")
    # 6. Fallback character level boundaries ("")
    separators = [
        "\n\n",
        "\nSection ",
        "\nArticle ",
        "\n§ ",
        "\nClause ",
        "\n",
        ". ",
        " ",
        ""
    ]
    
    chunk_size = getattr(settings, "chunk_size", 1000)
    chunk_overlap = getattr(settings, "chunk_overlap", 200)
    
    return RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=separators,
        keep_separator=True  # Keeps the splitting separator attached to the text chunk
    )

def chunk_documents(documents: List[Document]) -> List[Document]:
    """
    Splits raw legal documents into semantic chunks, enriches metadata, and returns LangChain Documents.
    
    Ensures the following metadata attributes are added:
    - filename: The raw filename (extracted from base file path)
    - page_number: The page number of the source document
    - chunk_id: Unique identifier string in format '{filename}_p{page}_c{index}'
    """
    splitter = get_legal_text_splitter()
    
    logger.info(f"Chunking {len(documents)} raw document pages...")
    raw_chunks = splitter.split_documents(documents)
    
    chunked_docs = []
    chunk_counters = {}  # key: (filename, page) -> index counter
    
    for chunk in raw_chunks:
        # Extract filename and page number
        source_path = chunk.metadata.get("source", "unknown_source")
        filename = os.path.basename(source_path)
        page = chunk.metadata.get("page", 0)
        
        # Track chunk counter for deterministic ID generation
        counter_key = (filename, page)
        chunk_index = chunk_counters.get(counter_key, 0)
        chunk_counters[counter_key] = chunk_index + 1
        
        # Build unique chunk ID
        chunk_id = f"{filename}_p{page}_c{chunk_index}"
        
        # Enrich metadata
        chunk.metadata["filename"] = filename
        chunk.metadata["page_number"] = page
        chunk.metadata["chunk_id"] = chunk_id
        
        chunked_docs.append(chunk)
        
    logger.info(f"Successfully processed and split documents into {len(chunked_docs)} chunks.")
    return chunked_docs
