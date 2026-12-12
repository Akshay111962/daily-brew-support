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

### Verified local rehearsal

The final rehearsal used the existing prompt14 candidate digest with separate named SQLite and Redis volumes on a private Docker network. For local TLS, Uvicorn listened on 8447 with read-only test certificates and Docker published only `127.0.0.1:8447`. Redis remained internal and authenticated. The probe used HTTPS with the rehearsal CA. For production proxy termination, keep the app private and use the probe appropriate to its listener.

Set Uvicorn `--timeout-graceful-shutdown 5` in the deployment command and give Docker at least fifteen seconds to stop the service, for example `docker stop --time 15 <app-container>`. The rehearsal reproduced a stuck TLS connection under an eight-second stop, then verified application cleanup with the bounded drain. Pass the timeout in the runtime command for the unchanged candidate. [Measured release rehearsal](final-release-assessment.md)

### Prompt 14 candidate and attestations

Build the pinned Trixie candidate locally and record its exact image digest. BuildKit mounts uv for the locked install and the runtime filesystem excludes pip. The Debian update step uses current signed repository indexes, so a later build can resolve newer system packages.

```powershell
docker buildx build --pull --sbom=true --provenance=mode=max -t daily-brew:prompt14-candidate .
docker image inspect daily-brew:prompt14-candidate
docker image save --output results/prompt14/candidate.oci.tar daily-brew:prompt14-candidate
docker scout cves local://daily-brew:prompt14-candidate
docker scout policy local://daily-brew:prompt14-candidate
```

Create the ignored evidence directory before exporting. Keep build arguments public. Supply application secrets at runtime. Docker Scout may send image metadata and package inventory to its service, so confirm the intended data flow before scanning organization images. On an engine without local attestation persistence, use the Buildx OCI exporter and verify both predicates and their subject digest from the exported index. Review policy and distribution obligations before promoting the candidate. [Prompt 14 measurements](prompt14-security-remediation.md)

### Resume container verification

Confirm `docker version` reports a server, then run from the repository root:

```powershell
$revision = git rev-parse HEAD
docker build --pull --label "org.opencontainers.image.revision=$revision" -t daily-brew:prompt13 .
docker image inspect daily-brew:prompt13
docker history --no-trunc daily-brew:prompt13
docker scout cves --only-severity critical,high,medium,low local://daily-brew:prompt13
```

Record the image ID, size, architecture, runtime UID/GID, health configuration, scanner version, advisory data timestamp and fix versions. For a registry release, attach BuildKit SBOM and provenance to the release digest. Use a supported, digest-pinned Redis image with a temporary private ACL or password config. Never publish its port. Create a dedicated private network and separate named volumes for synthetic SQLite and Redis AOF. Inject the app's test-only environment at runtime.

For the app rehearsal use `--read-only --tmpfs /tmp:rw,nosuid,nodev,noexec --cap-drop ALL --security-opt no-new-privileges:true --memory 512m --cpus 1 --pids-limit 128` with a writable named volume mounted at `/app/data`. Bind any gateway ports to loopback and route through a test HTTPS proxy. Verify runtime reads and writes with UID/GID 10001. Import synthetic data, save a draft, stop and recreate the app with the same volume, and repeat the reads. Interrupt Redis and verify liveness stays available while staff authorization and readiness fail closed. Restart Redis and check valid sessions and quotas. Verify Docker health transitions, SIGTERM shutdown, limits and runtime resource use before opening the release gate.

1. Build an immutable image tagged with the commit using `docker build -t daily-brew:<commit> .`.
2. Mount a persistent writable volume at `/app/data`. Grant UID/GID 10001 ownership or access. Import allowed order and ticket CSVs using `PYTHONPATH=src python scripts/import_support_data.py` with paths supplied at runtime. Keep backup copies and confirm row counts.
3. Start the image on the private network with that data volume and inject the runtime variables. Route TLS-terminated traffic from your ingress to port 8000. Enforce allowed hosts, HTTPS and request size limits at ingress. The default startup disables proxy-header processing and Uvicorn access logs. The application generates route-level JSON records.
4. Verify `/health` for liveness and `/ready` for traffic routing. Readiness checks retrieval initialization, Groq configuration, Redis connectivity and the production SQLite schema. It does not spend Groq credits or validate provider billing. Smoke-test a synthetic question and a staff sign-in after rollout.

For a host run, build with `npm ci` and `npm run build` under `frontend/`, sync Python with `uv sync --locked --no-dev`, then run `uvicorn daily_brew.api.main:app --app-dir src --host 127.0.0.1 --port 8000 --workers 1 --no-proxy-headers --no-access-log`.

## Operations and rollback

Redis AOF with `appendfsync everysec` is appropriate when continuity of recent session and quota state matters. RDB snapshots have a larger potential recovery gap. A fresh or evicted Redis data set can invalidate sessions and reset quotas. During an outage hold traffic at the readiness probe. After authenticated Redis comes back, verify readiness, check restored sessions if expected, and ask staff to sign in again if the state was lost. Rotate to a new namespace if restoring an older snapshot could resurrect a revoked session. The local rehearsal used authenticated Redis on loopback with a private AOF directory.

- Ship JSON logs to a restricted sink. Track request IDs, route latency, 429s, authentication failures, Redis errors, upstream timeouts, Groq usage and available disk space. Alert on readiness failures and sustained latency changes. Set provider spend limits for publicly reachable chat.
- Run the online SQLite backup and scheduled isolated restore drills. Keep the backup manifest with the database and validate the pair before recovery. [Database recovery runbook](database-backup-recovery.md)
- Roll back by routing to the previous immutable image with compatible runtime configuration and its original volume. Rotate or invalidate staff sessions if the rollback changes their format. Test restore before any future schema migration.
- Shared Redis does not make the order database horizontally scalable. Keep SQLite and the WAL on local storage attached to one host. Multiple independent instances with shared writable order data require a database such as PostgreSQL. Staff share one credential and lack per-user audit records. Offset pagination can shift as records change.
