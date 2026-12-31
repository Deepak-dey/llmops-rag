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

def read_text_file(path: pathlib.Path) -> str | None:
    """Read a UTF-8 text file, returning None for empty or binary files."""
    raw = path.read_bytes()
    if not raw or b"\x00" in raw:
        log.warning("skipping empty or binary file: %s", path)
        return None
    try:
        txt =raw.decode("utf-8")
    except UnicodeDecodeError:
        log.warning("skipping non-UTF-8 file: %s", path)
        return None
    if not txt.strip():
        log.warning("skipping whitespace-only file: %s", path)
        return None
    return txt


def main():
    """ Main function to ingest documents into ChromaDB. """
    
    col = chromadb.PersistentClient(path = ".chroma").get_or_create_collection("documents")
    ids, docs, metas = [], [], []
    for p in sorted(pathlib.Path("data/docs").rglob("*")):
        if p.name in {"NOTICE.md", "MLFLOW_LICENSE.txt"}:
            continue
        if p.suffix not in (".md", ".mdx", ".txt"):
            continue
        text = read_text_file(p)
        if text is None:
            continue
        for i , c in enumerate(chunk(text)):
            ids.append(f"{p}:{i}"); docs.append(c); metas.append({"source": str(p)})
    col.upsert(ids=ids, documents=docs, metadatas=metas)
    log.info("indexed %d documents from %s", len(ids), "data/docs")


if __name__ == "__main__":
    main()