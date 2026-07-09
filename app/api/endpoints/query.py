from fastapi import APIRouter, Depends, HTTPException, status
from app.models.schemas import (
    QueryRequest, QueryResponse,
    SQLGenerateRequest, SQLGenerateResponse,
    DatabaseQueryRequest, DatabaseQueryResponse,
    ChatQueryRequest, ChatQueryResponse
)
from app.services.qa_service import QAService
from app.services.database_agent import DatabaseAgent
from app.services.query_router import QueryRouter

router = APIRouter()

def get_qa_service() -> QAService:
    return QAService()

def get_database_agent() -> DatabaseAgent:
    return DatabaseAgent()

def get_query_router() -> QueryRouter:
    return QueryRouter()

@router.post("/ask", response_model=QueryResponse, status_code=status.HTTP_200_OK)
def ask_question(
    request: QueryRequest,
    service: QAService = Depends(get_qa_service)
):
    """
    Perform a semantic search query against legal documents and return a summary answer with citations.
    """
    try:
        response = service.answer_question(request.question, top_k=request.top_k)
        return response
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while answering the query: {str(e)}"
        )

@router.post("/sql", response_model=SQLGenerateResponse, status_code=status.HTTP_200_OK)
def generate_sql(
    request: SQLGenerateRequest,
    db_agent: DatabaseAgent = Depends(get_database_agent)
):
    """
    Translate a natural language question into SQL query only (no execution).
    """
    try:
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

@router.post("/database", response_model=DatabaseQueryResponse, status_code=status.HTTP_200_OK)
def query_database(
    request: DatabaseQueryRequest,
    db_agent: DatabaseAgent = Depends(get_database_agent)
):
    """
    Translate a natural language query, execute it safely, and return formatted results.
    """
    try:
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

@router.post("/chat", response_model=ChatQueryResponse, status_code=status.HTTP_200_OK)
def chat_hybrid(
    request: ChatQueryRequest,
    router_service: QueryRouter = Depends(get_query_router)
):
    """
    Automatically route the user query to RAG, SQL Database, or a Hybrid response.
    """
    try:
        res = router_service.route_query(
            question=request.question,
            history=request.history,
            collection_name=request.collection_name,
            top_k=request.top_k
        )
        # Match RAG sources format (list of dicts)
        # RAGService returns sources as list of dicts: [{"content": ..., "metadata": ..., "score": ...}]
        # In schemas, it is List[Dict[str, Any]].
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

