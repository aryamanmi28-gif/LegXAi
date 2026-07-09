from fastapi import APIRouter, File, UploadFile, HTTPException, status, Depends
from app.models.schemas import IngestResponse
from app.services.document_service import DocumentService
from typing import List

router = APIRouter()

def get_document_service() -> DocumentService:
    return DocumentService()

import os

@router.post("/upload", response_model=IngestResponse, status_code=status.HTTP_201_CREATED)
async def upload_file(
    file: UploadFile = File(...),
    service: DocumentService = Depends(get_document_service)
):
    """
    Upload and index a legal document (PDF, TXT, MD).
    """
    if not file.filename or os.path.basename(file.filename) == "":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File must have a valid filename."
        )

    # Sanitize the filename to prevent directory traversal
    safe_filename = os.path.basename(file.filename)

    try:
        content = await file.read()
        chunks_count = service.ingest_file(content, safe_filename)
        return IngestResponse(
            message="Successfully ingested legal document",
            filename=safe_filename,
            chunks_count=chunks_count
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while ingesting file: {str(e)}"
        )

@router.get("/documents", response_model=List[str])
def list_documents(service: DocumentService = Depends(get_document_service)):
    """
    Retrieve unique filenames of all ingested legal documents.
    """
    return service.list_documents()

@router.delete("/documents/{filename}", status_code=status.HTTP_200_OK)
def delete_document(
    filename: str,
    service: DocumentService = Depends(get_document_service)
):
    """
    Remove an ingested legal document and its indexed chunks.
    """
    try:
        service.delete_document(filename)
        return {"message": f"Successfully deleted document '{filename}' from database and file archive."}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Could not delete document: {str(e)}"
        )
