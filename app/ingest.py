"""Chunk public documents under data/docs and upsert them into ChromaDB."""

import pathlib

import chromadb

from app.log import get_logger

log = get_logger(__name__)

CHUNK, OVERLAP = 800, 100

def chunk(text):
    """Chunk text into smaller pieces."""
    
    step = CHUNK - OVERLAP
    return [text[i:i+CHUNK] for i in range(0, len(text), step)]


def main():
    """ Main function to ingest documents into ChromaDB. """
    
    col = chromadb.PersistentClient(path = ".chroma").get_or_create_collection("documents")
    ids, docs, metas = [], [], []
    for p in sorted(pathlib.Path("data/docs").rglob("*")):
        if p.name in {"NOTICE.md", "MLFLOW_LICENSE.txt"}:
            continue
        if p.suffix not in (".md", ".mdx", ".txt"):
            continue
        for i , c in enumerate(chunk(p.read_text(errors="ignore"))):
            ids.append(f"{p}:{i}"); docs.append(c); metas.append({"source": str(p)})
    col.upsert(ids=ids, documents=docs, metadatas=metas)
    log.info("indexed %d documents from %s", len(ids), "data/docs")


if __name__ == "__main__":
    main()