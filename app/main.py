from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import uvicorn
import os
from app.api.router import api_router
from app.utils.logging import setup_logging, logger
from app.utils.config import settings
from app.models.schemas import (
    PipelineIngestRequest, PipelineIngestResponse, RAGQARequest, RAGQAResponse,
    SQLGenerateRequest, SQLGenerateResponse,
    DatabaseQueryRequest, DatabaseQueryResponse,
    ChatQueryRequest, ChatQueryResponse
)
from app.rag.ingestion_pipeline import run_ingestion_pipeline
from app.services.rag_service import RAGService
from app.services.database_agent import DatabaseAgent
from app.services.query_router import QueryRouter


# Initialize Logging
setup_logging()

app = FastAPI(
    title="LegXAI API",
    description="Production-ready FastAPI legal assistant backend utilizing ChromaDB and LangChain.",
    version="1.0.0"
)

# CORS middleware config
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API router
app.include_router(api_router, prefix="/api/v1")

# Mount Static Files and Web UI routes
static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
os.makedirs(static_dir, exist_ok=True)
app.mount("/static", StaticFiles(directory=static_dir), name="static")

@app.get("/", tags=["ui"])
def serve_landing():
    """
    Serves the LegXAi marketing landing page.
    """
    return FileResponse(os.path.join(static_dir, "landing.html"))

@app.get("/app", tags=["ui"])
def serve_web_ui():
    """
    Serves the main Web UI workspace dashboard.
    """
    return FileResponse(os.path.join(static_dir, "index.html"))

@app.get("/health", tags=["health"])
def health_check():
    """
    Standard health check endpoint.
    """
    return {
        "status": "healthy",
        "app": "LegXAI API",
        "version": "1.0.0"
    }

@app.post("/ingest", response_model=PipelineIngestResponse, status_code=status.HTTP_200_OK, tags=["ingestion"])
def ingest_documents(request: PipelineIngestRequest):
    """
    Orchestrates the ingestion pipeline for PDF files in the specified directory.
    """
    try:
        metrics = run_ingestion_pipeline(
            directory_path=request.directory_path,
            collection_name=request.collection_name
        )
        return PipelineIngestResponse(
            message="Ingestion pipeline completed successfully",
            pdfs_found=metrics["pdfs_found"],
            pdfs_loaded=metrics["pdfs_loaded"],
            chunks_generated=metrics["chunks_generated"],
            vectors_stored=metrics["vectors_stored"]
        )
    except Exception as e:
        logger.error(f"Error running ingestion pipeline via API: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Pipeline execution failed: {str(e)}"
        )

@app.post("/ask", response_model=RAGQAResponse, status_code=status.HTTP_200_OK, tags=["query"])
def ask_legal_question(request: RAGQARequest):
    """
    Asks a question grounded by the RAG QA service using retrieved document chunks and GPT-4o.
    """
    try:
        service = RAGService(collection_name=request.collection_name)
        response = service.answer_question(
            question=request.question,
            history=request.history,
            top_k=request.top_k
        )
        return RAGQAResponse(
            answer=response["answer"],
            sources=response["sources"],
            follow_ups=response.get("follow_ups", [])
        )
    except Exception as e:
        logger.error(f"Error during RAG QA via API: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"QA execution failed: {str(e)}"
        )

@app.post("/sql", response_model=SQLGenerateResponse, status_code=status.HTTP_200_OK, tags=["query"])
def generate_sql_endpoint(request: SQLGenerateRequest):
    """
    Translate a natural language question into SQL query only (no execution) at the root level.
    """
    try:
        db_agent = DatabaseAgent()
        sql, reasoning = db_agent.generate_sql(request.question)
        if not sql:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Could not generate valid SQL. Reasoning: {reasoning}"
            )
        return SQLGenerateResponse(sql=sql, reasoning=reasoning)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error generating SQL: {str(e)}"
        )

@app.post("/database", response_model=DatabaseQueryResponse, status_code=status.HTTP_200_OK, tags=["query"])
def query_database_endpoint(request: DatabaseQueryRequest):
    """
    Translate a natural language query, execute it safely, and return formatted results at the root level.
    """
    try:
        db_agent = DatabaseAgent()
        res = db_agent.query_database(request.question)
        return DatabaseQueryResponse(
            sql=res["sql"],
            columns=res["columns"],
            rows=res["rows"],
            formatted_answer=res["answer"],
            error=res["error"]
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error querying database: {str(e)}"
        )

@app.post("/chat", response_model=ChatQueryResponse, status_code=status.HTTP_200_OK, tags=["query"])
def chat_hybrid_endpoint(request: ChatQueryRequest):
    """
    Automatically route the user query to RAG, SQL Database, or a Hybrid response at the root level.
    """
    try:
        router_service = QueryRouter()
        res = router_service.route_query(
            question=request.question,
            history=request.history,
            collection_name=request.collection_name,
            top_k=request.top_k
        )
        sources_list = []
        for src in res.get("sources", []):
            if isinstance(src, dict):
                sources_list.append(src)
            else:
                sources_list.append({"content": getattr(src, "content", ""), "metadata": getattr(src, "metadata", {})})
                
        return ChatQueryResponse(
            answer=res["answer"],
            intent=res["intent"],
            sources=sources_list,
            db_results=res["db_results"],
            follow_ups=res.get("follow_ups", [])
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error processing chat routing: {str(e)}"
        )



if __name__ == "__main__":
    logger.info(f"Starting server on {settings.host}:{settings.port}")
    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=True)
