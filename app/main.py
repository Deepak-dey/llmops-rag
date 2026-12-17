import sys
from app.log import get_logger
from app.retrieve import retrieve
from app.generate import generate

log = get_logger(__name__)

def ask(query):
    """ Ask a question and return the answer using the RAG pipeline."""
    chunks = retrieve(query)
    return generate(query, chunks), chunks


if __name__ == "__main__":
    answer, chunks = ask(" ".join(sys.argv[1:]))
    log.info("answer: %s", answer, extra={"chunks": len(chunks)})
    log.info("sources: %s", [c["source"] for c in chunks])
    print(answer)
    print("\nSources:", sorted({c["source"] for c in chunks}))
    