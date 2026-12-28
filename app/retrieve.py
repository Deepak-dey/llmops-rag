"""Top-k vector retrieval from the local ChromaDB collection, traced with Langfuse."""

import chromadb
from langfuse import observe

from app.log import get_logger

log = get_logger(__name__)

@observe()
def retrieve(query, k=4):
    """Retrieve documents from ChromaDB based on a query or question."""
    col = chromadb.PersistentClient(path=".chroma").get_collection("documents")
    r = col.query(query_texts=[query], n_results=k)
    log.info("retrieved %d chunks for query (k=%d)", len(r["documents"][0]), k)
    return [{"text": t, "source": m["source"]}
            for t, m in zip(r["documents"][0], r["metadatas"][0])]