from dotenv import load_dotenv
import os
from ingestion import ingest, COLLECTION
from qdrant_client import QdrantClient
from langchain_community.vectorstores import Qdrant
from langchain_openai import OpenAIEmbeddings

QDRANT_URL= os.getenv("QDRANT_URL", "http://localhost:6333")

def get_vectorstore() -> Qdrant:
    embeddings = OpenAIEmbeddings(model="text-embedding-3-small")
    client = QdrantClient(url=QDRANT_URL)
    return Qdrant(client=client, collection_name=COLLECTION, embeddings=embeddings)

def retrieve_chunks(query: str, k:int):
    vs= get_vectorstore()
    docs= vs.similarity_search_with_score(query, k=k)  # Returns: List[Tuple[Document, score]]
    results = []
    for doc, score in docs:
        results.append(
            {
                "text": doc.page_content,
                "score": float(score),
                "source": doc.metadata.get("source"),
                "doc_id": doc.metadata.get("doc_id"),
                "chunk_id": doc.metadata.get("chunk_id"),
            }
        )

    return results