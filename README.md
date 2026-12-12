# Daily Brew

Daily Brew is a **Python 3.13, FastAPI, React, TypeScript and Vite** take-home project. Part B is Brew Buddy, a coffee support chatbot with retrieval, answer verification and safe abstention. Part C is a staff dashboard for order lookup, ticket review, flags and unsent reply drafts. SQLite stores support records. Redis shares sessions and quotas in production.

[Reviewer walkthrough](docs/demo-walkthrough.md) · [Assignment checklist](docs/assignment-requirements-checklist.md) · [Final release assessment](docs/final-release-assessment.md) · [Prompt 16 intelligent chatbot](docs/prompt16-intelligent-chatbot.md) · [Docker setup](docs/production-deployment.md) · [Backup and recovery](docs/database-backup-recovery.md)

![Daily Brew storefront served by the verified local container](docs/screenshots/storefront.jpg)

```mermaid
flowchart LR
  Browser["Storefront and staff UI"] --> API["FastAPI and browser security"]
  API --> RAG["Brew Buddy retrieval and verification"]
  RAG --> KB["Coffee knowledge base"]
  RAG --> Groq["Groq provider"]
  API --> Support["Internal support"]
  Support --> SQLite["SQLite WAL"]
  API --> Redis["Redis sessions and quotas"]
```

The original 15-question live baseline passed **9/15**. A later grounded run passed **15/15** core questions and **24/25** with the holdout included, with a **$0.00282990** uncached list-price estimate for that 25-question run. Coverage and latency are documented alongside each benchmark. The separate 100,000-order search benchmark reports P95s by key type below. [Baseline](docs/baseline-evaluation.md) · [Grounded comparison](docs/prompt9-serving-completeness.md)

## Customer site and staff desk

