# Enterprise Chatbot

Enterprise knowledge chatbot built with FastAPI, FAISS, and PDF ingestion. The project ingests PDF files, builds a vector index, and serves question-answering over the indexed content.

## Features

- PDF ingestion with chunking
- Local FAISS vector index storage
- FastAPI endpoint for question answering
- Department-based metadata flow in chat logic
- Optional MongoDB collections for chat/document logging
- Optional Pinecone vector database backend

## Project Structure

- `api.py`: FastAPI entrypoint (`/ask`)
- `ingest.py`: PDF ingest and FAISS index creation
- `app.py`: Interactive local script flow
- `services/`: Chatbot, vector store, loaders, and integrations
- `uploads/`: Place source PDFs here
- `vectorstore/faiss_index/`: Saved FAISS artifacts

## Prerequisites

- Python 3.10+
- Optional: MongoDB running locally (`mongodb://localhost:27017/`)
- Optional: Ollama with `tinyllama` model for current chatbot implementation

## Environment Variables

Create `.env` in the repository root:

```env
OPENAI_API_KEY=your_openai_api_key
LLM_PROVIDER=ollama
OLLAMA_MODEL=tinyllama
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-2.5-flash
VECTOR_DB_PROVIDER=faiss
PINECONE_API_KEY=your_pinecone_api_key
PINECONE_INDEX_NAME=enterprise-chatbot
PINECONE_CLOUD=aws
PINECONE_REGION=us-east-1
```

`VECTOR_DB_PROVIDER` supports `faiss` (default) or `pinecone`.
`LLM_PROVIDER` supports `ollama` (default) or `gemini`.
For Render/cloud, prefer `LLM_PROVIDER=gemini`.

## Setup

```bash
python -m venv venv
# Windows PowerShell
venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Ingest PDFs

1. Add PDF files into `uploads/`.
2. Run ingest:

```bash
python ingest.py
```

For offline test indexing without OpenAI embeddings:

```bash
python ingest.py --dry-run
```

## Run API

```bash
uvicorn api:app --host 0.0.0.0 --port 8000 --reload
```

Example request:

```text
GET /ask?query=What%20is%20leave%20policy%3F&role=HR&token=...
```

Additional endpoints:

- `POST /ask` with JSON body: `{"query":"...","role":"HR","token":"..."}`
- `GET /ask/detailed?query=...&role=HR&token=...` (includes citations and cache metadata)
- `GET /health`
- `GET /departments`
- Compatibility routes: `POST /auth/register`, `POST /upload/`, `POST /create/`, `POST /ask/`

## Streamlit Frontend

Run FastAPI first, then in a new terminal:

```bash
streamlit run streamlit_app.py
```

Default API URL used by Streamlit is `http://127.0.0.1:8000` and can be changed from the UI sidebar.

## Redis Caching (Optional)

Caching is optional and enabled by default if Redis is reachable.

Environment variables:

```env
REDIS_ENABLED=true
REDIS_URL=redis://localhost:6379/0
REDIS_TTL_SECONDS=300
```

## Development Notes

- `app.py` is an interactive script and may need alignment with the local FAISS/OpenAI flow depending on your preferred runtime.
- Keep generated index files out of git for reproducibility.

## Deployment (Docker)

```bash
docker build -t enterprise-chatbot .
docker run --env-file .env -p 8000:8000 enterprise-chatbot
```

## License

MIT (or update to your preferred license)
