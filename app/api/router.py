from fastapi import APIRouter
from app.api.endpoints import ingestion, query

api_router = APIRouter()

api_router.include_router(ingestion.router, prefix="/ingest", tags=["ingestion"])
api_router.include_router(query.router, prefix="/query", tags=["query"])
