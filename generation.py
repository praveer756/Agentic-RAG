from langchain_openai import ChatOpenAI

def generate_answer(query: str, docs):
    context_blocks = []
    citations = []
    for i, d in enumerate(docs, start=1):
        context_blocks.append(f"[{i}] {d.get('text', '')}")
        citations.append(
            {
                "index": i,
                "source": d.get("source"),
                "doc_id": d.get("doc_id"),
                "chunk_id": d.get("chunk_id"),
            }
        )

    context = "\n\n".join(context_blocks)

    prompt = (
        "You are a grounded RAG assistant.\n"
        "Answer only from the provided context.\n"
        "If the answer is not present, say: I do not know based on current documents.\n"
        "Always cite sources as [1], [2], etc.\n\n"
        f"Question: {query}\n\n"
        f"Context:\n{context}\n\n"
        "Answer:"
    )

    llm = ChatOpenAI(model="gpt-4.1-mini", temperature=0)
    answer = llm.invoke(prompt).content
    return answer, citations