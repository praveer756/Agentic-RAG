# Agentic RAG

A lightweight Retrieval-Augmented Generation (RAG) project with:

- Document ingestion (PDF, TXT, MD, DOCX)
- Vector storage in Qdrant
- FastAPI backend for ingest, retrieve, and ask
- Streamlit UI for document upload and chat
- SQLite registry for tracking indexed documents

## Project Structure

- `ingestion.py`: Loads files, chunks text, creates embeddings, and stores vectors in Qdrant.
- `retrieval.py`: Similarity search over indexed chunks.
- `generation.py`: LLM answer generation grounded in retrieved context.
- `registry.py`: SQLite registry for indexing metadata and status.
- `app/main.py`: FastAPI app entrypoint.
- `app/routes.py`: API routes (`/ingest`, `/retrieve`, `/ask`, etc.).
- `streamlit_app.py`: Web UI for upload, registry management, and chat.

## Prerequisites

- Python 3.10+
- Docker Desktop (for Qdrant)
- OpenAI API key

## Setup

1. Create and activate a virtual environment (if not already active).
2. Install dependencies:

```powershell
pip install -r requirements.txt
```

3. Create a `.env` file in the project root:

```env
OPENAI_API_KEY=your_openai_api_key
QDRANT_URL=http://localhost:6333
REGISTRY_DB=registry.db
```

## Start Qdrant

Make sure Docker Desktop is running, then start Qdrant:

```powershell
docker run -d --name qdrant -p 6333:6333 qdrant/qdrant:latest
```

If a container named `qdrant` already exists, start it with:

```powershell
docker start qdrant
```

## Ingest Documents

You can ingest files either through API/UI, or directly by calling the script.

Direct script run:

```powershell
python ingestion.py
```

Note: The default example in `ingestion.py` expects a file named `rag_dataset.pdf` in the project root.

## Run FastAPI Server

```powershell
uvicorn app.main:app --reload
```

API docs:

- http://127.0.0.1:8000/docs

## Run Streamlit UI

In a second terminal:

```powershell
streamlit run streamlit_app.py
```

## API Examples

Health check:

```powershell
Invoke-RestMethod -Method Get -Uri "http://127.0.0.1:8000/health"
```

Ask question:

```powershell
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/ask" `
	-ContentType "application/json" `
	-Body '{"query":"What is this document about?","k":1}'
```

Retrieve chunks:

```powershell
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/retrieve" `
	-ContentType "application/json" `
	-Body '{"query":"Summarize key points","k":4}'
```

Ingest via API:

```powershell
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/ingest" `
	-ContentType "application/json" `
	-Body '{"file_paths":["uploads/sample.pdf"]}'
```

## Current Endpoints

- `GET /health`
- `POST /ingest`
- `POST /delete`
- `POST /retrieve`
- `POST /ask`
- `GET /registry`

## Notes

- Default Qdrant collection name is `rag_docs`.
- Registry is persisted in SQLite (`REGISTRY_DB`).
- If no relevant context is found, the generator is instructed to respond with:
	`I do not know based on current documents.`