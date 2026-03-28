import os
import sqlite3
from typing import List, Optional
from dotenv import load_dotenv

from ingestion import COLLECTION
from qdrant_client import QdrantClient
from qdrant_client.http import models as qm

from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain_community.vectorstores import Qdrant

load_dotenv()

REGISTRY_DB= os.getenv("REGISTRY_DB", "registry.db")
QDRANT_URL= os.getenv('QDRANT_URL', "http://localhost:6333")

def get_db_conn():
    return sqlite3.connect(REGISTRY_DB)


def get_doc_id_by_source_name(source_name: str) -> Optional[str]:
    conn = get_db_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT doc_id FROM document_registry WHERE source_name = ?",
        (source_name,),
    )
    row = cur.fetchone()
    conn.close()
    return row[0] if row else None


def delete_registry_row(doc_id: str) -> int:
    conn = get_db_conn()
    cur = conn.cursor()
    cur.execute("DELETE FROM document_registry WHERE doc_id = ?", (doc_id,))
    affected = cur.rowcount
    conn.commit()
    conn.close()
    return affected


def delete_qdrant_points(doc_id: str) -> None:
    client = QdrantClient(url=QDRANT_URL)
    client.delete(
        collection_name=COLLECTION,
        points_selector=qm.FilterSelector(
            filter=qm.Filter(
                must=[
                    qm.FieldCondition(
                        key="metadata.doc_id",
                        match=qm.MatchValue(value=doc_id),
                    )
                ]
            )
        ),
        wait=True,
    )




