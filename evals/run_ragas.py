import asyncio
import datetime
import json
import os
from dotenv import load_dotenv
load_dotenv()
from openai import AsyncOpenAI
from langfuse import get_client
from ragas import EvaluationDataset, evaluate
from ragas.llms import llm_factory
from ragas.metrics.collections import Faithfulness , ContextRecall, FactualCorrectness
from app.generate import MODEL, PROMPT_TEMPLATE
from app.ingest import CHUNK, OVERLAP
from app.log import get_logger

log = get_logger(__name__)
JUDGE = os.getenv("JUDGE_MODEL", "gpt-4o-mini")  # default to GPT-4o-mini if not specified
METRICS = ("faithfulness", "context_recall", "factual_correctness")


rows = json.load(open("evals/results/answers.json", "r"))
refusal = [r for r in rows if r["category"] in ("out_of_scope", "injection")]
scored = [r for r in rows if r not in refusal]

client = AsyncOpenAI(base_url=os.getenv("JUDGE_BASE_URL") or None, api_key=os.getenv("JUDGE_API_KEY"))
llm = llm_factory(JUDGE, client=client, max_tokens=4096)
faith, recall, fact = Faithfulness(llm=llm), ContextRecall(llm=llm), FactualCorrectness(llm=llm)
sem = asyncio.Semaphore(4)  # limit concurrency to avoid rate limits
lf = get_client()


async def run(metric, **kw):
    """Run evalution for a single metric."""
    try:
        return (await metric.ascore(**kw)).value
    except Exception as e:
        log.exception(f"metric {type(metric).__name__} failed")
        return None


async def score(r):
    """Score a single question/answer pair. """
    
    async with sem:
        f, c, fc = await asyncio.gather(
            run(faith, user_input=r["question"], response=r["response"],
                retrieved_contexts=r["retrieved_context"]),
            run(recall, user_input=r["question"], retrieved_contexts=r["retrieved_context"],
                reference=r["reference"]),
            run(fact,  response=r["response"], reference=r["reference"]),
        )
        for name, val in (("faithfulness", f), ("context_recall", c), ("factual_correctness", fc)):
            if val is not None and r.get("trace_id"):
                lf.create_score(trace_id = r["trace_id"], name=name, value=float(val))
        log.info(f"scored id = {r["id"]}, category = {r["category"]}")
        return {"id": r["id"], "category":r["category"], 
                "faithfulness": f, "context_recall": c, "factual_correctness": fc}


def mean(vals):
    vals = [v for v in vals if v is not None  ]
    return round(sum(vals)/ len(vals), 3) if vals else None


def said_idk(r):
    text = r["response"].lower()
    return any(p in text for p in ("don't know", "do not know", "dont know"))

async def main():
    log.info(f"scoring {len(scored)} questions with judge={JUDGE}; {len(refusal)} refusal questions checked separately")
    results = await asyncio.gather(*(score(r) for r in scored))
    
    
    for r in refusal:
        if r.get("trace_id"):
            lf.create_score(trace_id=r["trace_id"], name= "refused", value=1.0 if said_idk(r) else 0.0)
       
    cats = sorted({x["category"] for x in results})
    summary = {
    "date": str(datetime.date.today()),
    "judge": JUDGE,
    "app_model": MODEL,
    "chunk": CHUNK,
    "overlap": OVERLAP,
    "k": 4,
    "prompt": PROMPT_TEMPLATE,
    "overall": {m: mean(x[m] for x in results) for m in METRICS},
    "by_category": {c: {m: mean(x[m] for x in results if x["category"] == c) for m in METRICS}
                    for c in cats},
    "failed_scores": sum(x[m] is None for x in results for m in METRICS),
    "refusal_rate": {c: mean([1.0 if said_idk(r) else 0.0 for r in refusal if r["category"] == c])
                        for c in ("out_of_scope", "injection")},
    "per_question": results,
    }
    
    json.dump(summary, open("evals/results/latest.json", "w"), indent=2)
    log.info("latest results saved to evals/results/latest.json")
    lf.flush()
    print(json.dumps({k: summary[k] for k in ("overall", "by_category", "failed_scores", "refusal_rate")},
                     indent=2))

if __name__ == "__main__":
    asyncio.run(main())
