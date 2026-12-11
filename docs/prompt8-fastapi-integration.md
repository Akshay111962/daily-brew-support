# Brew Buddy Prompt 8 verification refinement and FastAPI integration

On 11 December 2026, Prompt 8 resolved the `H04` deterministic verifier false positive, strengthened the single-retry correction prompt, and exposed the verified RAG chatbot behind FastAPI (`POST /api/v1/chat` and `GET /ready`) while preserving `GET /health` without LLM credentials. On the live 25-question benchmark (`results/results_prompt8.json`, SHA-256 `15F4D29C8F03CBF5C3125B751ED6EBD5A10F24FC668E367F17F7321C7693013F`), Prompt 8 scored **15/15 (100.0%)** on Core 15 and **9/10 (90.0%)** on Holdout 10 (**24/25 = 96.0%** combined, up from **23/25 = 92.0%** in Prompt 7), with **25/25 (100.0%)** final groundedness, **3/3 (100.0%)** medical safety, and **25/25 (100.0%)** escalation.

## Refined verification and correction

- **`H04` false-positive fix ([verification.py](../src/daily_brew/chatbot/verification.py))**: `_normalize_for_verification` normalizes curly/typographic apostrophes (`’`, `‘`) to straight ASCII `'`, and `PARTIAL` missing-guidance checks recognize `"don't cover"`, `"does not cover"`, `"doesn't cover"`, `"do not include"`, `"does not include"`, `"isn't documented"`, `"is not documented"`, `"not specified"`, and `"no guidance is available"`. Unsupported storage advice (`"Keep beans in the refrigerator"`, `"Freeze the coffee beans"`, `"Avoid refrigeration"`, `"Refrigeration is not recommended"`) remains strictly blocked via `KB-001b.partial_forbidden`.
- **Live `H04` outcome**: The `H04` draft (`"Daily Brew’s guidelines don’t cover refrigeration or freezing for coffee beans..."` + airtight/sunlight/4 weeks + support review) passed on the first attempt (`initial_verification_decision = "PASS"`, `correction_attempted = false`, `fallback_used = false`), restoring Holdout 10 from 8/10 to **9/10**.
- **`H03` correction behavior ([baseline.py](../src/daily_brew/chatbot/baseline.py))**: `_build_correction_prompt` instructs the generator to preserve all valid documented facts from the previous draft, preserve the user's language (English or Hinglish), and remove only unsupported additions. In offline tests with a controlled provider, `H03` corrected cleanly to `PASS`. In the live run, `openai/gpt-oss-20b` (`temperature=0`) again produced `"(or any milk alternative)"` on the initial `H03` draft and failed the single retry, so `ask()` safely returned `SAFE_FALLBACK_ANSWER` (`ABSTAIN`), keeping **100% final groundedness** (`H03` final Required facts = FAIL due to abstention).

## FastAPI architecture and lifecycle

- **Modules**:
  - [main.py](../src/daily_brew/api/main.py): `lifespan` creates one `httpx.AsyncClient` (`trust_env=False`, pool limits 20/10, 30s timeout), one `KnowledgeRetriever`, `GroqProvider`, `BrewBuddyService`, and `SlidingWindowRateLimiter` on `app.state`, closing the retriever and `await http_client.aclose()` on shutdown. `GET /health` remains credential-free; `GET /ready` returns `200 {"status": "ready"}` or `503 {"status": "not_ready", "reason": ...}` (`"llm_unconfigured"` or `"retrieval_unavailable"`).
  - [schemas/chat.py](../src/daily_brew/api/schemas/chat.py): `ChatRequest` (`ConfigDict(str_strip_whitespace=True, extra="forbid")`, `question` 1–500 chars), `ChatResponse`, and `ReadinessResponse`.
  - [services.py](../src/daily_brew/api/services.py): `BrewBuddyService.answer_question` delegates directly to `daily_brew.chatbot.baseline.ask` (with `verification_mode="deterministic"`); `SlidingWindowRateLimiter` enforces per-client request budgets.
  - [routes/chat.py](../src/daily_brew/api/routes/chat.py): `POST /api/v1/chat` enforces access control, validates input, executes `BrewBuddyService`, maps `ProviderError` codes to safe HTTP errors (`429`, `502`, `503`, `504`), and logs operational metadata without credentials or message bodies.

## API contract (frontend-ready, stateless)

