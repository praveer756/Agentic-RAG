from pathlib import Path
import requests
import streamlit as st
from datetime import datetime

st.set_page_config(
    page_title="RAG Assistant",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
if "api_base" not in st.session_state:
    st.session_state.api_base = "http://127.0.0.1:8000"

# HELPER FUNCTIONS

def api_request(method: str, url: str, *, json_body=None, timeout: int = 120):
    try:
        response = requests.request(method=method, url=url, json=json_body, timeout=timeout)
        if response.headers.get("content-type", "").startswith("application/json"):
            payload = response.json()
        else:
            payload = {"raw": response.text}
        return response.ok, response.status_code, payload
    except requests.RequestException as exc:
        return False, 0, {"error": str(exc)}

def display_chat_message(role: str, content: str, citations: list | None = None, timestamp: str | None = None):
    """Display a chat message with proper formatting."""
    if role == "user":
        with st.chat_message("user"):
            st.markdown(content)
            if timestamp:
                st.caption(f"📅 {timestamp}")
    else:
        with st.chat_message("assistant"):
            st.markdown(content)
            if citations:
                st.markdown("---")
                st.markdown("**📚 Sources:**")
                for citation in citations:
                    if isinstance(citation, dict):
                        source = citation.get("source", "Unknown")
                        idx = citation.get("index", "")
                        st.markdown(f"- [{idx}] {source}")
            if timestamp:
                st.caption(f"📅 {timestamp}")

# SIDEBAR: CONFIG & DOCUMENT MANAGEMENT

with st.sidebar:
    st.title("⚙️ Settings")
    
    api_base = st.text_input(
        "FastAPI Base URL",
        value=st.session_state.api_base,
        help="URL where uvicorn is running"
    )
    st.session_state.api_base = api_base
    
    st.divider()
    
    # ---- UPLOAD SECTION ----
    st.subheader("📤 Ingest Documents")
    uploaded = st.file_uploader(
        "Upload a document",
        type=["pdf", "txt", "md", "docx"],
        help="PDF, TXT, Markdown, or Word documents"
    )
    
    if uploaded is not None:
        uploads_dir = Path("uploads")
        uploads_dir.mkdir(parents=True, exist_ok=True)
        local_file = uploads_dir / uploaded.name
        local_file.write_bytes(uploaded.read())
        
        if st.button("✅ Index Document", use_container_width=True):
            with st.spinner("Indexing document..."):
                body = {"file_paths": [str(local_file)]}
                ok, status, payload = api_request(
                    "POST", f"{api_base}/ingest", json_body=body
                )
                if ok:
                    st.success("✨ Document indexed successfully!")
                else:
                    if isinstance(payload, dict):
                        st.error(f"Failed to index document: {payload.get('error', 'Unknown error')}")
                    else:
                        st.error("Failed to index document: Unknown error")
    
    st.divider()
    
    # ---- DOCUMENT MANAGEMENT ----
    if st.checkbox("📋 Manage Documents"):
        if st.button("Refresh registry", use_container_width=True):
            ok, status, payload = api_request("GET", f"{api_base}/registry", timeout=30)
            if ok and isinstance(payload, dict):
                raw_docs = payload.get("documents", [])
                docs: list[dict] = raw_docs if isinstance(raw_docs, list) else []
                st.markdown(f"**Indexed documents: {len(docs)}**")
                for doc in docs:
                    if isinstance(doc, dict):
                        col1, col2 = st.columns([3, 1])
                        with col1:
                            st.caption(f"📄 {doc.get('source_path', 'Unknown')}")
                        with col2:
                            if st.button("🗑️", key=f"del_{doc.get('doc_id')}"):
                                del_body = {"source_name": Path(str(doc.get('source_path', ''))).name}
                                del_ok, _, del_payload = api_request(
                                    "POST", f"{api_base}/delete", json_body=del_body
                                )
                                if del_ok:
                                    st.success("Deleted!")
                                else:
                                    st.error("Delete failed")
            else:
                st.error("Failed to fetch registry")
    
    st.divider()
    st.caption("💡 Tip: Upload documents, then ask questions in the chat below.")

# MAIN: CHAT INTERFACE

st.title("🤖 RAG Assistant")
st.markdown("Ask questions about your indexed documents.")

# Chat container for scrolling
chat_container = st.container()

# Input area at bottom
st.divider()

input_col, clear_col = st.columns([4, 1])

with input_col:
    user_query = st.text_input(
        "Ask a question...",
        placeholder="What is this about? What can you tell me...",
        label_visibility="collapsed"
    )

with clear_col:
    if st.button("🗑️ Clear", use_container_width=True, help="Clear chat history"):
        st.session_state.chat_history = []
        st.rerun()

# Process query
if user_query:
    # Display chat history
    with chat_container:
        for item in st.session_state.chat_history:
            display_chat_message(
                "user",
                item["question"],
                timestamp=item.get("timestamp")
            )
            display_chat_message(
                "assistant",
                item["answer"],
                citations=item.get("citations"),
                timestamp=item.get("timestamp")
            )
        
        # Current query
        display_chat_message("user", user_query, timestamp=datetime.now().strftime("%H:%M"))
    
    # Call /ask endpoint
    with st.spinner("🔍 Searching and generating answer..."):
        body = {"query": user_query, "k": 4}
        ok, status, payload = api_request("POST", f"{api_base}/ask", json_body=body)
        
        if ok and isinstance(payload, dict):
            answer = payload.get("answer", "No answer generated")
            raw_citations = payload.get("citations", [])
            citations = raw_citations if isinstance(raw_citations, list) else []
            
            # Add to history
            st.session_state.chat_history.append({
                "question": user_query,
                "answer": answer,
                "citations": citations,
                "timestamp": datetime.now().strftime("%H:%M")
            })
            
            # Display current response
            with chat_container:
                display_chat_message(
                    "assistant",
                    answer,
                    citations=citations,
                    timestamp=datetime.now().strftime("%H:%M")
                )
            
            st.rerun()
        else:
            if isinstance(payload, dict):
                st.error(f"❌ Failed to get answer: {payload.get('error', 'Unknown error')}")
            else:
                st.error("❌ Failed to get answer: Unknown error")

# Display chat history if empty and query was processed
elif st.session_state.chat_history:
    with chat_container:
        for item in st.session_state.chat_history:
            display_chat_message(
                "user",
                item["question"],
                timestamp=item.get("timestamp")
            )
            display_chat_message(
                "assistant",
                item["answer"],
                citations=item.get("citations"),
                timestamp=item.get("timestamp")
            )
else:
    st.info("📝 Upload documents in the sidebar, then ask your first question!")
