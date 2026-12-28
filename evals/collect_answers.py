"""Run the golden evaluation set through ask() and save answers with trace IDs."""

import json
import os
import pathlib
import time

from dotenv import load_dotenv
from langfuse import get_client, observe

from app.log import get_logger
from app.main import ask

load_dotenv()

GOLDEN_PATH = os.getenv("GOLDEN_PATH", "data/eval/golden.jsonl")
log = get_logger(__name__)
OUT = pathlib.Path("evals/results")


@observe(name="eval_question")
def run_one(g):
    """Run a single golden-set question through ask() and return answer, chunks, and trace ID."""
    answer, chunks = ask(g["question"])
    return answer, chunks, get_client().get_current_trace_id()


def main():
    """Run all golden-set questions through the app and save answers with trace IDs."""
    OUT.mkdir(parents=True, exist_ok=True)
    with open(GOLDEN_PATH) as f:
        golden = [json.loads(line) for line in f]

    rows = []
    for g in golden:
        answer, chunks, trace_id = run_one(g)
        log.info("answered id=%s category=%s chunks=%d", g["id"], g["category"], len(chunks))
        if g is not golden[-1]:
            time.sleep(10)
        rows.append({
            **g,
            "response": answer,
            "retrieved_contexts": [c["text"] for c in chunks],
            "retrieved_sources": [c["source"] for c in chunks],
            "trace_id": trace_id,
        })

    with open(OUT / "answers.json", "w") as f:
        json.dump(rows, f, indent=2, ensure_ascii=False)
    get_client().flush()
    log.info("saved %d answers to %s", len(rows), OUT / "answers.json")


if __name__ == "__main__":
    main()