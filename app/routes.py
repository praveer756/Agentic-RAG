from fastapi import APIRouter, HTTPException
import os
from typing import List, Optional
from dotenv import load_dotenv
from pydantic import BaseModel, Field

from ingestion import ingest
from qdrant_client import QdrantClient
from langchain_openai import OpenAIEmbeddings, ChatOpenAI

from app.helper import get_db_conn, get_doc_id_by_source_name, delete_registry_row, delete_qdrant_points 
from retrieval import retrieve_chunks
from generation import generate_answer

load_dotenv()

QDRANT_URL= os.getenv("QDRANT_URL", "http://localhost:6333")
REGISTRY_DB= os.getenv("REGISTRY_DB", "registry.db")

#Data Models
class IngestRequest(BaseModel):
    file_paths: List[str]

class DeleteRequest(BaseModel):
    source_name: str

class RetrievalRequest(BaseModel):
    query: str
    k: int= Field(default=4, ge=1, le=20)

class AskRequest(BaseModel):
    query: str
    k: int = Field(default=4, ge=1, le=20)

router= APIRouter()

@router.get("/health")
def health():
    try:
        client = QdrantClient(url=QDRANT_URL)
        client.get_collections()
        return {"status": "ok", "qdrant": "reachable", "db": REGISTRY_DB}
    except Exception as e:
        return {"status": "degraded", "error": str(e), "db": REGISTRY_DB}


@router.post("/ingest")
def ingest_docs(req: IngestRequest):
    try:
        result = ingest(req.file_paths)
        return {"ok": True, "result": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {str(e)}")


@router.post("/delete")
def delete_doc(req: DeleteRequest):
    doc_id = get_doc_id_by_source_name(req.source_name)
    if not doc_id:
        raise HTTPException(status_code=404, detail="Document not found in registry")

    try:
        delete_qdrant_points(doc_id)
        deleted_rows = delete_registry_row(doc_id)
        return {
            "ok": True,
            "source_name": req.source_name,
            "doc_id": doc_id,
            "registry_rows_deleted": deleted_rows,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Delete failed: {str(e)}")


@router.post("/retrieve")
def retrieve(req: RetrievalRequest):
    try:
        hits= retrieve_chunks(req.query, req.k)

        return {"ok": True, "hits": hits}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Retrieve failed: {str(e)}")


@router.post("/ask")
def ask(req: AskRequest):
    try:
        docs= retrieve_chunks(req.query, req.k)
        answer, citations= generate_answer(req.query, docs)

        return {"ok": True, "answer": answer, "citations": citations}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ask failed: {str(e)}")


@router.get("/registry")
def list_registry():
    conn = get_db_conn()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT doc_id, source_name, source_path, chunk_count, status, indexed_at
        FROM document_registry
        ORDER BY indexed_at DESC
        """
    )
    rows = cur.fetchall()
    conn.close()

    data = []
    for r in rows:
        data.append(
            {
                "doc_id": r[0],
                "source_name": r[1],
                "source_path": r[2],
                "chunk_count": r[3],
                "status": r[4],
                "indexed_at": r[5],
            }
        )
    return {"ok": True, "documents": data}