Run the Python setup below, then run `npm ci` in `frontend/` with Node 24. Set `DAILY_BREW_WEB_ORIGIN=http://127.0.0.1:5173` in the root `.env`, start Uvicorn on loopback port 8000 from the root, and run `npm run dev` from `frontend/`. Open [Daily Brew](http://127.0.0.1:5173/) or the [staff desk](http://127.0.0.1:5173/staff). The Vite proxy forwards browser API and readiness requests.

Brew Buddy requires the existing Groq configuration. Staff sign-in exchanges the existing `SUPPORT_STAFF_API_KEY` for an eight-hour HttpOnly session cookie. Set this key in the backend environment and import the support CSVs using the instructions in [Part C](docs/part-c-order-tracking.md). Drafts are persisted in SQLite and displayed as unsent.

For built local preview run `npm run build` in `frontend/` before starting FastAPI, and use `http://127.0.0.1:8000` as the configured web origin. Leave the origin empty to disable browser API access. Local development can use in-memory sessions and quotas. Production requires the shared Redis configuration and an exact HTTPS origin.

Frontend checks from `frontend/` are `npm run test`, `npm run lint`, `npm run format`, and `npm run build`. Install Chromium with `npx playwright install chromium` and run `npm run test:e2e` for the mock-backed browser suite. Backend checks use `python -m pytest -W error`, `ruff check .` and `ruff format --check .`. Set `DAILY_BREW_TEST_REDIS_URL` to an isolated Redis instance to include the multi-client integration test.

## Run locally on Windows

Use Python 3.13 and PowerShell from the repository root. With uv on PATH, use `uv` wherever the commands below use `.\.tools\Scripts\uv`. To bootstrap uv using the installed Python and pip:

```powershell
python -m venv .tools
.\.tools\Scripts\python -m pip install uv==0.13.14
.\.tools\Scripts\uv sync --locked --python 3.13 --no-python-downloads
.\.venv\Scripts\python -m uvicorn daily_brew.api.main:app --app-dir src --host 127.0.0.1
```

Visit [the health endpoint](http://127.0.0.1:8000/health) for `{"status":"ok"}` and [the readiness endpoint](http://127.0.0.1:8000/ready) for chatbot readiness (`200` when configured, `503` when `LLM_API_KEY` or KB files are unavailable). The [interactive API docs](http://127.0.0.1:8000/docs) describe `/health`, `/ready`, and `POST /api/v1/chat`. Stop the server with Ctrl+C.

Configuration is optional for `/health`. To customize logging, copy `.env.example` to `.env` and set `DAILY_BREW_LOG_LEVEL` (DEBUG, INFO, WARNING, ERROR, CRITICAL). For `POST /api/v1/chat`, configure `LLM_API_KEY`; optionally set `DAILY_BREW_API_KEY` (required via `X-API-Key` or `Authorization: Bearer` when set; unconfigured deployments block non-loopback callers with `403`) and `DAILY_BREW_RATE_LIMIT_PER_MINUTE` (default `30`). For Part C `/api/v1/internal/*` endpoints, set `SUPPORT_STAFF_API_KEY` (sent via `X-Support-API-Key`; endpoints fail closed with `503` when unset). Application lifecycle events and operational metadata use JSON logs without logging secrets, phone numbers, or message bodies. Uvicorn manages its own server and access logs.

## Verify a checkout

Run the following from the repository root after syncing the locked environment.

```powershell
.\.venv\Scripts\python -m pytest -W error
.\.venv\Scripts\ruff check .
.\.venv\Scripts\ruff format --check .
git diff --check
```

See the [architecture](docs/architecture.md), [research and trade-offs](docs/RESEARCH_LOG.md), [Part C engineering report](docs/part-c-order-tracking.md), and [contributor instructions](AGENTS.md).

## Internal order tracking and ticket tools (Part C)

All generated data beyond the 4 sample orders (`DB10231`–`DB10234`) and 2 sample tickets (`T501`–`T502`) is **synthetic** (`seed=20261212`); never place real customer records in Git. The local SQLite database (`data/support.sqlite3`) stays Git-ignored while CSV source fixtures live under `data/`.

```powershell
$env:PYTHONPATH = "src"
# 1. Initialize SQLite WAL schema and import the committed synthetic CSVs
.\.venv\Scripts\python -m daily_brew.support.import_data

# 2. Run the internal support CLI (or omit subcommand for interactive menu)
.\.venv\Scripts\python -m daily_brew.support.cli search --query 9876500011
.\.venv\Scripts\python -m daily_brew.support.cli tickets --limit 10
.\.venv\Scripts\python -m daily_brew.support.cli draft --ticket-id T501 --text "Checked your packed order."
.\.venv\Scripts\python -m daily_brew.support.cli flags --as-of 2026-12-12T00:00:00Z
```

Start FastAPI and query protected internal routes with `SUPPORT_STAFF_API_KEY` set:

```powershell
$env:SUPPORT_STAFF_API_KEY = "replace-with-staff-secret"
.\.venv\Scripts\python -m uvicorn daily_brew.api.main:app --app-dir src --host 127.0.0.1
```

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/v1/internal/orders/search `
  -H "Content-Type: application/json" -H "X-Support-API-Key: replace-with-staff-secret" `
  -d '{"query":"DB10231","limit":20,"offset":0}'

curl.exe -H "X-Support-API-Key: replace-with-staff-secret" `
  "http://127.0.0.1:8000/api/v1/internal/tickets/open?limit=10"

curl.exe -H "X-Support-API-Key: replace-with-staff-secret" `
  "http://127.0.0.1:8000/api/v1/internal/flags?as_of=2026-12-12T00:00:00Z"

curl.exe -X PUT http://127.0.0.1:8000/api/v1/internal/tickets/T501/draft `
  -H "Content-Type: application/json" -H "X-Support-API-Key: replace-with-staff-secret" `
  -d '{"draft_text":"Saved for review; not sent."}'
```

**100,000-order SQLite benchmark**: Running `scripts/benchmark_sqlite_100k.py` (`N=200` per lookup type, `24.97 MB` temporary WAL DB, `3,743.01 ms` build+index+`ANALYZE`) measured `0.1358 ms` mean (`0.0397 ms` median, `0.3106 ms` P95) for newest-first customer order queries on a warm connection, and `5.8032 ms` / `5.5308 ms` / `11.1119 ms` mean (`8.1777 ms` / `6.7410 ms` / `23.4000 ms` P95) end-to-end across per-operation `SupportRepository.search_orders` calls (`phone` / `order_id` / `awb`). `EXPLAIN QUERY PLAN` confirms index lookups without table scans or temporary sort B-trees. SQLite remains suitable at 1 lakh orders for single-host support workloads; migrate to PostgreSQL when horizontal multi-instance hosting or high concurrent write throughput is needed.

## Ask Brew Buddy and evaluate answers

The [live baseline report](docs/baseline-evaluation.md) records the source revision, measurements and per-question grading. For a comparable run, verify the 16-entry KB and all 15 rubric cases, configure the local Groq key and execute the live evaluation command below once. The runner waits 10 seconds between live requests. Per-call latency excludes that delay; `wall_seconds` includes all 14 waits. A missing `cached_input_tokens` value represents unknown provider cache accounting.

Brew Buddy starts with deterministic intent routing (`daily_brew.chatbot.routing`) across 21 intents with conservative typo normalization (greetings, gratitude, goodbye, small talk, generic coffee clarification, product lists/comparisons, popularity honesty, interactive preference discovery, INR budget parsing in `daily_brew.chatbot.catalogue`, and stateless bounded preference/follow-up state in `daily_brew.chatbot.context`). Conversational turns, product lists/comparisons, popularity/preference guidance, generic clarifications, unpriced budget queries, and explicit out-of-KB queries complete with zero Groq calls while still passing deterministic policy verification; domain questions run the hybrid sparse RAG pipeline (`daily_brew.chatbot.retrieval`) over 19 parent-validated chunks from [the knowledge base](kb/entries.json) and [retrieval metadata](kb/retrieval_metadata.json), followed by post-generation answer verification (`daily_brew.chatbot.verification`) and narrow deterministic serving repair (`daily_brew.chatbot.response_repair`). By default (`--verification deterministic`), replies are checked against evidence contracts with zero fabricated prices or products; `--verification llm` adds an experimental strict JSON Schema verifier. See [Prompt 16 intelligent chatbot](docs/prompt16-intelligent-chatbot.md) and [Prompt 17 conversational intelligence](docs/prompt17-conversational-intelligence.md). The public application has no live order lookup or handoff integration.

For live use, copy `.env.example` to `.env` if you do not already have one. Set `LLM_API_KEY` to your Groq key in the local file or process environment. Keep `LLM_PROVIDER=groq` and `LLM_MODEL=openai/gpt-oss-20b`. These settings are only needed for live chatbot commands.

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python -m daily_brew.chatbot --question "How should I store my beans?"
.\.venv\Scripts\python -m daily_brew.chatbot --evaluate --mock
.\.venv\Scripts\python -m daily_brew.chatbot --evaluate --output results/results_prompt4.json
.\.venv\Scripts\python -m daily_brew.chatbot --evaluate --dataset eval/questions_prompt5.txt --output results/results_prompt5.json
.\.venv\Scripts\python -m daily_brew.chatbot --evaluate --dataset eval/questions_prompt5.txt --output results/results_prompt6.json
.\.venv\Scripts\python -m daily_brew.chatbot --evaluate --dataset eval/questions_prompt5.txt --output results/results_prompt7.json
.\.venv\Scripts\python -m daily_brew.chatbot --evaluate --dataset eval/questions_prompt5.txt --output results/results_prompt8.json
.\.venv\Scripts\python -m daily_brew.chatbot --evaluate --dataset eval/questions_prompt5.txt --output results/results_prompt9.json
```

Each live evaluation sends the selected question file sequentially (`eval/questions.txt` by default, or a `.txt` path under `eval/` via `--dataset`). Use a separate JSON path under `results/` for each comparison. Omitting `--output` retains `results/results_baseline.json` for the default 15-question live run; custom `--dataset` live runs require `--output` and cannot overwrite frozen evidence (`results_baseline.json`, `results_prompt4.json`, or live `results_prompt5.json`/`results_prompt6.json`). Mock mode works offline and defaults to `results/results_mock.json`. Its fixed answers, null token counts and local timings are development fixtures. See [Prompt 4 comparison](docs/prompt4-evaluation.md), [Prompt 5 evaluation](docs/prompt5-evaluation.md), [Prompt 6 RAG evaluation](docs/prompt6-retrieval-evaluation.md), [Prompt 7 verification evaluation](docs/prompt7-answer-verification.md), [Prompt 8 FastAPI integration](docs/prompt8-fastapi-integration.md), and [Prompt 9 serving completeness](docs/prompt9-serving-completeness.md).

For a live run, review each successful answer against [the rubric](eval/expected.md) for required facts, unsupported claims, escalation and medical safety. Accept equivalent English or Hinglish wording. Report errors and the number of answers graded. `status=ok` means the request returned a complete answer. Token counts come from Groq; latency in milliseconds covers the provider call, including network time and response parsing. An unavailable counter is null. The CLI exits unsuccessfully if any request fails and preserves the per-question error codes. Keep benchmark inputs synthetic and outputs local.
