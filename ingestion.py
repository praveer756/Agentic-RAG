import os
import hashlib
from dotenv import load_dotenv
from typing import List, Dict
from langchain_community.document_loaders import PyPDFLoader, TextLoader, Docx2txtLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings
from langchain_community.vectorstores import Qdrant
from qdrant_client import QdrantClient
from qdrant_client.http import models as qm
import sqlite3
from langchain_core.documents import Document
from registry import init_registry, should_index, update_registry, get_file_info

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
DB= os.getenv("REGISTRY_DB", "default_registry.db")
COLLECTION = "rag_docs"

def detect_loader(path: str):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        return PyPDFLoader(path)
    if ext in [".txt", ".md"]:
        return TextLoader(path, encoding="utf-8")
    if ext in [".docx"]:
        return Docx2txtLoader(path)
    raise ValueError(f"Unsupported file type: {ext}")

def mask_pii(text: str) -> str:
    # Basic starter rules. Replace with Presidio later.
    import re
    text = re.sub(r"\b\d{4} \d{4} \d{4}\b", "[AADHAR_MASKED]", text)
    text = re.sub(r"\b[\w\.-]+@[\w\.-]+\.\w+\b", "[EMAIL_MASKED]", text)
    text = re.sub(r"\b\d{10}\b", "[PHONE_MASKED]", text)
    return text

def stable_id(source: str, chunk_index: int, chunk_text: str) -> str:
    raw = f"{source}|{chunk_index}|{chunk_text}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()

def load_documents(file_paths: List[str]) -> List[Document]:
    docs = []
    for path in file_paths:
        loader = detect_loader(path)
        loaded = loader.load()
        for d in loaded:
            d.page_content = mask_pii(d.page_content.strip())
            d.metadata = d.metadata or {}
            d.metadata["source"] = path
        docs.extend(loaded)
    return docs

def chunk_documents(docs: List[Document], doc_id: str) -> List[Document]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=800,
        chunk_overlap=120,
        separators=["\n\n", "\n", ". ", " ", ""]
    )
    chunks = splitter.split_documents(docs)
    for i, c in enumerate(chunks):
        c.metadata["doc_id"] = doc_id
        c.metadata["chunk_index"] = i
        c.metadata["chunk_id"] = stable_id(
            c.metadata.get("source", "unknown"),
            i,
            c.page_content
        )
    return chunks

def delete_ingested_file(file_name:str):

    conn = sqlite3.connect(DB)
    cur = conn.cursor()
    cur.execute("DELETE FROM document_registry WHERE source_name= ?", (file_name,)
    )
    conn.commit()
    conn.close()


def ingest(file_paths: List[str]) -> Dict:
    init_registry()
    embeddings = OpenAIEmbeddings(model="text-embedding-3-small")

    indexed_files = 0
    total_docs = 0
    total_chunks = 0
    skipped = 0

    for path in file_paths:
        check = should_index(path)
        doc_id = check["doc_id"]
        info = check["info"]
        if not check["needs_index"]:
            skipped += 1
            continue
        try:
            docs = load_documents([path])
            chunks = chunk_documents(docs, doc_id)

            Qdrant.from_documents(
                documents=chunks,
                embedding=embeddings,
                url=QDRANT_URL,
                collection_name=COLLECTION,
            )

            update_registry(
                doc_id=doc_id,
                info=info,
                chunk_count=len(chunks),
                status="indexed",
                collection_name=COLLECTION,
            )

            indexed_files += 1
            total_docs += len(docs)
            total_chunks += len(chunks)

        except Exception as e:
            update_registry(
                doc_id=doc_id,
                info=info,
                chunk_count=0,
                status="failed",
                collection_name=COLLECTION,
                error_message=str(e),
            )
            raise

    return {
        "indexed_files": indexed_files,
        "skipped_files": skipped,
        "documents": total_docs,
        "chunks": total_chunks,
        "collection": COLLECTION,
    }

if __name__ == "__main__":
    # Example usage
    files = [
        "rag_dataset.pdf"
    ]
    print(ingest(files))
    # delete_ingested_file("rag_dataset.pdf")
    # print(get_file_info(files[0]))
    

    
    