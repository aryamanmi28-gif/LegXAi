# LegXAI: Indian Legal Intelligence Assistant

LegXAI is a production-grade, highly resilient AI legal assistant built with FastAPI, LangChain, and ChromaDB. It is optimized specifically for Indian statutory codes (BNS, IPC, CPC, Constitution), case precedents, and business contracts.

The application functions as a **decoupled AI assistant**, which grounds its answers in your uploaded PDF/TXT/MD document collection. If no matching custom documents are found, it intelligently falls back to its own pre-trained legal knowledge base to answer general legal questions.

---

## 🏗️ Architecture & Workflows

```
                           +----------------------------+
                           |      User Question         |
                           +--------------+-------------+
                                          |
                                          v
                           +--------------+-------------+
                           |  Intent Classification     |
                           +--------------+-------------+
                                          |
                   +----------------------+----------------------+
                   | (Legal Query / Draft)                       | (Greeting / Off-Topic)
                   v                                             v
     +-------------+-------------+                 +-------------+-------------+
     |     Query Rewriter        |                 |   Direct Model Response   |
     +-------------+-------------+                 +---------------------------+
                   |
                   v
     +-------------+-------------+
     |   Hybrid Retrieval Search | <--- [ Chroma Vector (50%) + TF-IDF Keyword (50%) ]
     +-------------+-------------+
                   |
                   v
     +-------------+-------------+
     | Multi-Stage Model Router  | <--- [ Llama 3.3 70B -> Llama 3.1 8B -> Gemini 2.5 Flash ]
     +-------------+-------------+
                   |
                   v
     +-------------+-------------+
     |   Citation Verification   |
     +-------------+-------------+
                   |
                   v
     +-------------+-------------+
     | Output Structured Format  | ---> (Direct Answer, Explanation, Citations, Next Steps)
     +-------------+-------------+
                   |
                   v
     +-------------+-------------+
     | Follow-up Suggestion Chips| ---> (Contextual chips rendered in Workspace UI)
     +---------------------------+
```

---

## 🧠 LLMs & Multi-Stage Resilient Router

To maximize uptime and prevent free-tier API rate limits (such as Groq's 100,000 tokens-per-day limit) from halting operations, the system employs an **automatic multi-stage fallback router** inside [llm_router.py](file:///c:/Users/Admin/Desktop/LegXAi/app/services/llm_router.py):

1. **Primary Model**: **Groq `llama-3.3-70b-versatile`**
   * *Purpose*: Outstanding logical reasoning, legal synthesis, and structured formatting.
2. **Secondary Fallback**: **Groq `llama-3.1-8b-instant`**
   * *Purpose*: If the primary model hits a daily limit or rate limits, the system cascades to this model immediately. It features a much higher 1,250,000 tokens-per-day limit.
3. **Tertiary Fallback**: **Google `gemini-2.5-flash`**
   * *Purpose*: If both Groq models are unavailable, it routes requests to Google Gemini. (Aligned with next-gen Developer API versions).
4. **Quaternary Fallback**: **OpenAI `gpt-4o`**
   * *Purpose*: Routes to standard OpenAI endpoints if credentials are supplied.

---

## 🔍 Embeddings & Vector Database

*   **Active Embedding Model**: **ONNX-packaged `all-MiniLM-L6-v2`**
    *   *Type*: Local local-CPU embeddings generating **384-dimensional** vectors.
    *   *Configuration*: Triggered when `EMBEDDING_MODEL_NAME=local`. Requires no network latency or API fees, ensuring total privacy.
*   **Alternative Embedding Model**: **OpenAI `text-embedding-3-small`**
    *   *Type*: API-based generating **1536-dimensional** vectors.
*   **Vector Database**: **ChromaDB**
    *   *Type*: Persistent database stored locally in the folder defined by `CHROMA_DB_DIR` (defaults to `chroma_db/`).

---

## 🛠️ Detailed Configuration (`.env`)

The project uses `pydantic-settings` to manage environment variables. The configuration is forced to load absolutely relative to the project root directory in [config.py](file:///c:/Users/Admin/Desktop/LegXAi/app/utils/config.py), eliminating issues with background uvicorn processes started from different folders.

Create a `.env` file in the project root:

```env
# API Keys (Provide your active credentials)
GROQ_API_KEY=gsk_your-groq-api-key-here
GOOGLE_API_KEY=your-google-api-key-here
OPENAI_API_KEY=your-openai-api-key-here

# Vector DB & Embeddings
CHROMA_DB_DIR=chroma_db
EMBEDDING_MODEL_NAME=local

# Model Preferences
MODEL_NAME=llama-3.3-70b-versatile

# Text Splitter Configurations
CHUNK_SIZE=1000
CHUNK_OVERLAP=200

# Server Configurations
HOST=127.0.0.1
PORT=8000
LOG_LEVEL=INFO
```

---

## 💎 Advanced Assistant Features Implemented

1.  **Intent Classification**: Inspects input. Routes greetings directly, warns for off-topic non-legal prompts, and triggers RAG for legal analysis.
2.  **Query Rewriting**: Conversational query language (*"Someone stole my bike"*) is optimized into legal search query keywords (*"theft of motor vehicle BNS Section 303"*) prior to similarity retrieval.
3.  **Hybrid Retrieval Search**: Merges dense vector distance scoring (50%) with a token-overlap keyword frequency score (50%) to guarantee precise results for exact section names or clauses.
4.  **Decoupled Fallback**: If the database doesn't hold documents, it falls back to its general pre-trained legal knowledge, outputting a disclaimer indicating that the reply is formulated from general legal databases.
5.  **Multi-turn Memory**: Saves chat history states client-side and transmits them to the router to answer relative follow-up queries.
6.  **Interactive Suggestions**: Follow-up chips generate dynamically in the chat UI at the bottom of responses to guide the user's next logical research actions.

---

## 🚦 Endpoints & Serve Paths

The application serves both a front-facing marketing portal and a highly interactive workspace dashboard:

| Endpoint | HTTP Method | Description |
|---|---|---|
| `/` | `GET` | Serves the **Marketing Landing Page** (`landing.html`) with all CTAs connected |
| `/app` | `GET` | Serves the **Interactive Workspace Dashboard** (`index.html`) |
| `/ask` | `POST` | Core RAG Multi-Turn Question Answering endpoint (takes `question`, `history`, `top_k`) |
| `/health` | `GET` | Heartbeat health status endpoint |
| `/api/v1/ingest/upload` | `POST` | PDF, TXT, MD document uploader (parses, chunks, indexes) |
| `/api/v1/ingest/documents`| `GET` | List currently indexed documents in vector store |

---

## 🧪 Testing and Validation

All RAG components, API endpoints, mock routers, and document loaders are fully validated via automated unit testing.

To run tests:
```bash
pytest
```
*Current test suite status*: **12/12 Passed**.