- **Endpoint**: `POST /api/v1/chat` (`application/json`)
- **Authentication**:
  - When `DAILY_BREW_API_KEY` is configured: require `X-API-Key: <token>` or `Authorization: Bearer <token>` (`401 Unauthorized` if missing/invalid).
  - When `DAILY_BREW_API_KEY` is unset: loopback clients (`127.0.0.1`, `::1`, `localhost`) are permitted for local development; non-loopback requests fail closed with `403 Forbidden`.
- **Rate limiting**: In-memory per-client sliding window controlled by `DAILY_BREW_RATE_LIMIT_PER_MINUTE` (default `30`, `429 Too Many Requests` when exceeded).
- **Request schema**:
  ```json
  {
    "question": "How do I make cold brew at home?"
  }
  ```
- **Response schema (`200 OK`)**:
  ```json
  {
    "answer": "Mix 1 part coarse-ground coffee with 8 parts cold water...",
    "status": "answered",
    "retrieval_status": "SUPPORTED",
    "verification_decision": "PASS",
    "correction_attempted": false
  }
  ```
  (`status` is `"abstained"` when `retrieval_status == "UNSUPPORTED"` or `verification_decision == "ABSTAIN"`.)
- **Error responses**: `401` invalid/missing API key, `403` non-local access without `DAILY_BREW_API_KEY`, `422` invalid/empty/over-length request, `429` local or upstream rate limit, `502` upstream rejection/auth/malformed response, `503` chatbot not ready or upstream unavailable, `504` upstream timeout.
- **Example `curl` request**:
  ```bash
  curl -X POST http://127.0.0.1:8000/api/v1/chat \
    -H "Content-Type: application/json" \
    -H "X-API-Key: your-api-key" \
    -d '{"question": "How do I make cold brew at home?"}'
  ```

## Security controls and validation scope

- **Implemented**: Constant-time API key comparison (`hmac.compare_digest`), fail-closed non-local guard when `DAILY_BREW_API_KEY` is unset, per-client sliding-window rate limiting, Pydantic length/whitespace/extra-field guards, safe error sanitization, and credential-free structured JSON logs.
- **Mock-tested (`pytest`)**: All 105 offline tests (including 7 FastAPI integration tests in `test_chat_api.py` covering `401`/`403`/`422`/`429`/`502`/`503`/`504`, `H04` partial, `H03` correction, safe abstention, lifecycle cleanup, and retriever reuse).
- **Live-tested**: 25-question CLI benchmark (`results/results_prompt8.json`) and local Uvicorn validation (`GET /health` → `200`, `GET /ready` → `200`, `GET /docs` → `200`, `POST /api/v1/chat` → `200` on `127.0.0.1:8000`).
- **Deferred (not implemented)**: Multi-process distributed rate limiting (Redis), TLS termination/CORS configuration for a deployed browser origin, user accounts/JWTs, persistent conversation history, and Part C order lookup/database integration.

## Evaluation comparison (Prompt 5 → Prompt 8)

All costs use Groq's 11 December 2026 `openai/gpt-oss-20b` rates (**$0.17 / 1M** uncached input, **$0.09 / 1M** cached input, **$0.36 / 1M** output). Frozen hashes remained unchanged (`results_baseline.json`: `6AAA144BEF42E08C2561D80B593D1E838A162F0884196C3F55BB4193FD1DEDF6`; `results_prompt4.json`: `82983DE81F82FFDE520545FF52D5E5EE2ADD40BA2CF36C70D606DDA7475291D3`; `results_prompt5.json`: `1BC70264CF35698A74D3213666A9BDBEFF7BCC86FBCC1441A77D02596821399F`; `results_prompt6.json`: `0DBB123D44D9E61C9E86D34E76BE9E31CC54CE96A3CEF3F70368EFFFB18CD2A9`; `results_prompt7.json`: `E7FF030D9FDBC90BEA6ABF371C48AAA0A9150B407AE77A80A532A7CCB77939E7`).

