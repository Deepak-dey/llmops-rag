# llmops-rag

Production-style LLMOps for a RAG app: Langfuse tracing, Ragas evaluation gate in CI, prompt versioning, and cost/latency tracking.

> **Status: work in progress.** The baseline RAG, logging and Langfuse tracing are done. Evaluation, CI gates, prompt versioning, cost tracking, deployment and scaling are planned, not built. Items are ticked only when they are in the repo and verified.

## What this project is

A small retrieval-augmented generation (RAG) service, built to practise the operational side of LLM systems: how to observe it, measure its quality, stop regressions from shipping, deploy it, and scale it. The RAG itself is deliberately simple so the focus stays on the engineering around it.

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
LLM_API_BASE=http://localhost:11434/v1
LLM_MODEL=llama3.2
LOG_LEVEL=INFO
```

Langfuse tracing (keys from your Langfuse project settings; use the host for your region):
```
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_HOST=https://cloud.langfuse.com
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
  retrieve.py   # top-k retrieval (traced)
  generate.py   # grounded prompt + LLM call (traced via Langfuse's OpenAI wrapper)
  main.py       # ask() and a small CLI; logs the trace ID per request
  log.py        # logger setup
data/docs/      # source documents (public only) + NOTICE.md
.chroma/        # local vector store (git-ignored)
LICENSE         # MIT, for the code in this repo
```

## Design notes

- **Chunking:** 800 characters with 100 overlap. Overlap keeps a sentence that straddles a boundary retrievable from at least one chunk. Without it, answers split across chunks get lost.
- **Grounded prompt:** the model is told to answer only from the context and to say it doesn't know otherwise. Without this instruction it fills gaps with invented answers.
- **Temperature 0:** keeps runs comparable, which matters once evaluation scores are used as a gate.
- **Logging, not print:** levels are set via `LOG_LEVEL`. API keys, full prompts, retrieved text and user questions are never logged at INFO. Log counts, sizes, IDs and timings. Content appears only at DEBUG, which is off by default.
- **Tracing:** Langfuse records one trace per request with a retrieve span and an LLM generation (model, tokens, latency, cost). Logs say what the application did; traces show where time and cost went per request. The trace ID is logged so the two can be joined. Traces contain retrieved text and questions, so only public documents are traced.

## Progress log

| Day | Status | What was done |
|---|---|---|
| 1 | Done | Baseline RAG working end-to-end: `ingest`, `retrieve`, `generate`, `main`, logging, `.chroma` local ingestion (`python -m app.ingest`), and local Ollama (`llama3.2`) grounded query verification |
| 2 | Done | Langfuse tracing added to `retrieve`, `generate` and `ask`, trace ID logged. Verified in the Langfuse UI: 2 requests produced 2 traces and 6 observations (3 per request). |
| 3 | Next | Hand-written golden eval set (25 to 30 questions) |

Day 1 notes: Fixed logger return type (`logging.Logger`), ingest log formatting, `tokenizers<1.0.0` pin for ChromaDB ONNX embeddings, and chat message `"content"` key. Verified local ingestion and grounded `"I don't know"` fallback with `llama3.2`.

Day 2 notes: Each request now produces one trace named `ask` with a retrieve span and an LLM generation, so latency and token use can be attributed per stage instead of guessed. Without tracing there is no way to tell whether a slow or costly answer came from retrieval or from the model.

## Roadmap

### Phase 1: LLMOps core (days 2 to 10)
- [x] Langfuse tracing, trace ID logged per request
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

### Phase 4: Scale (500 to 5M+ chunks, and high traffic)
Starts only after the golden set and eval gate exist, so every scaling change (quantization, ANN indexes, caching) can be checked for quality loss.
- [ ] Capacity math written up: memory per vector count, index overhead, ingest throughput, LLM concurrency and cost per query
- [ ] Production vector store (pgvector, Qdrant or Milvus) replacing local Chroma
- [ ] Queue-based, idempotent, batched ingestion with incremental re-indexing
- [ ] Benchmark on a large public corpus at 500, 50k, 500k and 5M chunks: ingest throughput, index size, ANN recall@k vs exact search
- [ ] Load test (Locust or k6) with a stubbed LLM first: p50, p95, p99 latency
- [ ] Caching (exact and semantic), async workers, autoscaling on queue depth, provider fallback
- [ ] Results table in this README stating which sizes were actually run and which were extrapolated

## License

- **Code in this repo:** [MIT License](LICENSE).
- **Ingested documents in `data/docs/`:** not covered by the MIT License. Each remains under its original license and copyright, as recorded in `data/docs/NOTICE.md`, with credit to the original authors.
- **Dependencies:** each library keeps its own license.

Nothing here is legal advice.