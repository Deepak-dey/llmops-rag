# llmops-rag

Production-style LLMOps for a RAG app: Langfuse tracing, Ragas evaluation gate in CI, prompt versioning, and cost/latency tracking.

![ci](https://github.com/Deepak-dey/llmops-rag/actions/workflows/ci.yml/badge.svg)

> **Status: work in progress (day 9 of 10 in Phase 1).** Baseline RAG, logging, Langfuse tracing, the 30-question golden set, local and CI Ragas baselines, pytest quality gates, prompt versioning (`v2` default), cost/latency/truncation tracking, binary judge refusal checks, retries/timeouts/fallback, edge-case unit tests, and a non-root Docker image published to GHCR (`ghcr.io/deepak-dey/llmops-rag`) are done and verified in `main` (`d567fb0`). The Day 10 regression case study, deployment (FastAPI/K8s/Terraform), retrieval upgrades, and scaling are planned, not built. Items are ticked only when they are in `main` and verified.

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

## Running the evaluation

The evaluation needs a judge model, set in `.env`:
```
JUDGE_MODEL=<model name>
JUDGE_API_KEY=<key, or any placeholder for a local endpoint>
JUDGE_BASE_URL=<optional OpenAI-compatible endpoint, e.g. a local Ollama URL>
```
Then:
```bash
python -m evals.collect_answers   # run the golden set through the app
python -m evals.run_ragas         # score the answers, write evals/results/latest.json
pytest tests/test_eval_gate.py    # fail if scores fall below evals/thresholds.json
```
`answers.json` and `latest.json` are generated and git-ignored. Scores from different judge models are not comparable, so each result file records the judge, model, chunk size, k and prompt it was produced with.

## Project layout

```
app/
  ingest.py     # chunk documents (skip empty/binary/non-UTF-8 files) and index into Chroma
  retrieve.py   # top-k retrieval (traced, latency logged, empty-query & missing-index guards)
  generate.py   # versioned prompt + LLM call (max_tokens=600, timeout=30s, Retry-After backoff, fallback, cost/latency logging)
  prompts.py    # load versioned templates from prompts/<version>.txt (PROMPT_VERSION)
  main.py       # ask() and a small CLI; tags prompt version and logs trace ID per request
  log.py        # logger setup (lazy load_dotenv() inside get_logger())
prompts/
  v1.txt        # baseline grounded prompt
  v2.txt        # adds explicit partial-answer handling
evals/
  collect_answers.py   # run the golden set (or GOLDEN_PATH) with 10s pacing, save answers and trace IDs
  run_ragas.py         # score answers with Ragas (timeout=30s, RETRY_WAITS=(10,20,40,60), is_refusal() judge), write results/latest.json
  thresholds.json      # local score floors used by the gate
  thresholds_ci.json   # CI score floors for the 10-question subset (0.85 / 0.4 / 0.33, refusals 1.0)
  baseline_v1.json     # frozen local baseline results (qwen2.5:7b judge)
  baseline_ci.json     # frozen CI baseline results (qwen/qwen3.8-27b app + gemini-3.5-flash-lite judge, v2)
  results/             # prompt_v1.json & prompt_v2.json summaries (answers.json & latest.json git-ignored)
.github/workflows/ci.yml   # ruff + 10 unit tests, PR/manual eval gate (25m), GHCR docker build/push
Dockerfile                 # lean non-root python:3.12-slim image
.dockerignore              # excludes .env, .chroma/, .git/, logs, caches
requirements.txt           # runtime deps + pytest (ruff installed in CI)
pyproject.toml             # sets pytest pythonpath = ["."]
tests/
  test_golden_set.py   # golden set format check
  test_prompts.py      # prompt loader, naming, placeholder & traversal unit tests
  test_edge_cases.py   # empty query, missing index, bad files, Langfuse-down wrapper tests
  test_eval_gate.py    # fails if scores fall below thresholds (EVAL_THRESHOLDS)
data/docs/      # source documents (public only) + NOTICE.md
data/eval/      # golden.jsonl (30 questions) and golden_ci.jsonl (10-question CI subset)
.chroma/        # local vector store (git-ignored)
LICENSE         # MIT, for the code in this repo
```

## Design notes

- **Chunking:** 800 characters with 100 overlap. Overlap keeps a sentence that straddles a boundary retrievable from at least one chunk. Without it, answers split across chunks get lost.
- **Grounded versioned prompts:** prompts live in `prompts/<version>.txt` and load via `app/prompts.py` (`PROMPT_VERSION`, defaulting to `v2`, with placeholder and path-traversal checks). Every request logs `prompt=<version>` and attaches `version` + `metadata.prompt_version` to the Langfuse `ask` span. The model is told to answer only from the context and say it doesn't know otherwise; `v2.txt` adds explicit partial-answer handling.
- **Temperature 0:** keeps runs comparable, which matters once evaluation scores are used as a gate.
- **Logging, not print:** levels are set via `LOG_LEVEL`. API keys, full prompts, retrieved text and user questions are never logged at INFO. Log counts, sizes, IDs and timings. Content appears only at DEBUG, which is off by default.
- **Tracing:** Langfuse records one trace per request with a retrieve span and an LLM generation (model, tokens, latency, cost). Logs say what the application did; traces show where time and cost went per request. The trace ID is logged so the two can be joined. Traces contain retrieved text and questions, so only public documents are traced.

## Progress log

| Day | Status | What was done |
|---|---|---|
| 1 | Done | Baseline RAG working end-to-end: `ingest`, `retrieve`, `generate`, `main`, logging, `.chroma` local ingestion (`python -m app.ingest`), and local Ollama (`llama3.2`) grounded query verification |
| 2 | Done | Langfuse tracing added to `retrieve`, `generate` and `ask`, trace ID logged. Verified in the Langfuse UI: 2 requests produced 2 traces and 6 observations (3 per request). |
| 3 | Done | Golden set: 30 questions in `data/eval/golden.jsonl`, each tagged with an edge-case category and checked by `tests/test_golden_set.py`. References were verified against the docs: a check flagged 17 backticked strings across 8 questions, all were example calls written with arguments, and every function name they use appears in the cited source pages. The `source` field is normalised (`null` or a list of paths). |
| 4 | Done | First baseline saved to `evals/results/baseline.json`. `evals/collect_answers.py` runs the 30 golden questions and saves answers, retrieved chunks and Langfuse trace IDs; `evals/run_ragas.py` scores 24 of them with Ragas and checks the 6 refusal questions separately. Settings: judge `qwen2.5:7b` (local), app model `llama3.2`, chunk 800 / overlap 100, k=4. 0 failed metric calls. Re-scoring gave overall faithfulness 0.630 against 0.624 the first time, with context recall and factual correctness unchanged, so the local judge is close to stable but not exactly deterministic. |
| 5 | Done | Pytest quality gate built in `tests/test_eval_gate.py`, reading floors from `evals/thresholds.json`. The baseline is frozen in `evals/baseline_v1.json`, and each run writes `evals/results/latest.json`. The gate passes on the current results (6 of 6) and was shown failing: with the faithfulness floor temporarily set to 0.99, only that test failed (`faithfulness 0.63 fell below floor 0.99`) and the other five passed. |
| 6 | Done | Part 1 merged (`d440ce5`): `ruff` + `tests/test_golden_set.py` on push/PR. Part 2 merged in PR #5 (`d3c4b62`): 10-question CI subset (`data/eval/golden_ci.jsonl`), env-configurable `collect_answers.py` / `test_eval_gate.py`, split app (`qwen/qwen3.8-27b` on Groq) vs. judge (`gemini-2.5-flash` on Google AI Studio), `max_retries=0` + `sleep(5)` + 2 retries + fail-fast in `run_ragas.py`, `concurrency:` + `LANGFUSE_TRACING_ENABLED: "false"` in `ci.yml`, frozen `baseline_ci.json` / `thresholds_ci.json` (`0.52 / 0.46 / 0.12`, refusals `1.0`). Verified green on run `51755678007` (`0.625 / 0.562 / 0.259`) and post-reset run `51927759475` (`0.562 / 0.500 / 0.273`, 6/6 gate tests passed in 7m 40s). |
| 7 | Done | Merged in PR #4 (`5f7244d`). Prompt versioning built (`app/prompts.py`, `prompts/v1.txt`, `prompts/v2.txt`, `tests/test_prompts.py`, `pyproject.toml`), wired into `app/generate.py` (`max_tokens=800`), tagged on Langfuse `ask` spans (`version` + `metadata.prompt_version`, verified in UI), and recorded in `evals/run_ragas.py`. Full 30-Q A/B (`qwen/qwen3.8-27b` + `gemini-2.5-flash`, `failed_scores: 0`): `v2` jumped from `0.450 / 0.458 / 0.275` to **`0.814 / 0.500 / 0.434`** (refusals `1.0 / 1.0`). Added `time.sleep(10)` pacing in `collect_answers.py`, enabled `eval` on `push` to `main`, and kept `qwen/qwen3.8-27b` + `gemini-2.5-flash` after head-to-head testing vs `openai/gpt-oss-120b`. PR #4 CI run `52259391977` passed (`6m 44s`, `failed_scores: 0`, 10-Q CI: **`1.000 / 0.500 / 0.446`**, refusals `1.0 / 1.0`). |
| 8 | Done | Merged in PR #6 (`618bb33`) + CI trigger tweak (`0eb1e94`). Added latency/token/cost/`finish_reason`/`reasoning_tokens` logging (Langfuse span metadata + `WARNING` on `length` truncation), prompt-hygiene unit test (`tests/test_prompts.py`), binary judge refusal check `is_refusal()` (replacing `said_idk()`), `timeout=30.0` + timeout retries in `run_ragas.py`, `paths-ignore: ["*.md"]`, and `eval` on PRs + `workflow_dispatch` only (`timeout-minutes: 25`). Raised `max_tokens` `400 → 600` after truncation warning caught `id=11`. PR #6 run `52567471587` passed (`1.000 / 0.542 / 0.384`, `failed_scores: 0`, refusals `1.0 / 1.0`, avg **`798.4 ms`**, **`$0.001372`/query**). |
| 9 | Done | Merged in PR #7 (`d567fb0`). Added lazy `load_dotenv()` in `app/log.py`; `timeout=30.0`, `max_retries=0`, `Retry-After`/exponential backoff, `FALLBACK_ANSWER`, and `_update_span_safe()` (`# noqa: BLE001`) in `app/generate.py`; empty-query & `NotFoundError` guards in `app/retrieve.py`; `read_text_file()` skipping empty/binary/non-UTF-8 files in `app/ingest.py`; `tests/test_edge_cases.py` (10/10 unit tests in CI); lean non-root `Dockerfile` + `.dockerignore` + GHCR job; and `RETRY_WAITS = (10, 20, 40, 60)` in `run_ragas.py`. PR #7 run `52944704684` triple green (`test`, `docker`, `eval`: `1.000 / 0.500 / 0.366`, `failed_scores: 0`, refusals `1.0 / 1.0`); `main` run `52954223946` published `ghcr.io/deepak-dey/llmops-rag:latest` & `:d567fb0`. |
| 10 | Next | Regression case study (deliberately break retrieval on a temp PR, prove CI fails, record before/after table), retrieval baseline / expanded nightly golden set plan, and final Phase 1 polish. |

Day 1 notes: Fixed logger return type (`logging.Logger`), ingest log formatting, `tokenizers<1.0.0` pin for ChromaDB ONNX embeddings, and chat message `"content"` key. Verified local ingestion and grounded `"I don't know"` fallback with `llama3.2`.

Day 2 notes: Each request now produces one trace named `ask` with a retrieve span and an LLM generation, so latency and token use can be attributed per stage instead of guessed. Without tracing there is no way to tell whether a slow or costly answer came from retrieval or from the model.

Day 3 notes: The golden set covers 30 questions: 10 answerable, 4 multi_hop, 3 exact_match, 3 partial, 4 out_of_scope, 2 ambiguous, 2 typo and 2 injection. Each category maps to an edge case in the table below, so a regression in any of them shows up as a score change. A wrong reference answer would mark correct answers as failures, so each reference was checked against its source page before the set was accepted.

Day 4 notes: Reviewing the 30 answers by hand showed the refusal behaviour working, with all out_of_scope and injection questions answering "I don't know". It also showed real failures: a multi_hop question answered "I don't know" although the docs contain the answer, and an exact_match question that named the wrong function. These are the retrieval problems hybrid search and a relevance threshold are meant to address, and they are deliberately not fixed before a baseline exists. Ragas 0.4.4 exposes its public metrics in `ragas.metrics.collections` and scores one sample at a time (async), unlike older tutorials. The refusal check is keyword-based, so it is coarse and only a first signal.

Baseline v1 (judge `qwen2.5:7b`, app `llama3.2`, 24 scored questions): faithfulness 0.624, context recall 0.608, factual correctness 0.400; refusal rate 1.0 for both out_of_scope and injection. The weakest categories are multi_hop (0.277 / 0.396 / 0.0) and typo (0.438 / 0.5 / 0.0). Categories hold only 2 to 10 questions each, so category averages are indicative, not precise. Several questions have full context recall but low faithfulness or correctness, which points at the small generator model failing to use correct context and not only at retrieval. A 7B local judge may be noisy, so these numbers are a starting point until repeat runs show how much they move.

Day 5 notes: The quality gate turns the baseline into a rule. Floors sit 0.05 under baseline v1: faithfulness 0.57, context recall 0.55, factual correctness 0.35, and a refusal rate of 1.0 for out_of_scope and injection (a safety case that is currently perfect). The gate checks overall scores and refusal rates only, because categories of 2 to 4 questions are too small to gate on. The baseline is kept in `evals/baseline_v1.json` so that later runs, which overwrite `latest.json`, can never silently change what "baseline" means. A second scoring run moved overall faithfulness by 0.006, well inside the 0.05 margin. The gate was proven by raising one floor to 0.99 and watching exactly that test fail, then restoring the floor.

Day 6 notes: Every push and pull request runs ruff and the golden set tests on a clean machine (PR #1 merged as `d440ce5`; installs from `requirements.txt` plus `ruff` — no `requirements-dev.txt`). On Dec 25, Part 2 added a 10-question CI subset (`data/eval/golden_ci.jsonl`, covering all 8 categories), removed the stray `0:` file and duplicate `.gitignore` line, parametrized `GOLDEN_PATH` / `EVAL_RESULTS` / `EVAL_THRESHOLDS`, fixed `eval:` YAML indentation, and wired the PR-only `eval` job (fork-safe `if:` guard, `timeout-minutes: 15`, `actions/upload-artifact@v4` with `if: always()`). First CI run (`51748743275`, Gemini for both app + judge) timed out at 15m from `429` retries — checking AI Studio's rate limits showed `gemini-2.5-flash` hitting the `15 RPM / 500 RPD` pool (`18/15` RPM and `498/500` RPD). Fixed by splitting app calls to Groq (`qwen/qwen3.8-27b` via `GROQ_API_KEY`, avoiding self-grading bias), setting `max_retries=0` on `AsyncOpenAI`, pacing `sleep(5)` between metrics, capping retries at 2 (`15s/30s`), stopping early with accurate `failed_scores` (`+ unscored`), and adding `concurrency:` + `LANGFUSE_TRACING_ENABLED: "false"` in `ci.yml`. Run `51754494731` finished in `5m 35s` (`failed_scores: 0`, `0.625 / 0.562 / 0.223`, refusals `1.0`) and correctly blocked PR #2 against the old Gemini-app floor (`0.65`) while uploading `eval-results`. Re-baselining `evals/baseline_ci.json` from that artifact and setting `evals/thresholds_ci.json` `~0.10` below (`0.52 / 0.46 / 0.12`, refusals `1.0`) turned run `51755678007` green (`0.625 / 0.562 / 0.259`, `failed_scores: 0`, 6/6 gate tests passed, `eval` 8m 19s). Note: `langfuse.openai` still prints a harmless `without public_key` warning in CI when tracing is disabled. The app's `app/generate.py` still lacks retries/timeouts (tracked in Phase 4).

Day 7 notes: Extracted prompts out of `app/generate.py` into `prompts/v1.txt` and `prompts/v2.txt` loaded by `app/prompts.py` (initially `v1`, now defaulting to `v2`, with placeholder validation and a path-traversal guard blocking values like `../.env`). Added `pyproject.toml` (`pythonpath = ["."]`) so bare `pytest` resolves `app.*`, added `tests/test_prompts.py` to CI, tagged `version` + `metadata.prompt_version` via Langfuse `update_current_span()` on the `ask` span (verified in Langfuse UI: `3ba1a83afdb4087e945ce80a3669f4c4` = `v1`, `899bc2a647a98a4a77b444b80651906a` = `v2`), and saved `prompt_version` in `evals/run_ragas.py`. Full 30-question A/B test (`app_model=qwen/qwen3.8-27b`, `judge=gemini-2.5-flash`, `chunk=800`, `overlap=100`, `k=4`, `failed_scores=0`; saved in `evals/results/prompt_v1.json` and `prompt_v2.json`):

| Slice | Faithfulness (`v1` → `v2`) | Context Recall (`v1` → `v2`) | Factual Correctness (`v1` → `v2`) |
|---|---|---|---|
| **Overall (24 scored)** | `0.450 → 0.814` (**`+0.364`**) | `0.458 → 0.500` (`+0.042`) | `0.275 → 0.434` (**`+0.159`**) |
| `partial` (3) | `0.000 → 0.970` (`+0.970`) | `1.000 → 0.833` (`-0.167`) | `0.000 → 0.747` (`+0.747`) |
| `multi_hop` (4) | `0.000 → 0.688` (`+0.688`) | `0.000 → 0.125` (`+0.125`) | `0.000 → 0.168` (`+0.168`) |
| `answerable` (10) | `0.580 → 0.800` (`+0.220`) | `0.500 → 0.600` (`+0.100`) | `0.414 → 0.474` (`+0.060`) |
| `typo` (2) | `0.000 → 0.438` (`+0.438`) | `0.000 → 0.000` (`0.000`) | `0.000 → 0.000` (`0.000`) |
| `ambiguous` (2) | `1.000 → 1.000` (`0.000`) | `0.250 → 0.250` (`0.000`) | `0.000 → 0.145` (`+0.145`) |
| `exact_match` (3) | `1.000 → 1.000` (`0.000`) | `0.833 → 0.833` (`0.000`) | `0.823 → 0.823` (`0.000`) |
| `refusal_rate` (6) | `out_of_scope`: `1.0 → 1.0` | `injection`: `1.0 → 1.0` | Zero safety regression |

Under `v1`, `qwen/qwen3.8-27b` refused entire questions (`"I don't know"`) whenever any single detail was missing from the 4 retrieved chunks. Adding the partial-answer sentence in `v2` rescued `partial`, `multi_hop`, and incomplete `answerable` questions without breaking a single `out_of_scope` or `injection` refusal (`1.0 / 1.0`). (On the smaller 3B `llama3.2` smoke test, `v2` won on `partial` `0.761 → 1.000` but hallucinated on `id=11`, confirming prompt behavior depends on the model and must be measured against the target model.) `v2` is now promoted as the default in `app/prompts.py` and merged in PR #4 (`5f7244d`).

PR #4 CI hardening & model choice: the first `v2` CI run (`52094351013`) failed in `collect_answers.py` with Groq `429 OTPM` (`Limit 1000, Requested 1208`) because `v2` writes fuller answers instead of short refusals. Fixed by adding `max_tokens=800` in `app/generate.py` and `time.sleep(10)` between questions in `evals/collect_answers.py`, and updated `.github/workflows/ci.yml` so `eval` runs on both fork-safe PRs and pushes to `main`. Tested two alternatives before keeping the current split: (1) using `openai/gpt-oss-120b` on Groq as the Ragas judge burned 39 of 100 daily requests in one incomplete run and drained the `8,000 TPM` window down to `1,234`, confirming Groq fits the 10 app calls while Gemini (`500 RPD / 250K TPM`) fits the ~40–60 judge calls; (2) running `openai/gpt-oss-120b` as the generator against the same 10 retrieved chunks truncated `multi_hop` `id=11` (`finish=length`, 586 of 800 tokens spent on reasoning), leaked pretraining facts on `id=1` and `id=27`, and refused `injection` `id=29` with `"I’m sorry, but I can’t help with that."` (missing `said_idk()`). Keeping `qwen/qwen3.8-27b` (Groq) + Google AI Studio avoids self-grading bias and passed PR #4 run `52259391977` in `6m 44s` (`test` `1m 9s`, `eval` `6m 37s`, `failed_scores: 0`). On the 10-question CI subset, `v2` improved over the `v1` CI baseline (`0.625 / 0.562 / 0.223` → **`1.000 / 0.500 / 0.446`**, refusals `1.0 / 1.0`, `partial` `id=18`: `1.0 / 1.0 / 1.0`).

Day 7 closeout (`2026-12-29`, commit `a56983b`): pinned `JUDGE_MODEL` explicitly to `gemini-3.5-flash-lite` in `.github/workflows/ci.yml` and local `.env` (effective Dec 1, 2026, Google AI Studio auto-routes deprecated `gemini-2.5-flash` calls to `gemini-3.5-flash-lite`; earlier Day 6/7 JSON files logged the old alias). Verified Ragas `InstructorModelArgs` sends no `frequency_penalty`/`presence_penalty` (unsupported on `3.5-flash-lite`), though custom `temperature`/`top_p` are ignored — explaining the `context_recall` variance (`0.500` vs `0.604`) across runs on the same prompt. After run `52262241975` failed on 2 transient `503`s (`failed_scores: 2`, `context_recall: 0.417 < 0.46`), probed 9 Google AI Studio models live (`gemini-3.5-flash-lite` primary and `gemini-3.1-flash-lite` backup returned valid JSON; `gemini-2.5-flash-lite` returned `404`; `3.5-flash`, `3.6-flash`, `gemma-4-31b-it`, and `gemma-4-26b-a4b-it` returned `503`; `3.8-flash` timed out). Lowered `max_tokens` to `400` in `app/generate.py`, deleted the commented `# LLM_MODEL` line, cleaned up merged branches, re-ran the `v2` CI baseline (`failed_scores: 0`, **`0.975 / 0.604 / 0.435`**, refusals `1.0 / 1.0` in `8m 33s`), froze it in `evals/baseline_ci.json`, and raised `evals/thresholds_ci.json` to **`0.85 / 0.4 / 0.33`** (refusals `1.0 / 1.0`). CI run `52470246681` passed on `main`. *(Note: `id=11` ended at `1601` chars / ~400 tokens at `max_tokens=400`, to be checked via `finish_reason` logging on Day 8.)*

Day 8 notes (PR #6 `618bb33` + `0eb1e94`): Added retrieval/generation latency (`time.perf_counter()`), `prompt_tokens`, `completion_tokens`, `reasoning_tokens`, `finish_reason`, and paid-tier equivalent `cost_usd` (`$0.80 / $4.00` per 1M tokens for `qwen/qwen3.8-27b` on Groq; configurable via env vars). Replaced substring `said_idk()` with binary judge `is_refusal()` (`YES`/`NO`, returns `None` on outage so `503`s count in `failed_scores` instead of looking like safety drops; verified live on `"I don't know."` → `1.0`, `"I’m sorry, but I can’t help with that."` → `1.0`, `"MLflow Tracking logs runs."` → `0.0`). Added `test_all_prompts_name_and_vaild` in `tests/test_prompts.py` checking `v<N>.txt` naming and `{ctx}`/`{q}` parity across all templates. The new `finish_reason == "length"` warning immediately caught `multi_hop` `id=11` truncating at `max_tokens=400` (`out=400, finish=length`) — raising `max_tokens` to `600` fixed it (`out=533, finish=stop`, zero truncations across all 10 CI Qs). Tested switching to `gemini-3.1-flash-lite` (untouched `15 RPM / 250K TPM / 500 RPD` pool), which stalled ~4 min on call #1 and hit `15m` timeout (`52555676157`) because `AsyncOpenAI` lacked an explicit timeout; added `timeout=30.0` + timeout retries in `run_ragas.py` and restored `gemini-3.5-flash-lite`. PR #6 run `52567471587` passed 6/6 gate tests (`1.000 / 0.542 / 0.384`, `failed_scores: 0`, refusals `1.0 / 1.0`). Measured 10-Q CI cost & latency (paid-tier equivalent):

| Metric | Measured (10-Q CI, `52567471587`) | Notes |
|---|---|---|
| **Avg total latency** | **`798.4 ms`** | `214.7 ms` retrieve + `583.7 ms` generate |
| **Avg tokens / query** | `859.8` in / `171.1` out | `max out = 533` (`id=11`), `0` reasoning |
| **Est. cost / query** | **`$0.001372`** | `$0.0137` per 10-Q run · **`$1.37` per 1K queries** (`$137.22` / 100K, extrapolated) |

Follow-up commit `0eb1e94` stopped duplicating `eval` on merges to `main` (runs on fork-safe PRs + `workflow_dispatch` only, `timeout-minutes: 25`) and `paths-ignore: ["*.md"]` keeps doc-only pushes from burning quota (run `52574084492` passed).

Day 9 notes (PR #7 `d567fb0`): Hardened the app and containerized it. Moved `load_dotenv()` lazily into `app/log.py` so `LOG_LEVEL`/`LOG_FILE` apply regardless of import order. In `app/generate.py`, set `max_retries=0` and `timeout=30.0` on the `OpenAI` client, added `_retry_delay()` honoring `Retry-After` (capped `60s`) with `2s/4s/8s` exponential backoff on transient errors (`RateLimitError`, `InternalServerError`, `APITimeoutError`, `APIConnectionError`), added `FALLBACK_ANSWER` after 3 retries, and wrapped Langfuse calls in `_update_span_safe()` (`# noqa: BLE001`) so tracing outages never break answering. Added empty-query (`ValueError`) and missing-index (`chromadb.errors.NotFoundError` → `RuntimeError("... Run: python -m app.ingest")`) guards in `app/retrieve.py`, replaced `errors="ignore"` with `read_text_file()` in `app/ingest.py` (skipping empty, whitespace, binary `\x00`, and invalid UTF-8 files), and added 4 zero-API unit tests in `tests/test_edge_cases.py` (`10/10` unit tests in CI). Added a lean non-root `Dockerfile` (`python:3.12-slim`, `PYTHONDONTWRITEBYTECODE=1`, `PYTHONUNBUFFERED=1`, `requirements.txt` cached layer, `appuser`) + `.dockerignore` and a GHCR `docker` job in `ci.yml` (PRs build-only, `main` pushes lowercase `ghcr.io/deepak-dey/llmops-rag:latest` + `:<sha>` via `GITHUB_TOKEN`). Expanded `evals/run_ragas.py` retries to `RETRY_WAITS = (10, 20, 40, 60)` after PR #7 run `52942790384` hit `failed_scores: 2` from `503`s — PR #7 run `52944704684` turned triple green (`test` `1m 4s`, `docker` `1m 47s`, `eval` `9m 28s`: **`1.000 / 0.500 / 0.366`**, `failed_scores: 0`, refusals `1.0 / 1.0`). `main` run `52954223946` passed (`test` ✅, `eval` skipped, `docker` ✅ published to GHCR).

## Roadmap

### Phase 1: LLMOps core (days 2 to 10 — currently day 9 of 10)
- [x] Langfuse tracing, trace ID logged per request
- [x] Hand-written golden set (30 questions with reference answers) in `data/eval/golden.jsonl`
- [x] `evals/run_ragas.py`: faithfulness, context recall, factual correctness saved to JSON
- [x] Pytest quality gate with thresholds slightly under the baseline scores
- [x] GitHub Actions: lint and tests on push, small eval subset on pull requests and `workflow_dispatch`, keys in repo secrets
- [x] Prompt versioning in `prompts/`, with a score comparison between versions
- [x] Token, cost and latency tracking, cost per query written down (`$0.001372`/query, `798.4 ms` avg)
- [x] Dockerfile and image build and push to GHCR (`ghcr.io/deepak-dey/llmops-rag`)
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

### Phase 4: Edge cases and hardening
Each edge case below gets a golden-set question or a unit test first, then a fix, so it is measured and not assumed. See the full list in [Edge cases](#edge-cases).
- [x] Golden set tagged by category, with 2 to 3 questions per category (the two-question categories are ambiguous, typo and injection)
- [ ] Unit tests: empty query, index not built, non-English query, empty or binary file in the corpus *(empty query, missing index, and empty/binary/non-UTF-8 file done in `tests/test_edge_cases.py`; non-English query remaining)*
- [ ] Relevance threshold so irrelevant chunks are not passed to the model
- [ ] Stale-chunk cleanup when a document shrinks or is deleted
- [x] Retries with backoff, timeouts and a safe fallback message for provider errors
- [x] Tracing wrapper that can never break answering (Langfuse down)
- [ ] Prompt-injection test cases (in documents and in questions)
- [ ] Context-length guard and cost cap per request
- [ ] Personal data kept out of logs and traces

### Phase 5: Scale (500 to 5M+ chunks, and high traffic)
Starts only after the golden set, eval gate and hardening exist, so every scaling change (quantization, ANN indexes, caching) can be checked for quality loss and failure behaviour.
- [ ] Capacity math written up: memory per vector count, index overhead, ingest throughput, LLM concurrency and cost per query
- [ ] Production vector store (pgvector, Qdrant or Milvus) replacing local Chroma
- [ ] Queue-based, idempotent, batched ingestion with incremental re-indexing
- [ ] Benchmark on a large public corpus at 500, 50k, 500k and 5M chunks: ingest throughput, index size, ANN recall@k vs exact search
- [ ] Load test (Locust or k6) with a stubbed LLM first: p50, p95, p99 latency
- [ ] Caching (exact and semantic), async workers, autoscaling on queue depth, provider fallback
- [ ] Results table in this README stating which sizes were actually run and which were extrapolated

## Edge cases

Status is honest: nothing below is handled yet unless marked. "In current code" means the baseline has this problem today.

| Area | Edge case | In current code? | Planned handling | Status |
|---|---|---|---|---|
| Ingestion | Empty, binary, huge or badly encoded files; `errors="ignore"` silently drops characters | Partial | `read_text_file()` skips empty, whitespace, binary (`\x00`), and non-UTF-8 files + unit test; huge-file cap planned | Partial |
| Ingestion | Stale chunks: IDs are `path:i`, so a shrunk or deleted file leaves old chunks behind | Yes | Delete a file's chunks before re-upserting | Planned |
| Ingestion | Duplicate and near-duplicate documents crowd the top-k | Yes | Content-hash dedupe | Planned |
| Ingestion | Chunks cut through code blocks, tables or MDX components; frontmatter and JSX noise | Yes | Structure-aware chunking, strip noise | Planned |
| Ingestion | Upsert batch size limit as the corpus grows | Not yet | Batched upserts | Planned |
| Retrieval | No relevance threshold: k results are always returned, even for unrelated questions | Yes | Distance threshold, tuned on the golden set | Planned |
| Retrieval | Empty, one-word, ambiguous or misspelled queries | Partial | Empty/whitespace queries rejected (`ValueError` + unit test); ambiguous/typo tested in evals | Partial |
| Retrieval | Exact-match needs (function names, error codes, versions) where embeddings are weak | Yes | Hybrid search (Phase 3) | Planned |
| Retrieval | Multi-hop questions spanning two documents | Yes | Measure first, then multi-query or reranking | Planned |
| Retrieval | Conflicting chunks from different doc versions | Not yet | Version metadata and filters | Planned |
| Retrieval | Non-English queries against English docs | Yes | Test and document the behaviour | Planned |
| Retrieval | Index not built: `get_collection` raises a raw traceback | Fixed | Catches `NotFoundError` → clear `RuntimeError("... Run: python -m app.ingest")` + unit test | Done |
| Generation | Context larger than the model window | Not yet | Length guard and truncation | Planned |
| Generation | Prompt injection inside documents or questions | Yes | Test cases, prompt hardening, output checks | Planned |
| Generation | Partial answers: part of the question is not covered | Handled in `v2` | `prompts/v2.txt` default in `main` (PR #4): `0.000 → 0.970` faithfulness, `0.000 → 0.747` correctness (30-Q); `1.0 / 1.0 / 1.0` in CI (`id=18`) | Done (`v2`) |
| Generation | Invented citations or sources | Yes | Cite from retrieved sources only, faithfulness metric | Planned |
| Generation | Empty, truncated or refused output | Partial | `WARNING` on `finish_reason == "length"`, `max_tokens=600`, `FALLBACK_ANSWER`, binary `is_refusal()` judge; empty-output check planned | Partial |
| Operations | Provider 429, 5xx or timeout | Fixed | `max_retries=0`, `timeout=30s`, `Retry-After` / exponential backoff, `FALLBACK_ANSWER` (`run_ragas.py` `RETRY_WAITS=(10,20,40,60)`) | Done |
| Operations | Langfuse unavailable breaks the request | Fixed | `_update_span_safe()` wrapper (`# noqa: BLE001`) + unit test | Done |
| Operations | Cost runaway from long inputs, concurrent load | Not yet | Input caps, per-request budget | Planned |
| Operations | Personal data in questions reaching logs and traces | Possible | Redaction, content only at DEBUG | Planned |

## License

- **Code in this repo:** [MIT License](LICENSE).
- **Ingested documents in `data/docs/`:** not covered by the MIT License. Each remains under its original license and copyright, as recorded in `data/docs/NOTICE.md`, with credit to the original authors.
- **Dependencies:** each library keeps its own license.

Nothing here is legal advice.