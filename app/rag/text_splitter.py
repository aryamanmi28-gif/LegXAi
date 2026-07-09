from langchain_text_splitters import RecursiveCharacterTextSplitter
from app.utils.config import settings

def get_text_splitter() -> RecursiveCharacterTextSplitter:
    """
    Initialize and return RecursiveCharacterTextSplitter configured with chunk settings.
    """
    return RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        length_function=len,
        is_separator_regex=False,
    )
