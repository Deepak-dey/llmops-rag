"""Top-k vector retrieval from the local ChromaDB collection, traced with Langfuse."""
import time

import chromadb
from chromadb.errors import NotFoundError
from langfuse import observe

from app.log import get_logger

log = get_logger(__name__)

@observe()
def retrieve(query, k=4):
    """Retrieve documents from ChromaDB based on a query or question."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Query must not be empty")
    t0 = time.perf_counter()
    try:
        col = chromadb.PersistentClient(path=".chroma").get_collection("documents")
    except NotFoundError as e:
        raise RuntimeError("Vector index not built. Run: python -m app.ingest") from e
    r = col.query(query_texts=[query], n_results=k)
    ms = (time.perf_counter() - t0) * 1000
    log.info("retrieved %d chunks for query (k=%d latency_ms=%.1f )", len(r["documents"][0]), k, ms)
    return [{"text": t, "source": m["source"]}
            for t, m in zip(r["documents"][0], r["metadatas"][0])]