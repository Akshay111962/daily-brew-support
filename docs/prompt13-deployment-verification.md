# Prompt 13 deployment verification

**NOT READY FOR PRODUCTION RELEASE.** The core recovery and host security checks passed. Required image, container, and volume gates remain blocked by the unavailable Docker engine. No external deployment was performed.

Source `prompt12-production-readiness` at `34dab583d41314b6b031137c68ba97ce8ed6347a`. Target `prompt13-deployment-verification`. Tests ran on 12 December 2026 in India Standard Time.

## Verification plan and Docker preflight

1. Verify source history, active Docker context and host resources before building.
2. Implement SQLite snapshot, verification and exclusive restore independently of Docker. Exercise WAL and concurrent commits with synthetic data.
3. Rehearse authenticated Redis outage and recovery against a real local HTTPS app. Check browser security and lifecycle regressions.
4. Build, inspect and scan the image, then exercise the least-privilege container and volume recreation. Advance the release only with evidence for each required gate.

Docker CLI 29.7.2 found Buildx 0.36.0-desktop.1, Compose 5.3.1 and Scout 1.24.0. The active context was `desktop-linux`. Drive D had about 64.5 GiB available and drive C had 28.0 GiB. Host memory was about 15.6 GiB total with 3,202 MiB available when sampled. Daemon-side BuildKit and resource limits could not be inspected.

> failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine; check if the path is correct and if the daemon is running: open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified.

The build context review verified allowlisted source, lockfiles, reference KB and frontend inputs with explicit exclusions for environment files, keys, Git and SQLite artifacts. The Dockerfile declares UID/GID 10001, SIGTERM, port 8000, a liveness probe and locked runtime-only Python dependencies. These are static findings. Image size and architecture, effective UID, runtime dependency inventory, history, image secret scanning, SBOM, provenance, and Scout severity counts are unavailable until a build succeeds. Image advisory database version was not observed. [Deployment commands](production-deployment.md)

## Independent verification

- **SQLite recovery** was implemented and tested. CLI backup, verification and isolated restore each reported **1,000 orders, 120 tickets and one draft** on the synthetic rehearsal database. The integration test committed a concurrent draft update and insert after the WAL snapshot was pinned. Restored search and draft reads matched the earlier snapshot. Existing destination files and sidecars, tampered digests or counts, SQLite corruption, foreign-key errors and simulated storage exhaustion were checked.
- **Redis and HTTPS** were tested using authenticated Redis 7.0.15 on loopback with AOF every-second fsync, and Uvicorn serving the production frontend over local TLS. An unauthenticated Redis connection was rejected. During the outage, `/health` returned 200 and readiness and staff calls failed closed. A graceful Redis restart on the same AOF restored readiness and accepted the still-valid session. SQLite retained the unsent draft. The local lab neither exposed Redis publicly nor sent a Groq request.
- **Application lifespan** tests verified release of the HTTP client, Redis client and retriever. They checked liveness and readiness with successful and failed SQLite initialization. The host HTTPS app retained its draft across restart and logged completed shutdown after a console interrupt. Captured logs contained none of the temporary credential values or draft content. Container SIGTERM, Docker health transitions and persistent-volume recreation remain blocked.
- **Regressions and package audits** passed with 171 Python tests using authenticated Redis, 3 Vitest tests, 7 mock-backed Playwright tests, and 1 real HTTPS Playwright test. The mock matrix skips the staff workflow in two narrow viewports. The locked npm install and TypeScript/Vite build passed. Ruff, ESLint and Prettier passed. npm found zero known package advisories, and uv found none in 26 packages. Debian base-image packages remain unscanned.
- **Local HTTPS probes** used 20 sequential requests per route with one HTTP client. Mean/median/P95 in milliseconds were **4.23/5.25/6.23** for `/health` and **6.85/6.55/9.89** for `/ready`. These are host measurements. Container startup, CPU, memory, size and endpoint timings were not measured. The existing 100,000-order benchmark was preserved.

## Release checklist

| Gate | Status | Evidence or dependency |
| --- | --- | --- |
| A. Docker image build | BLOCKED | Linux Docker daemon unavailable |
| B. Image vulnerability scan | BLOCKED | Scout installed. No image exists for this revision. |
| C. Application starts in Docker | BLOCKED | No built image |
| D. React storefront in Docker | BLOCKED | Host frontend and browser tests passed |
| E. Brew Buddy API | PASS | Offline provider and API contracts passed. Live Groq was last exercised in Prompt 12. |
| F. Staff dashboard | PASS | Chromium workflow and local HTTPS staff checks |
| G. Redis authentication and shared state | PASS | Authenticated outage and AOF recovery drill, plus concurrent shared quota tests |
| H. SQLite persistent volume recreation | BLOCKED | Local recovery and file persistence confirmed. Docker volume rehearsal pending. |
| I. Backup integrity | PASS | Online backup, digest, schema, integrity, foreign-key and row-count checks |
| J. Restore to isolated destination | PASS | New path, order search and saved draft verified |
| K. HTTPS security | PASS | Real loopback TLS cookie, CSRF, origin and logout checks. Container ingress pending. |
| L. Health and readiness | PASS | Host outage checks and ASGI lifecycle tests. Docker health transition pending. |
| M. Graceful container shutdown | BLOCKED | Application resource cleanup passed. Docker SIGTERM pending. |
| N. Python and frontend regressions | PASS | Python, Vitest, Chromium, format, lint and build checks |
| O. No unresolved critical security issue | BLOCKED | Package audits and staged secret checks clear. Runtime image scan pending. |

Resume with the exact build and scan commands in the [production runbook](production-deployment.md). Rehearse volume recreation, packaged health checks and SIGTERM before approving a production release. [Recovery runbook](database-backup-recovery.md) · [Research](RESEARCH_LOG.md)
