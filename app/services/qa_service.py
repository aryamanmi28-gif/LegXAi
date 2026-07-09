from app.rag.vectorstore import VectorStoreManager
from app.rag.chain import get_qa_chain
from app.models.schemas import QueryResponse, SourceNode
from app.utils.logging import logger

class QAService:
    def __init__(self):
        self.vector_manager = VectorStoreManager()
        self.chain = get_qa_chain()

    def answer_question(self, question: str, top_k: int = 4) -> QueryResponse:
        """
        Retrieves context chunks from ChromaDB, runs QA chain, and builds QueryResponse.
        """
        logger.info(f"Answering question: '{question}' using top_k={top_k}")
        
        # Retrieve chunks from DB
        matching_docs = self.vector_manager.similarity_search(question, k=top_k)
        
        if not matching_docs:
            logger.info("No matching context chunks found in ChromaDB.")
            return QueryResponse(
                answer="No documents found in database. Please ingest some legal documents first.",
                sources=[]
            )
        
        # Format the context block
        context_parts = []
        sources = []
        
        for doc in matching_docs:
            source_meta = doc.metadata
            content = doc.page_content
            source_name = source_meta.get("filename", source_meta.get("source", "Unknown Source"))
            page_num = source_meta.get("page_number", source_meta.get("page", 0))
            context_parts.append(f"--- SOURCE: {source_name} (Page {page_num}) ---\n{content}\n")
            
            sources.append(SourceNode(content=content, metadata=source_meta))

        context_string = "\n".join(context_parts)
        
        # Run LangChain QA Chain
        logger.info("Invoking QA chain LLM.")
        answer = self.chain.invoke({
            "context": context_string,
            "question": question
        })
        logger.info("Successfully generated answer.")
        
        return QueryResponse(answer=answer.strip(), sources=sources)
