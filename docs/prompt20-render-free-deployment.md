# Prompt 20 · Render Free demo

## Status and source

Public deployment is **BLOCKED** by the open licensing, vulnerability disposition and provenance review. The Render workspace and the Groq organization's Free plan have yet to be verified. Hosted acceptance is **SKIPPED**. Publish a URL only after the approved deployment passes the checks below.

The source is `prompt19-live-acceptance`, requested commit `c3d73a5208a222ea8c0d360d69635091854c2b18`. The deployment branch `prompt20-render-free-deployment` inherits that commit and its storefront staff sign-in follow-up, `15157a82e7603ecaed226f9c6ead7b77bdabee2e`. [Prompt 19 acceptance](prompt19-live-acceptance.md)

## Architecture and limits

| Resource | Configuration and limits checked on 12 December 2026 |
| --- | --- |
| Workspace | Hobby with no payment method. 5 GB outbound transfer, 500 Starter build minutes and 750 Free web instance-hours shared per month. Render suspends services or disables builds when the relevant allowance runs out. |
| `daily-brew` | Free Docker web service in Singapore, 512 MB RAM, 0.1 CPU, one worker. Runs the root Dockerfile. React assets, browser API, SSE, staff sign-in and staff APIs use one origin. Render terminates HTTPS and supplies `PORT`. Uvicorn ignores forwarded headers and runs as UID 10001. |
| `daily-brew-memory` | Free Key Value in Singapore, 25 MB, 50 connections and one Free instance per workspace. Redis-compatible Valkey 8. Private service reference, empty public allowlist, persistence off and memory eviction disabled. |
| SQLite | Writable container-local business and support databases. The business seed creates five products, three outlets, inventory and offers. The support startup imports 1,000 orders and 120 tickets using a serialized transaction that inserts missing rows and preserves existing edits and drafts. Both stores initialize before the server accepts traffic. |
| Groq | Direct HTTPS API using `openai/gpt-oss-20b`. Listed Free limits of 30 requests/min, 1,000 requests/day, 8,000 tokens/min and 200,000 tokens/day. Account limits and model access must be confirmed in Groq Console before live inference. |

