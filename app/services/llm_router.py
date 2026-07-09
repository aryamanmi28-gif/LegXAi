import os
from langchain_openai import ChatOpenAI
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.runnables import RunnableLambda
from app.utils.config import settings
from app.utils.logging import logger

def get_routed_llm() -> RunnableLambda:
    """
    Initializes and returns a routed LLM using RunnableLambda.
    
    Logic:
    - Primary model: Groq LLM (if groq_api_key is configured)
    - Fallback 1: OpenAI GPT-4o (if openai_api_key is configured)
    - Fallback 2: Gemini 2.5 Pro (if google_api_key is configured)
    - Emits logs indicating which model was successfully used or failed.
    """
    def route_llm_call(input_data):
        groq_key = settings.groq_api_key
        openai_key = settings.openai_api_key
        google_key = settings.google_api_key or os.environ.get("GOOGLE_API_KEY")

        has_groq = groq_key and "your-groq" not in groq_key.lower() and "mock" not in groq_key.lower()
        has_openai = openai_key and "your-openai" not in openai_key.lower() and "mock" not in openai_key.lower()
        has_google = google_key and "your-google" not in google_key.lower() and "mock" not in google_key.lower()

        logger.info(f"LLM Routing Flags - has_groq: {has_groq}, has_openai: {has_openai}, has_google: {has_google} (google_key length: {len(google_key) if google_key else 0})")

        # Try Groq first
        if has_groq:
            model = settings.model_name
            # If default model name is an OpenAI/Google model, fallback to a sensible Groq model
            if not model or "gpt-" in model.lower() or "gemini-" in model.lower() or "claude-" in model.lower():
                model = "llama-3.3-70b-versatile"
            
            logger.info(f"Attempting inference with Primary Model (Groq: {model})")
            try:
                groq_llm = ChatOpenAI(
                    openai_api_key=groq_key,
                    openai_api_base="https://api.groq.com/openai/v1",
                    model=model,
                    temperature=0.0
                )
                res = groq_llm.invoke(input_data)
                logger.info(f"Successfully executed query using Primary Model (Groq: {model})")
                return res
            except Exception as e:
                logger.warning(
                    f"Primary Model (Groq: {model}) execution failed or rate-limited. "
                    f"Error details: {str(e)}"
                )
                if model != "llama-3.1-8b-instant":
                    logger.info("Attempting inference with secondary Groq model: llama-3.1-8b-instant")
                    try:
                        groq_llm_alt = ChatOpenAI(
                            openai_api_key=groq_key,
                            openai_api_base="https://api.groq.com/openai/v1",
                            model="llama-3.1-8b-instant",
                            temperature=0.0
                        )
                        res = groq_llm_alt.invoke(input_data)
                        logger.info("Successfully executed query using secondary Groq model (llama-3.1-8b-instant)")
                        return res
                    except Exception as alt_err:
                        logger.warning(f"Secondary Groq model execution also failed: {str(alt_err)}")
 
        # Fallback to OpenAI
        if has_openai:
            logger.info("Attempting inference with OpenAI GPT-4o")
            try:
                openai_llm = ChatOpenAI(
                    openai_api_key=openai_key,
                    model="gpt-4o",
                    temperature=0.0
                )
                res = openai_llm.invoke(input_data)
                logger.info("Successfully executed query using OpenAI GPT-4o")
                return res
            except Exception as e:
                logger.warning(
                    f"OpenAI GPT-4o execution failed or rate-limited. "
                    f"Error details: {str(e)}"
                )
 
        # Fallback to Gemini
        if has_google:
            logger.info("Automatically switching to Fallback Model: Gemini 2.5 Flash")
            try:
                fallback_llm = ChatGoogleGenerativeAI(
                    google_api_key=google_key,
                    model="gemini-2.5-flash",
                    temperature=0.0
                )
                res = fallback_llm.invoke(input_data)
                logger.info("Successfully executed query using Fallback Model: Gemini 2.5 Flash")
                return res
            except Exception as gemini_err:
                logger.error(
                    f"Fallback Model (Gemini 2.5 Flash) also failed. "
                    f"Error details: {str(gemini_err)}"
                )
                raise gemini_err

        logger.error("No valid LLM configuration found: Groq, OpenAI, and Google keys are missing or invalid.")
        raise ValueError("Google API Key is missing and OpenAI/Groq Keys are not configured/valid.")

    return RunnableLambda(route_llm_call)
