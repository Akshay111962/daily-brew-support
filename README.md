# Daily Brew

Daily Brew is a software engineering take-home project for a coffee business. Part B is Brew Buddy, a customer-support assistant. Part C is an internal tool for order tracking and support. This first milestone implements the service foundation and its liveness endpoint. Chatbot answers, order lookup, persistence and the frontend are future work.

## Run locally on Windows

Use Python 3.13 and PowerShell from the repository root. With uv on PATH, use `uv` wherever the commands below use `.\.tools\Scripts\uv`. To bootstrap uv using the installed Python and pip:

```powershell
python -m venv .tools
.\.tools\Scripts\python -m pip install uv==0.13.14
.\.tools\Scripts\uv sync --locked --python 3.13 --no-python-downloads
.\.venv\Scripts\python -m uvicorn daily_brew.api.main:app --app-dir src --host 127.0.0.1
```

Visit [the health endpoint](http://127.0.0.1:8000/health) for `{"status":"ok"}`. The [interactive API docs](http://127.0.0.1:8000/docs) describe the route. Stop the server with Ctrl+C.

Configuration is optional. To customize application logging, copy `.env.example` to `.env`. Set `DAILY_BREW_LOG_LEVEL` to DEBUG, INFO, WARNING, ERROR or CRITICAL. Process environment values override the file. The default is INFO. Application lifecycle events use JSON. Uvicorn manages its own server and access logs.

## Verify a checkout

```powershell
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\ruff check .
.\.venv\Scripts\ruff format --check .
git diff --check
```

See the [architecture](docs/architecture.md), [research and trade-offs](docs/RESEARCH_LOG.md) and [contributor instructions](AGENTS.md).
