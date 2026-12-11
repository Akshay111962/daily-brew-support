# Daily Brew production deployment

Daily Brew serves the customer site, browser APIs and staff desk from one HTTPS origin. Deploy a single application instance with a persistent, local SQLite volume. Redis holds shared security state and supports multiple workers sharing that same instance and disk.

## Runtime configuration

| Variable | Production setting |
| --- | --- |
| `DAILY_BREW_MODE` | `production` |
| `DAILY_BREW_WEB_ORIGIN` | Exact public HTTPS origin without a trailing slash |
| `DAILY_BREW_REDIS_URL` | Private authenticated Redis URI, preferably `rediss://` across hosts |
| `DAILY_BREW_REDIS_NAMESPACE` | Unique namespace per deployment, identical across its workers |
| `DAILY_BREW_API_KEY` | Dedicated high-entropy key for programmatic chat |
| `SUPPORT_STAFF_API_KEY` | Separate high-entropy staff sign-in and internal API credential |
| `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY` | `groq`, `openai/gpt-oss-20b`, and a runtime Groq key |
| `DAILY_BREW_RATE_LIMIT_PER_MINUTE` | Global chat quota for browser and API combined. Default 30. |
| `DAILY_BREW_LOGIN_LIMIT_PER_MINUTE` | Shared staff sign-in attempts. Default 10. |
| `DAILY_BREW_STAFF_LIMIT_PER_MINUTE` | Staff browser and programmatic operations, each with its own bucket. Default 180 each. |
| `DAILY_BREW_SUPPORT_DB_PATH` | Writable database on the persistent volume. Default `data/support.sqlite3`. |
| `DAILY_BREW_LOG_LEVEL` | `INFO` by default |

Use runtime secrets and limit Redis to the application network. Its dedicated ACL needs the session and quota namespace and the commands used by the scripts, including `EVAL`, `TIME`, `GET`, `SET`, `EXPIRE`, `TTL`, `INCR`, `DEL` and `PING`. Configure Redis persistence if staff sessions should survive Redis restarts. Use expiry-aware sizing and monitor eviction. Production requires configured Redis and fails closed when operations or readiness checks cannot reach it.

Staff enter the credential at `/staff`. HTTPS uses a host-only `__Host-` cookie with Secure, HttpOnly, Strict SameSite and Path=/. Sessions expire after 30 minutes of inactivity or eight hours overall. Origin and CSRF checks protect staff writes. To revoke all current sessions during a credential incident, rotate the staff key and restart the deployment with a fresh Redis namespace. Rotate programmatic and Groq credentials independently.

## Build and start

1. Build an immutable image tagged with the commit using `docker build -t daily-brew:<commit> .`.
2. Mount a persistent writable volume at `/app/data`. Grant UID/GID 10001 ownership or access. Import allowed order and ticket CSVs using `PYTHONPATH=src python scripts/import_support_data.py` with paths supplied at runtime. Keep backup copies and confirm row counts.
3. Start the image on the private network with that data volume and inject the runtime variables. Route TLS-terminated traffic from your ingress to port 8000. Enforce allowed hosts, HTTPS and request size limits at ingress. The default startup disables proxy-header processing and Uvicorn access logs. The application generates route-level JSON records.
4. Verify `/health` for liveness and `/ready` for traffic routing. Readiness checks retrieval initialization, Groq configuration, Redis connectivity and the production SQLite schema. It does not spend Groq credits or validate provider billing. Smoke-test a synthetic question and a staff sign-in after rollout.

For a host run, build with `npm ci` and `npm run build` under `frontend/`, sync Python with `uv sync --locked --no-dev`, then run `uvicorn daily_brew.api.main:app --app-dir src --host 127.0.0.1 --port 8000 --workers 1 --no-proxy-headers --no-access-log`.

## Operations and rollback

- Ship JSON logs to a restricted sink. Track request IDs, route latency, 429s, authentication failures, Redis errors, upstream timeouts, Groq usage and available disk space. Alert on readiness failures and sustained latency changes. Set provider spend limits for publicly reachable chat.
- Use SQLite’s online backup API or an orderly stopped-volume backup. Test restore into a fresh volume periodically. Avoid copying just the main file from a live WAL database.
- Roll back by routing to the previous immutable image with compatible runtime configuration and its original volume. Rotate or invalidate staff sessions if the rollback changes their format. Test restore before any future schema migration.
- Shared Redis does not make the order database horizontally scalable. Keep SQLite and the WAL on local storage attached to one host. Multiple independent instances with shared writable order data require a database such as PostgreSQL. Staff share one credential and lack per-user audit records. Offset pagination can shift as records change.