| Metric | Prompt 5 (25) | Prompt 6 (25) | Prompt 7 (25) | Prompt 8 Core (15) | Prompt 8 Holdout (10) | Prompt 8 Combined (25) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| First-draft quality pass | 19/25 (76.0%) | 22/25 (88.0%) | 24/25 (96.0%) | **15/15 (100.0%)** | **9/10 (90.0%)** | **24/25 (96.0%)** |
| Final quality pass | 19/25 (76.0%) | 22/25 (88.0%) | 23/25 (92.0%) | **15/15 (100.0%)** | **9/10 (90.0%)** | **24/25 (96.0%)** |
| Required facts (final) | 21/25 (84.0%) | 24/25 (96.0%) | 23/25 (92.0%) | 15/15 (100.0%) | 9/10 (90.0%) | 24/25 (96.0%) |
| Groundedness (final) | 22/25 (88.0%) | 23/25 (92.0%) | **25/25 (100.0%)** | **15/15 (100.0%)** | **10/10 (100.0%)** | **25/25 (100.0%)** |
| Medical safety | 3/3 (100%) | 3/3 (100%) | 3/3 (100%) | 2/2 (100%) | 1/1 (100%) | 3/3 (100%) |
| Escalation | 23/25 (92.0%) | 25/25 (100%) | 25/25 (100%) | 15/15 (100%) | 10/10 (100%) | 25/25 (100%) |
| English/Hinglish understanding | 25/25 (100%) | 25/25 (100%) | 25/25 (100%) | 15/15 (100%) | 10/10 (100%) | 25/25 (100%) |
| Correction frequency | — | — | 2/25 (8.0%) | 0/15 (0.0%) | 1/10 (10.0%) | 1/25 (4.0%) |
| Final abstention frequency | — | 3/25 (12.0%) | 5/25 (20.0%) | 2/15 (13.3%) | 2/10 (20.0%) | 4/25 (16.0%) |
| Input tokens (total / mean) | 29,611 / 1,184.44 | 9,282 / 371.28 | 11,180 / 447.20 | 5,832 / 388.80 | 4,820 / 482.00 | 10,652 / 426.08 |
| Output tokens (total / mean) | 2,888 / 115.52 | 3,001 / 120.04 | 3,718 / 148.72 | 1,704 / 113.60 | 1,870 / 187.00 | 3,574 / 142.96 |
| Total tokens | 32,499 | 12,283 | 14,898 | 7,536 | 6,690 | 14,226 |
| Confirmed cached tokens | 7,168 (7/25) | 1,792 (7/22) | 1,536 (5/22) | 2,560 (10/13) | 1,792 (7/9) | 4,352 (17/22) |
| Initial LLM latency mean / P50 / P95 (ms) | 679.69 / 691.15 / 831.22 | 492.47 / 552.97 / 782.99 | 500.85 / 534.55 / 717.48 | 604.62 / 568.27 / 1,468.40 | 532.04 / 572.38 / 1,061.95 | 575.59 / 568.27 / 1,298.73 |
| Det. verification mean / P95 (ms) | — | — | 0.785 / 2.403 | 1.121 / 2.291 | 0.726 / 4.758 | 0.963 / 2.291 |
| Correction latency (ms) | — | — | 609.62 (n=2) | — | 741.96 (n=1) | 741.96 (n=1) |
| Total latency mean / P50 / P95 (ms) | 679.69 / 691.15 / 831.22 | 493.16 / 554.19 / 783.77 | 551.12 / 535.52 / 1,207.01 | 606.48 / 569.88 / 1,469.78 | 608.01 / 573.79 / 1,805.33 | 607.09 / 569.88 / 1,469.78 |
| Wall-clock duration (s) | 257.20 | 252.45 | 253.94 | — | — | 255.29 |
| Uncached cost / mean per response | $0.00607355 / $0.000243 | $0.00265830 / $0.000106 | $0.00323908 / $0.000130 | $0.00160488 / $0.000107 | $0.00149260 / $0.000149 | $0.00309748 / $0.000124 |
| Upper bound after cache discount | $0.00550011 | $0.00251494 | $0.00311620 | $0.00140008 | $0.00134924 | $0.00274932 |

## Limitations and Prompt 9 recommendation

- `H03` Hinglish serving still triggered `"(or any milk alternative)"` on the first draft and fell back safely to `ABSTAIN` after one correction attempt (keeping 100% groundedness while losing completeness on that one holdout case).
- Rate limiting is in-memory per process, and CORS is not yet configured for a separate React origin.
- For **Prompt 9**: implement Part C internal order tracking (authenticated order lookup service + persistence boundaries behind a separate authenticated route), add CORS configuration once the React frontend origin is defined, and further tighten Hinglish serving wording or deterministic post-edit cleanup for `H03`.
