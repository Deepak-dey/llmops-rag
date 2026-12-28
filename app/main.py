"""RAG pipeline entrypoint and CLI that traces each request with Langfuse."""

import sys

from langfuse import get_client, observe

from app.generate import PROMPT_VERSION, generate
from app.log import get_logger
from app.retrieve import retrieve

log = get_logger(__name__)

@observe(name = "ask")
def ask(query):
    """ Ask a question and return the answer using the RAG pipeline."""
    get_client().update_current_span(
        version=PROMPT_VERSION,
        metadata={"prompt_version": PROMPT_VERSION},
    )
    chunks = retrieve(query)
    answer = generate(query, chunks)
    log.info("trace_id=%s chunks=%d", get_client().get_current_trace_id(), len(chunks))
    return answer, chunks


if __name__ == "__main__":
    answer, chunks = ask(" ".join(sys.argv[1:]))
    print(answer)
    print("\nSources:", sorted({c["source"] for c in chunks}))
    get_client().flush()  # flush events to Langfuse before exiting
    