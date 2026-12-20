import json, pathlib
from dotenv import load_dotenv
load_dotenv()
from langfuse import observe, get_client
from app.main import ask
from app.log import get_logger

log = get_logger(__name__)

out = pathlib.Path("evals/results")
out.mkdir(parents=True, exist_ok=True)


@observe(name = "evaluate_questions")
def run_one(g):
    """Run evaluation for a single question"""
    answer , chunks = ask(g["question"])
    return answer, chunks, get_client().get_current_trace_id()

def main():
    """Run evaluation for all questions in the golden set."""
    rows = []

    for line in open("data/eval/golden.jsonl"):
        g = json.loads(line)
        answer, chunks, trace_id = run_one(g)
        rows.append({
            **g, "response": answer,
            "retrieved_context":[c["text"] for c in chunks],
            "retrieved_sources":[c["source"] for c in chunks],
            "trace_id": trace_id
        })
        log.info(f"saved {len(rows)} answers to {out/'answers.json'}")

    json.dump(rows, open(out/ "answers.json", "w"), indent=2, ensure_ascii=False)
    get_client().flush()  # flush events to Langfuse before exiting
    log.info(f"saved {len(rows)} answers to {out/'answers.json'}")

if __name__ == "__main__":
    main()