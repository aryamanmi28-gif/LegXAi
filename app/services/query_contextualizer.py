import logging
from typing import Dict, Any, List, Optional
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from app.services.llm_router import get_routed_llm
from app.utils.logging import logger

def contextualize_query(question: str, history: Optional[List[Dict[str, str]]] = None) -> str:
    """
    Given the chat history and latest question, rewrite it to be a standalone question
    incorporating conversational context if needed.
    """
    if not history:
        return question

    # Format history for prompt
    history_str = ""
    for msg in history:
        role = "User" if msg.get("role") == "user" else "Assistant"
        history_str += f"{role}: {msg.get('content')}\n"

    system_prompt = (
        "You are a helpful assistant for a legal assistant system called LegXAI.\n"
        "Given the conversation history and the latest user question, your task is to "
        "rewrite the user question to be a standalone question that contains all necessary "
        "context from the chat history. This standalone question should be fully self-contained, "
        "explicit, and suitable for search query retrieval or database query execution.\n\n"
        "Rules:\n"
        "1. Do NOT answer the question. Only rewrite it.\n"
        "2. If the user question is already standalone, self-explanatory, or represents a general "
        "greeting/off-topic prompt (e.g. 'hello', 'how are you?', 'write a python code', etc.), "
        "return the original question exactly as-is without any modifications.\n"
        "3. Do NOT include any explanations, surrounding quotes, or prefix labels. Return ONLY the final rewritten question."
    )

    prompt = [
        ("system", system_prompt),
        ("human", f"Chat History:\n{history_str}\nLatest User Question: {question}\n\nRewritten Standalone Question:")
    ]

    try:
        llm = get_routed_llm()
        chain = ChatPromptTemplate.from_messages(prompt) | llm | StrOutputParser()
        rewritten = chain.invoke({}).strip()
        # Clean any accidental quotes
        rewritten = rewritten.strip("'\"")
        if rewritten:
            logger.info(f"Query Contextualization: '{question}' -> '{rewritten}'")
            return rewritten
    except Exception as e:
        logger.warning(f"Error during query contextualization: {str(e)}. Using original query.")
    
    return question
