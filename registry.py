import os
import sqlite3
import hashlib
from typing import List, Dict
from datetime import datetime

DB= os.getenv("REGISTRY_DB", "default_registry.db")

def init_registry(db_path: str= DB) -> None:
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS document_registry (
            doc_id TEXT PRIMARY KEY,
            source_path TEXT NOT NULL UNIQUE,
            source_name TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            size_bytes INTEGER NOT NULL,
            last_modified REAL NOT NULL,
            chunk_count INTEGER DEFAULT 0,
            collection_name TEXT NOT NULL,
            status TEXT NOT NULL,             -- pending | indexed | failed
            error_message TEXT,
            indexed_at TEXT
        )
        """
    )
    conn.commit()
    conn.close()

def compute_file_hash(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(8192), b""):
            h.update(block)
    return h.hexdigest()

def get_file_info(path: str) -> Dict:
    st = os.stat(path)
    return {
        "source_path": os.path.abspath(path),
        "source_name": os.path.basename(path),
        "size_bytes": st.st_size,
        "last_modified": st.st_mtime,
        "content_hash": compute_file_hash(path),
    }

def should_index(path: str, db_path: str = DB) -> Dict:
    info = get_file_info(path)
    doc_id = hashlib.sha256(info["source_path"].encode("utf-8")).hexdigest()

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute(
        "SELECT content_hash, status FROM document_registry WHERE doc_id = ?",
        (doc_id,)
    )
    row = cur.fetchone()
    conn.close()

    if row is None:
        return {"doc_id": doc_id, "needs_index": True, "reason": "new", "info": info}

    old_hash, old_status = row
    changed = old_hash != info["content_hash"]
    needs = changed or old_status != "indexed"

    return {
        "doc_id": doc_id,
        "needs_index": needs,
        "reason": "changed" if changed else "already_indexed",
        "info": info,
    }

def update_registry(
    doc_id: str,
    info: Dict,
    chunk_count: int,
    status: str,
    collection_name: str,
    error_message: str | None = None,
    db_path: str = DB,
) -> None:
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO document_registry (
            doc_id, source_path, source_name, content_hash, size_bytes, last_modified,
            chunk_count, collection_name, status, error_message, indexed_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(doc_id) DO UPDATE SET
            source_path=excluded.source_path,
            source_name=excluded.source_name,
            content_hash=excluded.content_hash,
            size_bytes=excluded.size_bytes,
            last_modified=excluded.last_modified,
            chunk_count=excluded.chunk_count,
            collection_name=excluded.collection_name,
            status=excluded.status,
            error_message=excluded.error_message,
            indexed_at=excluded.indexed_at
        """,
        (
            doc_id,
            info["source_path"],
            info["source_name"],
            info["content_hash"],
            info["size_bytes"],
            info["last_modified"],
            chunk_count,
            collection_name,
            status,
            error_message,
            datetime.now().isoformat(),
        ),
    )
    conn.commit()
    conn.close()