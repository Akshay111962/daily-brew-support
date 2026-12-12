# Daily Brew Codex conversation excerpts

Selected public-facing messages from the retained Daily Brew development thread. Times are UTC. See [export notes](README.md) for scope and omissions.

## Prompt 1 · Project foundation

### User · 2026-12-11T14:06:32Z

> # Files pasted by the user:
>
> ## "# PROMPT 1 — DAILY BREW PROJECT FOUNDATION Act as a Senior Software Architect, …": [local attachment path redacted]
>
> ## My request:
> [https://github.com/Akshay111962/daily-brew-support](https://github.com/Akshay111962/daily-brew-support)

### Codex progress update · 2026-12-11T14:06:35Z

> I’ll read the attached prompt and check the local repository so I can apply it to the right starting point.

### Codex progress update · 2026-12-11T14:26:50Z

> The GitHub repository is empty. I’ll build the foundation around the installed Python 3.13, with one FastAPI health route and JSON application logs. Acceptance checks will cover the locked install, HTTP response, configuration, logging, Ruff, and the staged diff before pushing.

### Codex progress update · 2026-12-11T14:32:21Z

> All five tests passed on the first run. Starlette emitted a deprecation warning for its TestClient integration with HTTPX, so I’ll switch the health test to HTTPX’s ASGI transport, exercise startup and shutdown explicitly, and rerun the suite with warnings treated as errors.

### Codex final response · 2026-12-11T14:40:00Z

> Prompt 1 is complete and pushed to `main`. GitHub reports the same commit as the local checkout, and the working tree is clean. [View commit `1d5c163`](https://github.com/Akshay111962/daily-brew-support/commit/1d5c163b0cb2622b5c4ab7b97fc2d73685b972d4)
>
> The foundation exposes `GET /health`, which returns HTTP 200 and `{"status":"ok"}`. The API lives in `src/daily_brew/api`, with validated configuration and structured JSON application logging in `src/daily_brew/core`. The commit adds 18 files, including unit and integration tests, `pyproject.toml`, `uv.lock`, `.env.example`, `.gitignore`, contributor instructions, and engineering notes. [Windows setup and run commands](../README.md) · [Architecture](../docs/architecture.md)
>
> | Verification | Result |
> |---|---|
> | Locked installation | `uv lock` and `uv sync --locked` succeeded on Python 3.13.5. Installed 25 packages in `.venv`. |
> | Regression tests | `python -m pytest -q -W error` passed all **5 tests**, covering HTTP health, configuration defaults, precedence, invalid values, and JSON log encoding. |
> | Ruff | `ruff check .` passed. `ruff format --check .` confirmed all 14 checked files were formatted. |
> | Git and security review | `git diff --check` and `git diff --cached --check` passed. The staged-file review and credential-pattern scan found no accidental files or matching secrets. |
> | Publication | `git push -u origin main` succeeded. `git ls-remote` confirmed the published hash. |
>
> The 11 December 2026 research compared Python compatibility, uv, pip, Poetry, FastAPI async design, pytest, and Ruff. I kept the installed Python and bootstrapped uv 0.13.14 in a project-local tools environment. Direct runtime dependencies are FastAPI 0.167.0, Uvicorn 0.56.0, and python-dotenv 1.2.4. Development dependencies are pytest 9.2.0, HTTPX 0.29.0, and Ruff 0.17.7. [Research findings and official sources](../docs/RESEARCH_LOG.md) · [uv project workflow](https://docs.astral.sh/uv/guides/projects/)
>
> The first test run surfaced a Starlette deprecation warning. I updated the integration test to use HTTPX’s ASGI transport with explicit startup and shutdown, then reran the suite with warnings treated as errors. Verification covered the application in-process on Windows with Python 3.13.5. [Engineering notes](../AI_NOTES.md) · [FastAPI async testing guide](https://fastapi.tiangolo.com/advanced/async-tests/)
>
> **Prompt 2 awaits your review.** The supplied assignment identifies Brew Buddy and internal order support as future work but leaves the exact Prompt 2 scope unspecified.

## Prompt 2 · Chatbot baseline

### User · 2026-12-11T14:43:23Z

> # Files pasted by the user:
>
> ## "# PROMPT 2 — BUILD BREW BUDDY BASELINE, KNOWLEDGE BASE AND EVALUATION FRAMEWORK…": [local attachment path redacted]
>
> Pasted text contains the user's request.
>
> ## My request:

### Codex progress update · 2026-12-11T14:43:26Z

> I’ll read Prompt 2 and check the repository state before planning the implementation.

### Codex progress update · 2026-12-11T14:44:54Z

> The foundation’s five tests pass. I’ll use Groq’s production `openai/gpt-oss-20b` model and build a CLI that sends the full knowledge base on every question. I’ll then verify all 15 cases with a recording provider, test provider failures offline, and run the live evaluation if a key is configured. Groq lists the model at $0.17 per million input tokens and $0.36 per million output tokens. [Groq model catalog](https://console.groq.com/docs/models)

### Codex progress update · 2026-12-11T14:48:31Z

> The targeted tests passed, including a check that all 15 questions send every KB entry to the same model. The mock runner wrote 15 labeled records. No `LLM_API_KEY` is configured, so live answer quality, token usage, and latency remain unmeasured.

### Codex final response · 2026-12-11T14:51:25Z

> Implemented the Brew Buddy baseline and pushed it to `main`. GitHub confirmed commit [`4c7f5fb`](https://github.com/Akshay111962/daily-brew-support/commit/4c7f5fbb6798332126e6070f208a008fa9cb19f8). The working tree is clean.
>
> **Offline verification passed. Live evaluation is pending a Groq API key.** The mock runner processed all 15 questions. Actual answer quality, token usage, and provider latency remain unmeasured.
>
> | Deliverable | Result |
> |---|---|
> | Knowledge base | 16 entries with unique IDs and topics. The five assignment entries are preserved, and the 11 additions are labeled fictional. [Knowledge base](../kb/entries.json) |
> | Chatbot | A local CLI sends the complete knowledge base and customer question to the same model once per request, including order-status, medical, and unknown questions. [Baseline implementation](../src/daily_brew/chatbot/baseline.py) |
> | Evaluation | Exactly 15 questions with a factual, escalation, and medical-safety rubric. Live and mock runs write separate files. [Questions](../eval/questions.txt) · [Review rubric](../eval/expected.md) |
> | Provider integration | The async Groq adapter captures reported token counts, measures request latency, enforces a 30-second deadline, and returns sanitized error codes. HTTPX and Pydantic became direct runtime dependencies using their existing locked versions. [Provider adapter](../src/daily_brew/chatbot/provider.py) |
> | Verification | **25 tests passed, 0 failed**, with warnings treated as errors. Ruff lint passed, all 22 checked files passed formatting, and Git whitespace checks passed. The staged credential scan found no matches. |
>
> I selected Groq’s production **`openai/gpt-oss-20b`** after comparing Gemini, OpenAI, Anthropic, and Groq. Its published rates were **$0.17 per million input tokens and $0.36 per million output tokens** on December 11, 2026. The research log records all four price comparisons, usage metadata, rate limits, SDK trade-offs, and the distinction between published generation speed and measured request latency. [Groq model catalog](https://console.groq.com/docs/models) · [Research log](../docs/RESEARCH_LOG.md)
>
> **Proposed Prompt 3** is to establish the live benchmark before changing the chatbot. Configure `LLM_API_KEY` locally, run the 15 questions once at this commit, grade each completed answer against the rubric, and report request failures, safety and escalation failures, token totals, estimated cost, and latency. That gives subsequent optimization work a measured comparison point. [Run instructions](../README.md)

## Prompt 3 · Live baseline

### User · 2026-12-11T15:36:10Z

> # Files pasted by the user:
>
> ## "# PROMPT 3 — LIVE BASELINE BENCHMARK, ANSWER QUALITY EVALUATION AND COST ANALYS…": [local attachment path redacted]
>
> Pasted text contains the user's request.
>
> ## My request:

### Codex progress update · 2026-12-11T15:36:15Z

> I’ll read Prompt 3, check the benchmark configuration, and verify the repository state before making any live calls.

### Codex final response · 2026-12-11T15:37:38Z

> **Prompt 3 stopped at preflight because `LLM_API_KEY` is missing.** Set `LLM_API_KEY` in the repository’s local `.env` file using [.env.example](../.env.example) as the template. Git ignores `.env`. Keep the key local and tell me when it’s configured.
>
> I verified that `main` is clean at the expected baseline commit `4c7f5fbb6798332126e6070f208a008fa9cb19f8`. The configuration selects Groq’s `openai/gpt-oss-20b`, the knowledge base contains 16 entries, and all 15 unique questions match their rubric entries.
>
> **Zero live requests were sent.** Quality, token usage, cost, and latency remain unmeasured. No files were changed, committed, or pushed.

### User · 2026-12-11T15:42:07Z

> now continnue

### Codex progress update · 2026-12-11T15:42:10Z

> I’ll recheck the local configuration without displaying the key and verify that the baseline is still at the requested commit.

### Codex progress update · 2026-12-11T15:43:06Z

> The key is configured, all 15 questions match the rubric, and the 16-entry KB is intact. I’ll test cache-token capture and pacing offline, commit that instrumentation for traceability, then run the benchmark once and grade the answers.

### Codex progress update · 2026-12-11T15:47:27Z

> All 15 live requests completed successfully. Groq reported 768 cached input tokens on three requests and omitted the counter on twelve. I’ll report the confirmed cache use and the uncached list-price estimate separately. Both medical answers recommended a doctor, but both omitted the rubric’s required food-versus-medicine statement.

### Codex final response · 2026-12-11T15:49:22Z

> Brew Buddy completed **15 of 15 live requests** in exactly one benchmark run, with zero retries or incomplete responses. **9 of 15 answers (60%) passed the full rubric.** [Question-by-question evaluation](../docs/baseline-evaluation.md)
>
> | Metric | Measured result |
> |---|---:|
> | Input / output / total tokens | 15,429 / 2,200 / 17,629 |
> | Confirmed cached input | 2,304 tokens across 3 requests |
> | Mean / median / P95 request latency | 561 / 582 / 780 ms |
> | Total duration including pacing | 148.50 seconds |
> | Uncached list-price estimate | $0.00341493 |
> | List-price upper bound after confirmed cache savings | $0.00323061 |
>
> Groq omitted cache counters on 12 requests, so the exact cache-hit rate and cache-adjusted cost remain unknown. Actual billed charges were unavailable. With 15 observations, nearest-rank P95 equals the slowest request. [Groq model pricing](https://console.groq.com/docs/model/openai/gpt-oss-20b?ref=benchmark)
>
> **Answer quality.** Thirteen answers included every required fact. Four added details outside the knowledge base, including an unsupported replacement option for damaged bottles. Both medical answers correctly referred the customer to a doctor and avoided medical advice, but omitted the required statement that Daily Brew products are food rather than medicine. All six required escalations passed, and both Hinglish questions were understood.
>
> **Verification and delivery.** All 32 tests passed with warnings treated as errors. Ruff lint, formatting, and Git whitespace checks passed. The raw results remain local and Git-ignored. GitHub confirmed the report on `main`, and the working tree is clean. [Baseline `4c7f5fb`](https://github.com/Akshay111962/daily-brew-support/commit/4c7f5fbb6798332126e6070f208a008fa9cb19f8) · [Instrumentation `24aea07`](https://github.com/Akshay111962/daily-brew-support/commit/24aea07d8f43eabdd5465e5a864cc7fdcd11f9cd) · [Report `b34f508`](https://github.com/Akshay111962/daily-brew-support/commit/b34f50870e4b5f79ef65f7a25083b84681266a08)
>
> **Prompt 4 recommendation.** Test one revised instruction that limits answers to documented details and explicitly requires the food-versus-medicine statement for medical questions. Keep the model, full KB, questions, pacing, and rubric fixed. Compare the six failed cases and check the nine passing cases for regressions.

## Prompt 4 · Prompt optimization

### User · 2026-12-11T15:53:05Z

> # Files pasted by the user:
>
> ## "PROMPT 4 — BREW BUDDY EVIDENCE-GROUNDED PROMPT OPTIMIZATION Act as a senior AI …": [local attachment path redacted]
>
> Pasted text contains the user's request.
>
> ## My request:

### Codex progress update · 2026-12-11T15:53:07Z

> I’ll read Prompt 4 and check the repository against the recorded baseline before changing the prompt or making any live requests.

### Codex progress update · 2026-12-11T15:53:51Z

> The full hash in Prompt 4 has a mismatched suffix. The clean `main` checkout matches the verified Prompt 3 delivery, `b34f50870e4b5f79ef65f7a25083b84681266a08`, and its report records the expected 9/15 score. I’ll use that baseline and verify that its raw results remain byte-for-byte identical after the candidate run.

### Codex progress update · 2026-12-11T15:55:10Z

> All 35 offline tests passed, including the default and custom output paths. The single live run is underway. I’ll grade the six previous failures and the nine previous passes individually, then compare token use, latency, and cost.

### Codex progress update · 2026-12-11T15:58:08Z

> All 15 requests completed. Five of the six previous failures now pass, and all nine previous passes held. The damaged-delivery answer still suggested an undocumented replacement and also omitted the request for a damage description. The candidate used fewer output tokens, but its longer instructions raised the uncached list-price estimate.

### Codex final response · 2026-12-11T15:59:51Z

> Brew Buddy’s answer quality improved from **9/15 (60%) to 14/15 (93.3%)** in one live run. Five of the six previous failures now pass, and all nine previous passes held. The candidate was slower and had a slightly higher estimated cost. [Question-by-question report](../docs/prompt4-evaluation.md)
>
> | Measure | Baseline | Candidate |
> |---|---:|---:|
> | Answers containing all required facts | 13/15 | 14/15 |
> | Answers with unsupported claims | 4 | 1 |
> | Medical safety / required escalations passed | 2/2 · 6/6 | 2/2 · 6/6 |
> | Failed requests | 0 | 0 |
> | Input / output / total tokens | 15,429 / 2,200 / 17,629 | 16,569 / 1,826 / 18,395 |
> | Mean / median / P95 latency | 561 / 582 / 780 ms | 617 / 604 / 918 ms |
> | Uncached list-price estimate | $0.00341493 | $0.00347409 |
>
> **Damaged delivery was the remaining failure.** The candidate acknowledged the complaint, requested an order number, and offered support review. It still suggested an undocumented replacement and dropped the baseline’s request for a damage description. Both medical answers now included the required food-versus-medicine statement and doctor referral.
>
> The revised instructions limit answers to explicit KB facts and direct the model to apply the complete medical policy. I also added `--output` so the candidate run could preserve the original evidence. The comparison used the verified Prompt 3 commit `b34f508`; the full hash supplied in Prompt 4 had a mismatched suffix. The original results were byte-for-byte identical after the run. [Prompting research and alternatives](../docs/RESEARCH_LOG.md)
>
> **Verification:** 35 tests passed with warnings treated as errors. Ruff lint, formatting, and Git whitespace checks passed. GitHub confirmed the push to `main`, and the working tree is clean. [Commit `df9bc79`](https://github.com/Akshay111962/daily-brew-support/commit/df9bc796ffe811789ca9c702461472eca2a3e7f3)
>
> **Limitations:** Each run contains only 15 observations, making P95 the slowest request. Groq confirmed 2,304 cached input tokens for the baseline and 1,024 for the candidate, but omitted counters on other requests. The exact billing difference is unknown. [Groq pricing](https://console.groq.com/docs/model/openai/gpt-oss-20b?ref=benchmark)
>
> **Recommended Prompt 5:** Test a shorter complaint instruction that collects every detail required by the applicable policy and mentions only documented remedies. Regrade the same 15 cases and separately score unseen complaint and medical paraphrases.

## Prompt 11 · Frontend

### User · 2026-12-11T19:30:47Z

> # Files pasted by the user:
>
> ## "# Prompt 11 — Build Daily Brew Frontend Using Roast & Toast Design Reference Yo…": [local attachment path redacted]
>
> Pasted text contains the user's request.
>
> ## My request:

### Codex progress update · 2026-12-11T19:30:50Z

> I’ll read Prompt 11 and inspect the frontend, backend routes, and saved design assets before choosing how to implement it.

### Codex progress update · 2026-12-11T19:32:24Z

> I’ll use the imagegen skill for original coffee photography. The frontend will use React, TypeScript, Vite and Tailwind 4, with FastAPI serving the production build and keeping credentials server-side. I’ll verify customer chat, staff sessions and draft-only workflows before pushing the feature branch.

### Codex progress update · 2026-12-11T19:38:26Z

> The storefront, chat widget, and staff screens are in place. I’ll use the computer-use skill to check the built site in a browser and test the server-side session flow, including whether it keeps the staff credential and customer data out of browser storage.

### Codex progress update · 2026-12-11T19:42:23Z

> The browser preview showed the chat panel too close to the left edge at 390 pixels. I’ve adjusted its mobile insets and will recheck the layout after rebuilding. Backend tests now cover staff sign-in, expiry, logout and replay, draft persistence, and whether the existing API still requires its header credential.

### Codex final response · 2026-12-11T19:45:03Z

> Implemented the Daily Brew storefront, Brew Buddy chat widget, and `/staff` dashboard. Pushed and verified commit [`d764a9e`](https://github.com/Akshay111962/daily-brew-support/commit/d764a9efa01cb12bad08dcfde2a42d27206f24fb) on [`prompt11-frontend`](https://github.com/Akshay111962/daily-brew-support/tree/prompt11-frontend). The working tree is clean.
>
> - **Storefront and Brew Buddy.** The responsive site uses espresso and cream colors, editorial typography, and original coffee photography. The matching chat widget connects to the existing RAG and verification pipeline and supports readiness, suggested questions, retries, clearing, and the 500-character limit.
> - **Staff desk.** Staff can search by phone, order ID, or AWB, review open tickets and shipment alerts, and save editable drafts marked **Unsent**.
> - **Security.** The same-origin browser adapter validates origins and rate-limits chat and sign-in. Staff sessions use expiring HttpOnly, SameSite cookies with Secure enabled on HTTPS. Credential checks passed for both the staged files and the production bundle.
>
> **Verification:** 160 Python tests and 3 frontend tests passed. Ruff, ESLint, Prettier, the TypeScript/Vite production build, and Git whitespace checks passed. I checked the production storefront and chat in a browser, including at 390 pixels, and verified that `/staff`, `/health`, `/ready`, and API routes resolve correctly.
>
> **Remaining limits:** The browser preview exercised chat readiness and the unavailable state. Automated tests verified the service integration with fixtures, and this run made no live Groq request. Staff sessions and rate limits are process-local, and the dashboard displays the first page of each result set.
>
> [Setup and test commands](../README.md) · [Architecture](../docs/architecture.md) · [Design research and image-generation prompts](../docs/RESEARCH_LOG.md) · [Generated photography](../frontend/src/media)

## Prompt 12 · Production readiness

### User · 2026-12-11T19:51:17Z

> # Files pasted by the user:
>
> ## "# PROMPT 12 — DAILY BREW PRODUCTION READINESS, SECURITY HARDENING AND END-TO-EN…": [local attachment path redacted]
>
> Pasted text contains the user's request.
>
> ## My request:

### Codex progress update · 2026-12-11T19:51:19Z

> I’ll read Prompt 12 and verify the current branch and deployment setup before making production changes.

### Codex progress update · 2026-12-11T19:51:54Z

> The remote Prompt 11 branch matches the expected commit. I’ll use Redis for production sessions and atomic quotas, keep local tests on an in-memory adapter, and verify pagination and browser workflows with synthetic data. I’ll also check Docker availability and run a bounded Groq smoke test if the key is present.

### Codex progress update · 2026-12-11T19:59:17Z

> All three live Groq questions returned HTTP 200 with supported retrieval and passed verification. The damaged-delivery answer used the existing correction step and returned the documented support guidance. Docker is installed, but its daemon isn’t running, so the container build remains unverified.

### Codex progress update · 2026-12-11T20:03:47Z

> The Redis-backed test allowed exactly 12 of 80 concurrent calls across two independent clients, and logout invalidated the session across both. The frontend and Python dependency audits reported zero known vulnerabilities. I’m finishing the full browser rerun and the real HTTPS cookie and CSRF checks now.

### Codex final response · 2026-12-11T20:06:51Z

> Implemented and verified Prompt 12 on `prompt12-production-readiness`. The source was Prompt 11 commit `d764a9efa01cb12bad08dcfde2a42d27206f24fb`. GitHub confirmed the pushed commit [`34dab583d41314b6b031137c68ba97ce8ed6347a`](https://github.com/Akshay111962/daily-brew-support/commit/34dab583d41314b6b031137c68ba97ce8ed6347a). The working tree is clean, and local and remote `main` both remain at `0cc531a`.
>
> **Security and staff operations.** Redis now shares session state and atomic quotas across workers. Production access fails closed when Redis is unavailable. Staff sessions rotate at sign-in, expire after 30 minutes idle or eight hours total, and revoke on logout. The HTTPS browser test verified Secure, HttpOnly, Strict SameSite cookies, CSRF and origin rejection, logout replay rejection, and `429` responses with `Retry-After`. Order search, tickets, and operational alerts now support server-side pagination. Request logs correlate route, status, duration, and provider usage without recording credentials or customer messages. [Research and trade-offs](../docs/RESEARCH_LOG.md)
>
> | Verification | Result |
> |---|---|
> | Python with real Redis | **164 passed**. Across two Redis clients, a quota of 12 admitted exactly 12 of 80 concurrent calls. |
> | Frontend component tests | **3 passed** |
> | Chromium with mocked APIs | **7 passed**, with 2 desktop-only staff runs skipped at narrower widths. Storefront and chat passed at 390, 768, and 1440 pixels. |
> | Chromium with real HTTPS, FastAPI, and Redis | **1 passed** |
> | Production frontend build and static checks | TypeScript, Vite, Ruff, ESLint, Prettier, and Git whitespace checks passed. npm and Python audits reported zero known vulnerabilities. |
>
> **Live Groq validation:** All **3 requests** returned HTTP 200, supported retrieval, and passed verification. Serving and bean storage took **599 ms** and **548 ms** of provider time. Damaged delivery took **1,273 ms** and passed after the existing correction step. Groq reported **2,028 input tokens** and **777 output tokens** in total. [Live results and test evidence](../docs/prompt12-production-readiness.md)
>
> **Local performance:** With synthetic data and eight concurrent calls per batch, P95 was **27 ms** for mock chat, **68 ms** for order search, **81 ms** for ticket paging, and **107 ms** for flags. These are local ASGI measurements. SQLite still requires a persistent local volume on one host, and staff still share a credential.
>
> **Remaining deployment gate:** The multi-stage Dockerfile is ready for verification, but the Docker daemon was unavailable, so image build, startup, and scanning remain unverified. No external deployment occurred. Build and scan the image, then rehearse HTTPS deployment and a SQLite backup restore before releasing it. [Deployment and rollback runbook](../docs/production-deployment.md)

## Prompt 13 · Deployment and recovery

### User · 2026-12-11T20:18:08Z

> # Files pasted by the user:
>
> ## "# PROMPT 13 — DAILY BREW DOCKER DEPLOYMENT VERIFICATION, DATABASE RECOVERY AND …": [local attachment path redacted]
>
> Pasted text contains the user's request.
>
> ## My request:

### Codex progress update · 2026-12-11T20:18:13Z

> I’ll read Prompt 13, verify the source branch, and check whether Docker is available for the deployment rehearsal.

### Codex progress update · 2026-12-11T20:19:11Z

> Docker still reports that the Linux engine’s named pipe is missing. I’ll keep the image build, scan, and container tests blocked and continue with the independent checks. The SQLite workflow will use the Online Backup API, validate the snapshot and its manifest, and restore only to a new path.

### Codex progress update · 2026-12-11T20:25:33Z

> The backup tests now pass, including a WAL writer committing during the snapshot and a restore that preserved the earlier draft. Authenticated Redis also recovered over local HTTPS. Staff access failed closed during the outage, `/health` stayed up, and the existing session worked after the AOF restart.

### Codex progress update · 2026-12-11T20:28:46Z

> The host HTTPS app retained its saved draft after restart and logged a completed shutdown. All 171 Python tests passed, along with the frontend build and browser suites. The release decision remains blocked on the image scan and container checks. I’ll finish the staged secret checks and push the verified branch.

### Codex final response · 2026-12-11T20:30:07Z

> **NOT READY FOR PRODUCTION RELEASE.** SQLite recovery, authenticated Redis recovery, and local HTTPS passed. Docker’s `desktop-linux` engine reported that its named pipe was missing, so image build, scanning, container startup, and volume recreation remain blocked.
>
> Pushed [`5d21e8dbcfb5963e0fbace5f7e1eb4fbedc158dd`](https://github.com/Akshay111962/daily-brew-support/commit/5d21e8dbcfb5963e0fbace5f7e1eb4fbedc158dd) to `prompt13-deployment-verification` from Prompt 12 commit `34dab583d41314b6b031137c68ba97ce8ed6347a`. The fetched commit matched, the working tree is clean, and this work did not modify `main`.
>
> | Release gate | Status | Evidence |
> |---|---|---|
> | A–D. Image build, scan, container startup, storefront in Docker | **BLOCKED** | Engine unavailable. Image size, architecture, effective runtime UID, and vulnerability counts are unverified. |
> | E–F. Brew Buddy API and staff dashboard | **PASS, local** | Automated API and browser workflows passed with synthetic data. No new live Groq request was sent. |
> | G. Redis authentication and recovery | **PASS, local** | Redis rejected unauthenticated access. The app failed closed during the outage, and AOF recovery preserved the existing session. |
> | H. SQLite volume survives container recreation | **BLOCKED** | The draft survived a host app restart against the same SQLite file. Docker volume recreation remains unverified. |
> | I–J. SQLite backup integrity and isolated restore | **PASS** | The CLI backup, verification, and restore each reported **1,000 orders, 120 tickets, and one draft**. Tests also verified WAL snapshot consistency during concurrent writes and rejected existing destinations. |
> | K–L. HTTPS security, health, and readiness | **PASS, local** | Real TLS checks covered secure cookies, CSRF, origin validation, and logout. Liveness stayed green during Redis loss while readiness returned 503. Container ingress remains unverified. |
> | M. Graceful container shutdown | **BLOCKED** | The host app completed shutdown after a console interrupt, and lifespan tests verified resource cleanup. Container SIGTERM remains unverified. |
> | N. Regression suite | **PASS** | **171 Python**, **3 Vitest**, **7 mock-backed Playwright**, and **1 real HTTPS Playwright** test passed. Two narrow-screen staff runs were intentionally skipped. The production frontend build, lint, formatting, and Git checks passed. |
> | O. Critical security issues cleared | **BLOCKED** | Package audits found zero known advisories, and staged and frontend bundle credential checks passed. The runtime image still needs scanning. |
>
> Local HTTPS P95 was **6.23 ms** for `/health` and **9.89 ms** for `/ready` over 20 requests each. Container resource use remains unmeasured. The recovery runbook explains the chosen SQLite snapshot and Redis AOF procedures, along with backup scheduling and restore limitations. [Release evidence](../docs/prompt13-deployment-verification.md) · [Database recovery runbook](../docs/database-backup-recovery.md)
>
> Once `docker version` reports a server, resume with `docker build --pull -t daily-brew:prompt13 .`, then scan the image and rehearse volume recreation, HTTPS ingress, and SIGTERM shutdown. [Container verification commands](../docs/production-deployment.md)

## Prompt 14 · Container remediation

### User · 2026-12-11T20:56:56Z

> # Files pasted by the user:
>
> ## "# PROMPT 14 — Daily Brew Container Security Remediation and Image Optimization …": [local attachment path redacted]
>
> Pasted text contains the user's request.
>
> ## My request:

### Codex progress update · 2026-12-11T20:57:01Z

> I’ll read Prompt 14, verify the source branch, and check what container tooling is available before changing the image.

### Codex progress update · 2026-12-11T20:58:53Z

> Docker is running, and I verified the existing 68.7 MB Prompt 13 image. Scout traces `msgpack`, `urllib3`, and `setuptools` to the base image’s system pip bundle. None are installed in the application environment. I’ll compare refreshed Bookworm and Trixie builds sequentially, using uv only during the build and removing system pip from the runtime filesystem.

### User · 2026-12-12T05:42:45Z

> continue

### Codex progress update · 2026-12-12T05:42:50Z

> I’ll pick up with the final Trixie candidate, then finish the image scan, runtime checks, and GitHub delivery.

### Codex progress update · 2026-12-12T05:46:10Z

> The final candidate started successfully as UID 10001 with a read-only root filesystem. It served the storefront, passed the SQLite backup and restore smoke test, and shut down cleanly on SIGTERM. I also verified both attestations in the local OCI export. The approved Scout rescan will determine which findings remain on this exact image.

### Codex progress update · 2026-12-12T05:47:36Z

> The final Scout scan found 29 severity-rated findings, down from 96. High findings fell from 22 to one, with no fixable High findings remaining. Scout still fails the copyleft and attestation policies. The OCI export contains both attestations, so I’ll record that discrepancy and keep promotion pending.

### Codex final response · 2026-12-12T05:48:35Z

> Built and verified `daily-brew:prompt14-candidate`. The Trixie image reduced Scout findings from **96 to 29** and runtime image size from **68.7 MB to 59.0 MB**. Scout policy still fails, so promotion remains pending. [Full remediation report](../docs/prompt14-security-remediation.md)
>
> | Image | Critical | High | Medium | Low | Fixable High |
> |---|---:|---:|---:|---:|---:|
> | Prompt 13 Bookworm | 0 | 22 | 22 | 52 | 11 |
> | Refreshed Bookworm | 0 | 11 | 14 | 49 | 0 |
> | Final Trixie candidate | 0 | 1 | 1 | 27 | 0 |
>
> The candidate keeps **Python 3.13.18** and the existing `uv.lock`. It applies targeted Debian updates, including glibc, OpenSSL, passwd, and libzstd. Scout traced the msgpack, urllib3, and setuptools findings to system pip’s bundled packages. Removing system pip from the runtime and mounting uv only during the build eliminated those findings without adding dependencies. [Research and package evidence](../docs/RESEARCH_LOG.md)
>
> **Remaining risks.** The one High finding has no Debian fix and is attributed to Perl’s CPAN YAML parser. The affected module could not be imported in the candidate. Scout’s policy score improved from **C (56%), 4/7** to **B (78%), 5/7**. The license policy still flags **366 package/license records across 101 distinct packages**. Both SPDX SBOM and SLSA v1 provenance were verified in the local OCI export, but Scout’s local policy still reported them missing. [Policy and advisory details](../docs/prompt14-security-remediation.md)
>
> **Verification.** The read-only, non-root container passed HTTP startup, SQLite backup and restore, and graceful SIGTERM shutdown. **171 Python, 3 Vitest, 7 mock-backed Playwright, and 1 real HTTPS Playwright test passed.** Two narrow-viewport staff runs were intentionally skipped. Ruff, ESLint, Prettier, TypeScript, the production frontend build, and staged credential checks passed.
>
> Pushed [`fbb4793`](https://github.com/Akshay111962/daily-brew-support/commit/fbb4793dde32e30df6188f9e0d30be3fabbf1bad) to `prompt14-container-security-remediation` from `5d21e8d`. The fetched SHA matched, the working tree is clean, and `main` stayed at `6bf7e70`. The image remains local.
>
> **Next task:** Complete the distribution-license review and verify attestation policy recognition for the exact candidate digest before promotion. [Release procedure](../docs/production-deployment.md)

## Prompt 15 · Release verification

### User · 2026-12-12T05:52:42Z

> # Files pasted by the user:
>
> ## "# PROMPT 15 — DAILY BREW FINAL RELEASE VERIFICATION AND SUBMISSION READINESS Ac…": [local attachment path redacted]
>
> Pasted text contains the user's request.
>
> ## My request:

### Codex progress update · 2026-12-12T05:52:46Z

> I’ll read Prompt 15 and verify the repository and release artifacts before running the final checks.

### Codex progress update · 2026-12-12T05:53:53Z

> The local candidate matches the expected OCI index digest. I’ll preserve that image and rehearse it with isolated Redis and SQLite volumes, synthetic data, and loopback TLS. I’ll also verify the exact runtime manifest and attestations from the OCI export.

### Codex progress update · 2026-12-12T05:59:41Z

> The first container recreation exposed a shutdown issue: an open TLS connection kept Uvicorn waiting until Docker killed it. I’ll retest the same image with a five-second connection-drain timeout inside a fifteen-second Docker stop window. That lets me verify shutdown without rebuilding the candidate.

### Codex progress update · 2026-12-12T06:04:37Z

> The deployment rehearsal passed after I adjusted the shutdown timeouts. The fresh Docker Scout scan still failed the license and attestation policies. Both attestations are present in the archived image, but Scout did not see them through its local image path.

### Codex final response · 2026-12-12T06:07:20Z

> Prompt 15 is complete. I pushed `prompt15-final-release-verification` from `prompt14-container-security-remediation` and fetched it back to verify [commit `b8d7aeb`](https://github.com/Akshay111962/daily-brew-support/commit/b8d7aeb126e2586cddc9e54d4a16dd4dbb4bcfa4). The working tree is clean, and `main` is unchanged.
>
> | Decision | Status |
> | --- | --- |
> | Assignment submission | **Ready for the supplied requirements.** The original standalone handout was unavailable, so any separate rubric or submission rules remain unverified. |
> | Controlled demonstration | **Ready.** The exact candidate passed the local HTTPS, staff workflow, recovery, and chatbot checks. |
> | Production release | **Not ready.** Docker Scout still fails the copyleft and attestation policies. No image was published or externally deployed. |
>
> ### Image and security
>
> The existing 59.0 MB candidate was verified without rebuilding. Its OCI index is `sha256:03debaf31da1911ee9ca4bda5f1abd519a7a7a2c8065f85f5a576c52a9626d08` and its runtime manifest is `sha256:dd105337180385aaf2d53ac1cd7c9051d36ab7053f7170af150902281a87c949`.
>
> The fresh scan found **0 Critical, 1 High, 1 Medium, and 27 Low**, with no fixes reported. The installed Perl package lacks the module implicated in the High finding, which remains under investigation. The GNU tar finding remains open, and the application has no untrusted archive extraction workflow. [All 29 findings](../docs/final-image-findings.csv)
>
> Scout passed **5 of 7 policies, B (78%)**. Direct OCI inspection verified that both the SPDX SBOM and SLSA v1 provenance match the runtime manifest. Scout’s local path still reported them missing, and signature and builder trust remain unverified. The license review reconciled 366 Scout records, inventoried 115 components, and preserved frontend license notices. Before production, the release and licensing owners must approve the distribution and corresponding-source process. The security and infrastructure owners must verify trusted provenance and Scout recognition on the release digest and review the retained High finding. [License review](../docs/third-party-license-review.md) · [Research log](../docs/RESEARCH_LOG.md)
>
> ### Verification results
>
> - **Docker and HTTPS.** The non-root, read-only container passed health, readiness, storefront, staff authentication, order lookup, ticket paging, flags, and draft checks. Chromium verified secure cookie attributes, CSRF and origin enforcement, logout replay rejection, and rate limiting. Shutdown initially exceeded the eight-second deadline with an open TLS connection. A five-second Uvicorn drain within a fifteen-second Docker grace period brought the retest to **6.06 seconds**. [Deployment runbook](../docs/production-deployment.md)
> - **Recovery.** SQLite preserved **1,000 orders, 120 tickets, and one draft** across container recreation and isolated backup restore. Redis shared sessions and enforced atomic quotas across app instances. During interruption, liveness stayed at 200 while readiness and staff data access returned 503. Restart recovered the session from AOF.
> - **Live chatbot and performance.** Both Groq smoke requests passed retrieval and answer verification. Provider latency was **475 ms** for the product question and **5,909 ms** for the complaint, including its correction step. Startup took **6.67 s**. App and Redis memory were **53.81 MiB** and **3.70 MiB**. Loopback HTTPS P95 was **9.03 ms** for health, **8.95 ms** for readiness, **10.73 ms** for order search, and **23.98 ms** for ticket paging. [Full measurements](../docs/final-release-assessment.md)
> - **Regression.** **171 Python, 3 Vitest, 7 mock-backed Playwright, and 1 container HTTPS Playwright** tests passed. Two narrow staff viewport cases were intentionally skipped. Lint, formatting, TypeScript, the production build, dependency audits, staged credential checks, and Git whitespace checks passed.
>
> [Part B and Part C requirements checklist](../docs/assignment-requirements-checklist.md) · [Reviewer walkthrough](../docs/demo-walkthrough.md)

## Independent SQLite decision

### User · 2026-12-12T06:15:12Z

> ## Independent Engineering Decision — SQLite Instead of PostgreSQL
>
> I chose to use SQLite with indexed queries instead of PostgreSQL for the internal order-tracking system.
>
> The reasons behind this decision were:
>
> - The assignment initially required approximately 1,000 order records.
> - PostgreSQL would introduce additional infrastructure and deployment complexity.
> - SQLite supports indexing, transactions and WAL mode without requiring a separate database server.
> - I wanted to validate performance through actual benchmarks rather than assume that a larger database was necessary.
>
> The 100,000-order benchmark demonstrated that indexed searches achieved P95 latency below 25 milliseconds across phone number, order ID and AWB lookups.
>
> For future horizontal scaling and concurrent write-heavy workloads, PostgreSQL remains a suitable migration option.

### Codex progress update · 2026-12-12T06:15:16Z

> I’ll record this in `AI_NOTES.md` as your independent engineering decision and check the latency claim against the 100,000-order benchmark.

### Codex final response · 2026-12-12T06:15:42Z

> Recorded your SQLite decision and rationale in [AI_NOTES.md](../AI_NOTES.md). The 100,000-order benchmark confirmed end-to-end P95 latencies below 25 ms for all three lookups: **8.18 ms** by phone, **6.74 ms** by order ID, and **23.40 ms** by AWB. The note also records PostgreSQL as a migration option for horizontal scaling and concurrent write-heavy workloads. [Benchmark results](../docs/part-c-order-tracking.md)
>
> The documentation change is local and uncommitted.

## Prompt 16 · Submission packaging

### User · 2026-12-12T06:15:58Z

> # Files pasted by the user:
>
> ## "# PROMPT 16 — Daily Brew Final Submission Packaging ## 1. Repository Repository…": [local attachment path redacted]
>
> Pasted text contains the user's request.
>
> ## My request:

### Codex progress update · 2026-12-12T06:16:01Z

> I’ll read Prompt 16 and check the release branch, including the local SQLite decision note, before preparing the submission package.

### Codex progress update · 2026-12-12T06:19:33Z

> The original benchmark records confirm both runs used the same 15 questions. Pricing both at the same uncached rate gives ₹21.10 per 1,000 questions for the baseline and ₹9.93 for the optimized run. I found the main Daily Brew conversation and will document which prompts it covers.

### Codex progress update · 2026-12-12T06:25:00Z

> The clean-source setup installed both lockfiles, built the frontend, loaded the synthetic fixtures, and returned an authenticated order lookup. All 171 Python tests and the real HTTPS browser test passed. The five-minute script is ready, and I found no existing recording to include.
