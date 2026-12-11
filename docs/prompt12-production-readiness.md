# Prompt 12 production-readiness validation

Source branch `prompt11-frontend`, commit `d764a9efa01cb12bad08dcfde2a42d27206f24fb`. Target branch `prompt12-production-readiness`. Validation ran on 12 December 2026 in India Standard Time. This branch prepares deployment. No external deployment was performed.

## Changes and acceptance checks

1. Replace process-local production authentication and quotas with Redis, retain an isolated development adapter, and test fail-closed behavior, session expiry, logout and concurrent quota enforcement.
2. Add server-side pages for order search, tickets and operational flags. Keep search filters and return counts without fetching the entire data set. Verify two distinct ticket pages in API tests and navigate forward and back in the browser.
3. Build the frontend and run the offline browser suite in three viewport sizes. Separately validate real cookie attributes, CSRF enforcement, origin rejection and replay against local HTTPS backed by Redis.
4. Run exactly three live Groq questions through the FastAPI browser adapter and inspect answer and verification results. Measure controlled local concurrency with the fixture provider. Review dependency advisories, configuration and deployment instructions.

## Test evidence

| Test boundary | Observed result |
| --- | --- |
| Python, with isolated Redis | **164 passed** with warnings treated as errors. Redis tests used two independent clients and 80 competing operations. A quota of 12 admitted exactly 12 requests. |
| Frontend component suite | **3 passed**. |
| Chromium mock-backed tests | **7 passed**, **2 intentionally skipped**. Storefront and chat ran at 390, 768 and 1440 pixels. The authenticated workflow ran in the desktop project. |
| Chromium with local HTTPS, FastAPI and Redis | **1 passed**. Verified the real HttpOnly, Secure, Strict SameSite host cookie, session continuity, CSRF and origin rejection, no credentials in browser storage or scripts, logout replay rejection and 429 with Retry-After. Used a short-lived certificate on loopback and synthetic data. |
| Static and dependency checks | Ruff lint and formatting, ESLint, Prettier and Git whitespace checks passed. npm audit reported 0 vulnerabilities. uv audit found no known advisories in 26 audited packages. |
| Production frontend | TypeScript and Vite production build succeeded. The real HTTPS test used that build served by FastAPI. |
| Container | Multi-stage Dockerfile prepared. Docker's installed CLI could not reach the Linux engine, so image build, startup and image scanning remain unverified. |

Run `npm run test:e2e` in `frontend/` for offline browser coverage. For the real security specification, build the frontend, supply a local test certificate to Uvicorn on `https://127.0.0.1:8447`, and configure production mode with that origin, an isolated Redis namespace, synthetic data and the fixture credential named in the specification. Set `DAILY_BREW_E2E_HTTPS=1` to select the loopback-only test. Its certificate tolerance is scoped to the test project.

## Live Groq smoke test

Three sequential questions used the configured `openai/gpt-oss-20b`. Each returned HTTP 200 with retrieval SUPPORTED, final verification PASS and no provider error. Provider latency includes correction time where reported. No request was retried. The existing correction pipeline ran for damaged delivery.

| Question | Answer evidence | Correction | Input / output tokens | Provider time |
| --- | --- | --- | ---: | ---: |
| Serve Original cold brew | Ready to drink, chilled straight or over ice, optional dilution and milk | No | 469 / 139 | 598.51 ms |
| Store coffee beans | Airtight, away from direct sunlight, within four weeks of opening | No | 428 / 97 | 548.28 ms |
| Damaged delivery | Acknowledged complaint, requested order number and damage description, and offered review of return or refund options | Yes | 1,131 / 541 | 1,273.47 ms |

The report records answer evidence rather than committing transcripts. The Python browser-adapter smoke test measured provider behavior. Chromium chat interaction was verified separately with controlled API responses. Automated error scenarios cover rate limits and provider failures without additional live calls.

## Local performance

`PYTHONPATH=src python scripts/verify_api.py` used the committed synthetic CSVs (1,000 orders and 120 tickets), temporary SQLite, in-process ASGI and an offline provider. Each endpoint had 40 measured calls in batches of eight. Page size was 25. There were no timed network or TLS hops. Memory was not profiled. These figures characterize this local test only.

| Operation | Mean | Median | P95 |
| --- | ---: | ---: | ---: |
| Mock chat API | 17.811 ms | 17.278 ms | 27.200 ms |
| Retrieval | 0.278 ms | 0.220 ms | 0.431 ms |
| Deterministic verification | 0.139 ms | 0.102 ms | 0.183 ms |
| Order search API | 48.843 ms | 48.585 ms | 68.334 ms |
| Ticket page API | 58.731 ms | 57.873 ms | 80.839 ms |
| Staff flag API | 63.367 ms | 60.552 ms | 106.702 ms |

Provisional P95 targets for the same local workload are 50 ms for mock chat, 120 ms for search and ticket pages, 160 ms for flags, and 5 ms each for retrieval and verification. Re-establish targets under deployed TLS, Redis, storage and realistic ticket volume. Fixed-window quotas allow boundary bursts, and global limits can affect multiple users at once.

## Deployment gate

Build and scan the image with a running Docker engine, then rehearse deployment with a persistent local data volume and production TLS. Verify backup restore and Redis persistence settings. The [deployment runbook](production-deployment.md) covers setup, probes, rollback, limitations and monitoring.
