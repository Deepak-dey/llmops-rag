# llmops-rag

Production-style LLMOps for a RAG app: Langfuse tracing, Ragas evaluation gate in CI, prompt versioning, and cost/latency tracking.

> **Status: work in progress.** Only the baseline RAG and logging exist today (see the progress log). Tracing, evaluation, CI gates, prompt versioning, cost tracking and deployment are planned, not built. Items are ticked only when they are in the repo.

## What this project is

A small retrieval-augmented generation (RAG) service, built to practise the operational side of LLM systems: how to observe it, measure its quality, stop regressions from shipping, and deploy it. The RAG itself is deliberately simple so the focus stays on the engineering around it.

## Documents used

Documentation pages from the [MLflow](https://github.com/mlflow/mlflow) project (Apache License 2.0, copyright Databricks, Inc.), copied unmodified on 2026-12-17. This project is not affiliated with or endorsed by MLflow or Databricks.

Only openly licensed public documents are used, listed with their source and license in [`data/docs/NOTICE.md`](data/docs/NOTICE.md). No private, employer or confidential data is in this repo. The ingested documents are third-party material: they are not covered by this repo's license and remain under their original license and copyright.

## Quickstart

```bash
git clone https://github.com/Deepak-dey/llmops-rag.git
cd llmops-rag
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` file (git-ignored, never commit it).

OpenAI:
```
LLM_API_KEY=sk-...
LLM_MODEL=gpt-4o-mini
LOG_LEVEL=INFO
```

Local with Ollama (run `ollama pull llama3.2` first):
```
LLM_BASE_URL=http://localhost:11434/v1
LLM_MODEL=llama3.2
LOG_LEVEL=INFO
```

Index the docs, then ask questions:
```bash
python -m app.ingest
python -m app.main "a question your docs clearly answer"
python -m app.main "a question your docs do NOT cover"   # should say it doesn't know
```

Debug with more detail: `LOG_LEVEL=DEBUG python -m app.main "your question"`

## Project layout

```
app/
  ingest.py     # chunk documents and index them into Chroma
  retrieve.py   # top-k retrieval
  generate.py   # grounded prompt + LLM call
  main.py       # ask() and a small CLI
  log.py        # logger setup
data/docs/      # source documents (public only)
.chroma/        # local vector store (git-ignored)
```

## Design notes

- **Chunking:** 800 characters with 100 overlap. Overlap keeps a sentence that straddles a boundary retrievable from at least one chunk. Without it, answers split across chunks get lost.
- **Grounded prompt:** the model is told to answer only from the context and to say it doesn't know otherwise. Without this instruction it fills gaps with invented answers.
- **Temperature 0:** keeps runs comparable, which matters once evaluation scores are used as a gate.
- **Logging, not print:** levels are set via `LOG_LEVEL`. API keys, full prompts, retrieved text and user questions are never logged at INFO. Log counts, sizes, IDs and timings. Content appears only at DEBUG, which is off by default.

## Progress log

| Day | Status | What was done |
|---|---|---|
| 1 | Done | Baseline RAG working end-to-end: `ingest`, `retrieve`, `generate`, `main`, logging, `.chroma` local ingestion (`python -m app.ingest`), and local Ollama (`llama3.2`) grounded query verification |
| 2 | Next | Langfuse tracing on `retrieve` and `generate`, trace ID in logs |

Day 1 notes: Fixed logger return type (`logging.Logger`), ingest log formatting, `tokenizers<1.0.0` pin for ChromaDB ONNX embeddings, and chat message `"content"` key. Verified local ingestion and grounded `"I don't know"` fallback with `llama3.2`.

## Roadmap

### Phase 1: LLMOps core (days 2 to 10)
- [ ] Langfuse tracing, trace ID logged per request
- [ ] Hand-written golden set (25 to 30 questions with reference answers) in `data/eval/golden.jsonl`
- [ ] `evals/run_ragas.py`: faithfulness, context recall, factual correctness saved to JSON
- [ ] Pytest quality gate with thresholds slightly under the baseline scores
- [ ] GitHub Actions: lint and tests on push, small eval subset on pull requests, key in repo secrets
- [ ] Prompt versioning in `prompts/`, with a score comparison between versions
- [ ] Token, cost and latency tracking, cost per query written down
- [ ] Dockerfile and image build and push to GHCR
- [ ] Regression case study: deliberately break retrieval, show CI failing, before/after score table

### Phase 2: Production-grade deployment
- [ ] FastAPI service with health and readiness endpoints
- [ ] Config and secrets handled properly (ConfigMap vs Secret)
- [ ] Kubernetes Deployment and Service with probes and resource limits
- [ ] Autoscaling (HPA)
- [ ] Rolling update and rollback, demonstrated with a deliberately bad image
- [ ] Terraform for infrastructure
- [ ] Monitoring and alerting on latency, cost and quality drift

### Phase 3: Improvement, measured
- [ ] Hybrid search (keyword plus vector)
- [ ] Reranking
- [ ] Each change measured against the golden set, with before/after numbers
- [ ] Failure analysis: which questions fail and why

## License

- **Code in this repo:** [MIT License](LICENSE).
- **Ingested documents in `data/docs/`:** not covered by the MIT License. Each remains under its original license and copyright, as recorded in `data/docs/NOTICE.md`, with credit to the original authors.
- **Dependencies:** each library keeps its own license.

Nothing here is legal advice.