from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_openai import ChatOpenAI
from app.utils.config import settings
from app.utils.logging import logger

def get_llm() -> ChatOpenAI:
    """
    Initialize and return ChatOpenAI instance (configured for Groq or OpenAI).
    """
    groq_key = settings.groq_api_key
    has_groq = groq_key and "your-groq" not in groq_key.lower() and "mock" not in groq_key.lower()
    
    if has_groq:
        model = settings.model_name
        if not model or "gpt-" in model.lower() or "gemini-" in model.lower() or "claude-" in model.lower():
            model = "llama-3.3-70b-versatile"
        return ChatOpenAI(
            openai_api_key=groq_key,
            openai_api_base="https://api.groq.com/openai/v1",
            model=model,
            temperature=0.0
        )
    
    return ChatOpenAI(
        openai_api_key=settings.openai_api_key,
        model=settings.model_name,
        temperature=0.0
    )

def get_qa_chain():
    """
    Creates and returns a simple legal QA LCEL chain.
    """
    logger.info("Initializing QA LLM Chain.")
    
    system_prompt = (
        "You are an expert legal assistant specializing in document analysis.\n"
        "Use the following retrieved context segments from legal documents to answer the question at the end.\n"
        "If you do not know the answer or if the context does not contain sufficient details to answer, state clearly "
        "that the retrieved documents do not provide enough information. Do not try to make up an answer.\n"
        "Always cite specific section numbers, article names, or details when available.\n"
        "Maintain a neutral, precise, and professional tone.\n"
        "CRITICAL RULE: Do not copy-paste raw text, sentences, or sections directly from the retrieved document segments. "
        "You must fully synthesize the retrieved information and explain it in your own words using complete, cohesive, "
        "and grammatically correct sentences. Frame your response in well-structured paragraphs, and do not repeat verbatim "
        "phrases or fragments from the source documents.\n\n"
        "Context:\n"
        "{context}"
    )
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        ("human", "Question: {question}")
    ])
    
    from app.services.llm_router import get_routed_llm
    llm = get_routed_llm()
    
    # LCEL Chain: prompt | llm | parser
    chain = prompt | llm | StrOutputParser()
    return chain