Render can spin down the web process after 15 minutes without inbound traffic. The first genuine request can take about a minute. Web instance restarts and deploys can erase SQLite data and staff drafts. A fresh instance rebuilds the synthetic data. Key Value restarts can clear conversations, staff sessions, quotas and cooldowns. A healthy Key Value instance preserves conversations across web restarts, subject to the existing 30-minute inactivity and 24-hour absolute session deadlines. [Render Free tier](https://render.com/docs/free) · [Pricing](https://render.com/pricing) · [Build pipeline](https://render.com/docs/build-pipeline) · [Key Value](https://render.com/docs/key-value) · [Groq rate limits](https://console.groq.com/docs/rate-limits)

## Environment and cost protection

| Variable | Value or source |
| --- | --- |
| `DAILY_BREW_MODE`, `DAILY_BREW_FREE_DEMO`, `DAILY_BREW_EXPOSE_DOCS` | Blueprint. `production`, `true`, `false`. |
| `DAILY_BREW_API_KEY`, `SUPPORT_STAFF_API_KEY` | Render generates independent 256-bit values. Retrieve them in the service's **Environment** tab as needed. The staff value is the staff dashboard sign-in credential. Keep both values private. |
| `LLM_API_KEY` | Enter manually in the Blueprint secret prompt using a key from your verified Free Groq organization and project. |
| `LLM_PROVIDER`, `LLM_MODEL` | Blueprint. `groq`, `openai/gpt-oss-20b`. |
| `DAILY_BREW_WEB_ORIGIN` | Defaults to Render's exact `RENDER_EXTERNAL_URL` in demo mode. An explicit value must be the actual assigned HTTPS origin without a trailing slash. |
| `DAILY_BREW_REDIS_URL` | Blueprint service reference to the internal Key Value URL. The app uses its own namespace and caps the demo pool at 32 connections. |
| `DAILY_BREW_SUPPORT_DB_PATH`, `DAILY_BREW_BUSINESS_DB_PATH` | `/app/data/support.sqlite3` and `/app/data/business.sqlite3`. |
| `DAILY_BREW_ORDERS_CSV_PATH`, `DAILY_BREW_TICKETS_CSV_PATH` | Read-only fixture inputs `/app/demo/orders.csv` and `/app/demo/tickets.csv`. |
| `DAILY_BREW_RATE_LIMIT_PER_MINUTE`, `DAILY_BREW_NEW_SESSIONS_PER_MINUTE` | Blueprint. 30 chat requests/min across the service and 12 new browser sessions/min. Existing staff and login limits remain in effect. |
| `DAILY_BREW_LLM_RPM_LIMIT`, `DAILY_BREW_LLM_RPD_LIMIT`, `DAILY_BREW_LLM_SESSION_RPM_LIMIT`, `DAILY_BREW_LLM_MAX_CONCURRENT` | Blueprint. 10/minute globally, 100 per expiring 24-hour window globally, 5/minute per established session or shared anonymous bucket, and 3 in flight. |

Every provider call reserves its request count, conservative token estimate and concurrency slot in Redis before sending to Groq. This includes streaming, corrective calls and structured verification calls. The demo caps completions at 768 tokens and reserves input UTF-8 bytes plus framing and the allowed completion against estimated budgets of 7,500/minute and 180,000/24 hours. The minute estimate can limit throughput before the request ceiling. Redis errors block inference. Quota exhaustion leaves greeting and catalogue routes available. Groq HTTP 429 sets a shared cooldown. JSON clients receive HTTP 429 with `Retry-After`, and a started SSE response uses a terminal error event with the equivalent retry interval. The UI lets visitors retry after the interval and use deterministic features meanwhile.

## Release gate

The candidate serves frontend licence and copyright notices at `/third-party-notices.txt`. A hosted demo delivers JavaScript and fonts to browser visitors, so reviewer approval covers the frontend notices, OFL terms and asset provenance. Container distribution conveys the runtime to recipients and requires a separate review of licenses and source-version availability on the exact digest, including applicable GPL/LGPL corresponding-source, relinking or replacement requirements and certifi's MPL obligations. Keep installed Debian notices and obtain the matching patched source versions where redistribution requires them. The upstream Valkey version used in local testing is BSD-3-Clause. The release owner and licensing reviewer must approve the distribution scope and exact-source process. The security owner must accept or remediate remaining findings and confirm trusted provenance for the promoted artifact. The existing reports identify outstanding Scout copyleft and attestation-policy gates. [Prompt 14 remediation](prompt14-security-remediation.md) · [Prompt 15 assessment](final-release-assessment.md) · [Licensing review](third-party-license-review.md) · [Valkey license](https://github.com/valkey-io/valkey/blob/8.1.13/COPYING)

The local Linux/amd64 candidate runtime manifest is `sha256:dd9529efb6a99f156e3e5aa1cde2639ff2bd7585872b91d7f4a4ffd8fe11a02b`. Buildx produced a local OCI archive with an SPDX SBOM containing 108 package entries and SLSA v1 provenance. Both statements named the runtime manifest as their subject. The image config and attestations passed the configured-secret check. Scout 1.24.0 reported 0 Critical, 1 High, 1 Medium and 27 Low findings, with zero reported fixes. The High finding is `CVE-2026-148636` on the Debian Perl package and the Medium finding is `CVE-2025-45582` on GNU tar. No exemptions were applied. The local BuildKit output has no signed trusted builder identity or embedded source revision. Render would build its own image, so the promoted digest and its scan and provenance require separate review. [Build attestations](https://docs.docker.com/build/metadata/attestations/) · [Debian Perl tracking](https://security-tracker.debian.org/tracker/CVE-2026-148636) · [Debian tar tracking](https://security-tracker.debian.org/tracker/CVE-2025-45582)

The default Scout policy **FAILED** with 5 of 7 checks met. It flagged 366 package-license records and reported both required attestations missing from its local view. Direct verification of the OCI archive found both predicates. That difference leaves the attestation-recognition gate open. Local evidence is in the ignored `results/prompt20-candidate.tar`, `results/prompt20-sbom.spdx.json`, `results/prompt20-provenance.json`, `results/prompt20-scout-cves.txt` and `results/prompt20-scout-policy.txt`.

## Local verification

- Validated `render.yaml` against Render's published JSON Schema and asserted the exact two-service Free plan, region, persistence and network settings. Workspace-dependent validation requires authenticated Render access. [Blueprint schema](https://render.com/schema/render.yaml.json)
- Ran the no-cache Docker build, including `uv sync --locked --no-dev --no-python-downloads` and `npm ci`. The final rebuild reused the dependency layers and used a tightened context allowlist. A BuildKit probe verified that local dependency directories, generated frontend assets and browser reports were excluded. Neither lock file changed.
- Rehearsed two fresh Docker containers limited to 512 MB and 0.1 CPU. Both ran as UID 10001, bound to the supplied port 10079, passed `/health` and `/ready`, and shut down cleanly on SIGTERM. Each restored 1,000 orders, 120 tickets, 5 products, 3 outlets, 15 inventory entries and 3 offers. The new databases started without staff drafts. The application served the React bundle and third-party notices and blocked documentation and database file requests.
- Connected the rehearsal container to the isolated Redis instance across a Docker network. Exercised catalogue and budget filters, mocked direct inference and verified storage guidance, SSE, retry signaling, session restoration and isolation, Clear Chat, staff sign-in and CSRF. Groq calls used a fixture transport throughout. Local database files never entered the disposable containers.
- Ran `python -m pytest -q -W error` with `DAILY_BREW_TEST_REDIS_URL` pointing first to an isolated Redis container and then to Valkey 8.1.13. Both runs passed all 263 tests. Coverage includes seed recovery and preservation, malformed CSV rejection, secure cookies, staff rejection, SSE, 429 cooldown, quota exhaustion and fail-closed behavior with mocked Groq.
- Passed `ruff check .`, `ruff format --check .`, `npm run build`, `npm run lint`, `npm run test` (seven tests), and `npm run format`. Run Python commands from the repository root and npm commands from `frontend/`. [Local setup](../README.md)
- Playwright passed seven storefront, chat and staff cases across 390, 768 and 1440 px Chromium viewports. Two viewport-specific cases were skipped by the suite. The rerun used a separate local preview port after the default port was occupied.

## Deployment after approval

1. Confirm the target Render workspace uses **Hobby**, has no payment method and has Free Key Value capacity. Confirm the Groq organization is on **Free**, its project can access the configured model and its limits are at least the demo's configured limits. Use a key from that project.
2. Sign in to the [Render Dashboard](https://dashboard.render.com/). Choose **New → Blueprint** and connect the GitHub repository `Akshay111962/daily-brew-support`. Select `prompt20-render-free-deployment` and keep the root `render.yaml` Blueprint path.
3. Review the resource preview. It must show exactly `daily-brew` **Free** Docker Web Service and `daily-brew-memory` **Free** Key Value, both in Singapore. Confirm there are no additional resources or paid selections. If the workspace lacks a Free slot or a supported region, stop before applying and resolve that constraint.
4. Enter only `LLM_API_KEY` in the secret prompt. Select **Deploy Blueprint**. Wait for the Docker build and watch the service **Events** and **Logs** for startup and a passing `/health`. Store the generated staff secret securely. [Blueprint setup](https://render.com/docs/infrastructure-as-code) · [Docker on Render](https://render.com/docs/docker)
5. In Key Value **Info → Networking**, verify that the public allowlist is empty. In the web service **Environment**, verify the Redis value references the internal connection. Keep its value private. Check `/ready` over HTTPS.
6. Copy the assigned HTTPS URL from the web service's Dashboard. It is the effective browser origin through `RENDER_EXTERNAL_URL`. If an override is needed, set `DAILY_BREW_WEB_ORIGIN` to that exact HTTPS origin and redeploy only the approved commit. Keep automatic deploys off and use **Manual Deploy → Deploy a specific commit** for later approved changes. [Default environment variables](https://render.com/docs/environment-variables) · [Key Value networking](https://render.com/docs/key-value)
7. Run the hosted acceptance below with two isolated browser contexts and a small verified Free inference allowance. Record the Render deploy SHA and verified URL here and in the README. Keep staff credentials in the Dashboard or a password manager.

## Acceptance and troubleshooting

Hosted acceptance requires the deployed storefront over HTTPS at desktop and mobile widths, Brew Buddy greeting and identity, direct inference and SSE delivery, catalogue and prices, coffees under ₹200, popularity, recommendation, outlet inventory, context across refresh, chat isolation and Clear Chat, medical safety, RAG storage guidance, staff sign-in and rejection of unauthorized APIs. Verify quota signaling with a low configured limit and a small inference budget. Use mock responses for boundary, correction, concurrency and failure cases in local regression. Restore any temporary quota reductions to the approved settings.

- If the initial request is slow, allow the instance to wake and retry once it is healthy. The web service's liveness probe is `/health`. Use `/ready` to diagnose dependencies.
- If `/ready` reports `access_unavailable`, check the same-region Key Value status and internal connection reference. Redis failures also block protected staff commands.
- If startup reports database initialization failure, check the absolute fixture paths and that UID 10001 can write to the SQLite directory. Rehearse fixes against a disposable database directory to preserve any existing databases.
- If the chatbot reports temporary AI unavailability, check the free plan, model permission, quota or cooldown first. Preserve the demo ceilings, and wait for the advertised retry window before repeating an inference.

Expected hosting cost is **₹0** within the documented allowances and with the Free plans and no payment method verified in the workspace. This deployment is a synthetic demo.
