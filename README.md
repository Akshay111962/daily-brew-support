# Daily Brew

## Live Demo

**[Try Daily Brew on Render](https://daily-brew-fi8p.onrender.com)**

Hosted on **Render Free**.

### Deployment information

Render can spin down the free instance after inactivity. The first request
after inactivity can take about 50 seconds or longer. Daily Brew is an
academic demo with synthetic products, outlets, inventory and support records.
The free deployment uses ephemeral SQLite and nonpersistent Key Value, so
changes can be lost when the services restart. Use this deployment for evaluation.

[Render Free deployment runbook](docs/prompt20-render-free-deployment.md)
· [Brew Buddy live acceptance and Redis rehearsal](docs/prompt19-live-acceptance.md)

Daily Brew is a take-home project built with Python 3.13, FastAPI, React, TypeScript and Vite.

- **Part B · Brew Buddy** combines four query execution routes — deterministic social/navigation handlers (`DETERMINISTIC`), Direct LLM general knowledge (`DIRECT_LLM`), a synthetic demo business SQLite database (`daily_brew.business`, covering 5 products, 3 Ahmedabad/Gandhinagar outlets, inventory levels, and active/expired promotional offers via `DATABASE`), and hybrid sparse RAG + verification + deterministic response repair (`RAG`/`SAFE_HANDLER`) — backed by server-side Redis session memory (`daily_brew.chatbot.memory` with 30-minute idle + 24-hour absolute TTL) and SSE response streaming. It offers support when the available evidence cannot answer a business or policy question.
- **Part C · Staff desk** searches synthetic orders by phone, order ID or AWB, shows customer order history and open tickets, flags shipping delays and repeat contacts, and saves suggested replies as editable, unsent drafts.

[Five-minute demo script](docs/final-demo-script.md) · [Assignment checklist](docs/assignment-requirements-checklist.md) · [Prompt 16 intelligent chatbot](docs/prompt16-intelligent-chatbot.md) · [Prompt 17 conversational intelligence](docs/prompt17-conversational-intelligence.md) · [Prompt 18 hybrid AI & memory](docs/prompt18-hybrid-ai-memory.md) · [AI notes](AI_NOTES.md) · [AI session logs](ai-logs/README.md) · [Release assessment](docs/final-release-assessment.md)

![Daily Brew storefront served by the verified local container](docs/screenshots/storefront.jpg)

## Architecture

```mermaid
flowchart LR
  Browser["Storefront and staff desk"] --> API["FastAPI"]
  API --> RAG["Retrieval and answer verification"]
  RAG --> KB["Coffee knowledge base"]
  RAG --> Groq["Groq GPT-OSS 20B"]
  API --> Staff["Order and ticket services"]
  Staff --> SQLite["Indexed SQLite in WAL mode"]
  API --> Redis["Production sessions and quotas"]
```

[Architecture details](docs/architecture.md) · [Contributor instructions](AGENTS.md)

## Five-minute local quick start

With Git, Python 3.13, [uv](https://docs.astral.sh/uv/getting-started/installation/), and Node.js 24 already installed, these Windows PowerShell commands install the locked dependencies, load the synthetic dataset, and run the built site from FastAPI. The target is about five minutes on a typical connection. First-time tool or dependency downloads may take longer.

```powershell
git clone --branch prompt16-final-submission https://github.com/Akshay111962/daily-brew-support.git
cd daily-brew-support

if (-not (Test-Path .env)) { Copy-Item .env.example .env }
# Edit .env with the settings below before starting the server.
uv sync --locked --python 3.13 --no-python-downloads
$env:PYTHONPATH = "src"
.\.venv\Scripts\python -m daily_brew.support.import_data
.\.venv\Scripts\python scripts/seed_business_data.py

Push-Location frontend
npm ci
npm run build
Pop-Location

.\.venv\Scripts\python -m uvicorn daily_brew.api.main:app --app-dir src --host 127.0.0.1 --port 8016
```

| Local `.env` setting | Value or purpose |
| --- | --- |
| `DAILY_BREW_WEB_ORIGIN` | `http://127.0.0.1:8016` for the built site |
| `SUPPORT_STAFF_API_KEY` | Choose a private local credential for staff sign-in |
| `LLM_API_KEY` | Your Groq key, required for live chatbot replies |
| `LLM_PROVIDER` / `LLM_MODEL` | Keep the defaults `groq` / `openai/gpt-oss-20b` |

Open the [storefront](http://127.0.0.1:8016/) and try Brew Buddy (products, prices under ₹200, outlets, offers, general trivia, or brewing/storage). Open the [staff desk](http://127.0.0.1:8016/staff), sign in, and search for `DB10231`. The support fixture has 1,000 synthetic orders and 120 synthetic tickets, and `data/business.sqlite3` seeds 5 synthetic demo coffee SKUs, 3 fictional Ahmedabad/Gandhinagar outlets, and sample offers clearly marked as demo data. `.env` and SQLite databases are ignored by Git. [API docs](http://127.0.0.1:8016/docs) · [Health](http://127.0.0.1:8016/health) · [Readiness](http://127.0.0.1:8016/ready)

Choose **Staff sign-in** in the storefront navigation to open the protected staff desk. On mobile, open the navigation menu first.

For frontend development, set the origin to `http://127.0.0.1:5173` and run `npm run dev` from `frontend/` while FastAPI is listening on 8000. The Vite dev proxy forwards API requests. [Docker setup and runtime configuration](docs/production-deployment.md)

## Benchmarks

### Brew Buddy · Same 15 questions

Both live runs used Groq GPT-OSS 20B and the same 15 core questions. The optimized row uses only the 15 core records from Prompt 9. Token averages include the two optimized questions handled without a provider call as zero tokens. Average latency uses the recorded `latency_ms` per question. The baseline measures the provider call and parsing, while the optimized run includes local retrieval and verification. Both exclude benchmark pacing. A good answer passes the rubric.

| Run | Avg. input tokens | Avg. output tokens | Est. INR per 1,000 questions | Avg. latency | Good answers |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full-KB baseline | 1,028.60 | 146.67 | ₹21.10 | 561.09 ms | 9/15 |
| Optimized RAG + verification | 388.80 | 113.93 | ₹9.93 | 526.16 ms | 15/15 |

Estimate for 1,000 questions in INR = `((total input tokens × 0.17 + total output tokens × 0.36) ÷ 1,000,000) × (1,000 ÷ 15) × 92.7024`. This uses uncached Groq USD rates per million tokens and the FBIL reference rate of **₹92.7024 per USD on 11 December 2026**. Costs exclude tax and any cache discounts. The separate Prompt 9 holdout scored 9/10, for 24/25 across both sets. [Baseline](docs/baseline-evaluation.md) · [Optimized run](docs/prompt9-serving-completeness.md) · [Groq pricing](https://console.groq.com/docs/model/openai/gpt-oss-20b) · [RBI exchange rates](https://rbi.org.in/Home.aspx/Scripts/Scripts/scripts/Scripts/Scripts/images/Scripts/Scripts/FS_PaymentsData.aspx?fn=9)

### Order search · 100,000 orders

End-to-end P95 from 200 indexed searches per key was **8.18 ms** by phone, **6.74 ms** by order ID, and **23.40 ms** by AWB. The benchmark opens a fresh database connection per operation. [Queries, method and full results](docs/part-c-order-tracking.md#100000-order-sqlite-benchmark)

## Tests

From the repository root after syncing dependencies:

```powershell
.\.venv\Scripts\python -m pytest -W error
.\.venv\Scripts\ruff check .
.\.venv\Scripts\ruff format --check .
$env:PYTHONPATH = "src"
.\.venv\Scripts\python -m daily_brew.chatbot --evaluate --mock

cd frontend
npm run test
npm run lint
npm run format
npx playwright install chromium
npm run test:e2e
```

The mock evaluation runs without Groq. Point `DAILY_BREW_TEST_REDIS_URL` at an isolated Redis instance for the multi-client Python integration test. The browser suite uses API mocks by default. [Real HTTPS test setup](docs/prompt12-production-readiness.md#test-evidence)

## Security, limits and another week

Production mode requires an exact HTTPS origin and shared Redis. Staff sessions use secure HttpOnly cookies, with origin and CSRF checks on browser writes. The container runs as non-root and was rehearsed with a read-only root filesystem, authenticated Redis, and SQLite backup and restore. Production remains gated on container licensing, trusted provenance and Scout policy recognition. [Release assessment](docs/final-release-assessment.md) · [Recovery procedure](docs/database-backup-recovery.md)

The staff desk uses a shared credential, SQLite assumes a single host, and Brew Buddy cannot inspect an order or hand off a case itself. With another week, add individual staff accounts and an audit trail, broaden multilingual complaint tests, and measure concurrent writes to establish when a PostgreSQL migration is warranted. For an external release, complete the image distribution and provenance review.
