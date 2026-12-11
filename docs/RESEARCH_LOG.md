# Engineering research

## Prompt 12 production readiness — 12 December 2026

- FastAPI lifespan owns connection pools. Uvicorn processes have independent memory, so sessions and quotas need a shared service. A separate liveness probe avoids restarting healthy processes during dependency failures. The production image builds Vite assets once and runs a non-root Python process with exec-form startup. [FastAPI deployment](https://fastapi.tiangolo.com/deployment/concepts/) · [Container guidance](https://fastapi.tiangolo.com/deployment/docker/) · [Vite builds](https://vite.dev/guide/build)
- Redis keeps short-lived authentication state independent of SQLite and supports atomic operations. SQLite sessions would add write traffic from idle refreshes and would share the same-host constraint. Signed client-side sessions would need a separate revocation mechanism to invalidate a replayed cookie promptly. Store a SHA-256 verifier for the opaque random token and its independent synchronizer token. Strict SameSite fits same-origin staff workflows. Exact Origin and the synchronizer token protect unsafe methods. [OWASP sessions](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) · [OWASP CSRF](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- Choose a fixed window anchored to the first request because the primary requirements are shared spend and operation caps with constant state per bucket. A sliding window smooths window boundaries but stores additional counters or timestamps. A token bucket can smooth sustained traffic at higher implementation cost. A Redis Lua script sets expiry and increments atomically. Fixed windows permit boundary bursts. Quotas are deployment-wide and ignore client-supplied forwarding headers. [Redis rate limiter](https://redis.io/docs/latest/develop/use-cases/rate-limiter/) · [Redis INCR](https://redis.io/docs/latest/commands/incr/)
- Use Chromium browser tests at 390, 768 and 1440 CSS pixels with mock APIs for reproducibility and a separate loopback integration for real cookies and Redis. Run live provider validation separately with three synthetic questions. JSON logging correlates route templates with provider counters. SQLite WAL is appropriate on local storage and imposes same-host and single-writer limits. [Playwright setup](https://playwright.dev/docs/intro) · [Test server](https://playwright.dev/docs/test-webserver) · [Python logging](https://docs.python.org/3/library/logging.html) · [SQLite WAL](https://sqlite.org/wal.html)

## Prompt 11 frontend — 12 December 2026

The reference HTML and React sample use warm tinted photography, large editorial type, a marquee, section links and scrapbook-inspired cards. Daily Brew adopts that vocabulary with original layouts, product copy from its KB and original generated photography. The reference checkout contained third-party media links and no root license file for its own media, so no reference media was reused.

Original photography uses the built-in image generator. The production JPEGs are in [frontend/src/media](../frontend/src/media).

- Hero prompt. “Photorealistic editorial specialty coffee website hero, wide landscape. An amber iced cold brew in a short elegant rippled glass, large clear ice, a plain dark glass bottle and a few coffee beans, arranged on weathered walnut on the RIGHT half. Warm directional amber window light, deep espresso shadows, tactile film grain, rich cream highlights. LEFT half dark and calm for website text. Authentic food photography, no writing, no logos, no graphic design.”
- Story and guide prompt. “A single wide editorial coffee photography diptych divided exactly at the vertical middle, each half composed as a standalone image: left half close-up hands slowly pouring hot water from matte copper kettle into a hand-thrown cream ceramic coffee dripper in afternoon café window light; right half top down dark roasted coffee beans in a rustic canvas scoop and ceramic cup on parchment. Moody espresso color with warm amber, film grain, analog photography, no type or branding.”

React 19 with strict TypeScript 5.9 gives reusable UI components and explicit API contracts. Vite 7 and Tailwind CSS 4 match the reference toolchain and support the installed Node 24. Vite's proxy provides one browser origin in development, and FastAPI serves the production assets. A separate SSR deployment would add infrastructure, while manual DOM templating would duplicate interaction state across the chat and dashboard. [React](https://react.dev/learn) · [TypeScript strict](https://www.typescriptlang.org/tsconfig/strict.html) · [Vite proxy](https://vite.dev/config/server-options.html#server-proxy) · [Tailwind Vite](https://tailwindcss.com/docs/installation/using-vite) · [FastAPI static files](https://fastapi.tiangolo.com/tutorial/static-files/)

The staff browser uses a server-side opaque session with cookie flags and exact-origin checks. Keeping the reusable credential in browser storage would expose it to frontend scripts. Existing machine clients continue using the protected API. Process-local sessions fit a single worker and avoid adding infrastructure. [MDN cookie attributes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)

## SQLite indexing, WAL concurrency, and FastAPI internal security — 12 December 2026

Researched official FastAPI, Python `sqlite3`, and SQLite documentation before designing Part C (internal order tracking, ticket management, and 100k-row scalability):

- **Sources**: [FastAPI dependencies](https://fastapi.tiangolo.com/tutorial/dependencies/), [FastAPI security reference](https://fastapi.tiangolo.com/reference/security/), [SQLite query planner](https://www.sqlite.org/queryplanner.html), [EXPLAIN QUERY PLAN](https://www.sqlite.org/eqp.html), [SQLite WAL mode](https://www.sqlite.org/wal.html), [Python 3 sqlite3 docs](https://docs.python.org/3/library/sqlite3.html).
- **Runtime environment observed**: Python 3.13.5 ships SQLite `3.49.1` with `sqlite3.threadsafety == 3`.
- **Persistence alternatives compared**:
  - *A. CSV-only scan on every request*: Zero setup cost, but O(N) linear scan degrades at 100,000 orders, lacks transactional draft writes/updates, and forces full file rewrites to persist reply drafts. Rejected for production/100k scale.
  - *B. Local SQLite (`sqlite3`) with B-tree composite indexes + WAL mode (selected)*: Standard-library only (zero new dependencies), supports `PRIMARY KEY` uniqueness, foreign keys (`PRAGMA foreign_keys = ON`), single-transaction CSV import, and microsecond-to-sub-millisecond indexed lookups (`O(log N)`) at both ~1,000 and 100,000 rows.
  - *C. External PostgreSQL*: Essential when scaling to multi-instance horizontal web deployments, high concurrent write throughput, or strict network-isolated DB tiers, but over-engineered for a single-host internal support tool with ~1,000–100,000 rows. Documented as the future production migration path when concurrent multi-writer load or external hosting justifies it.
- **SQLite connection, WAL, and index choices**:
  - Because FastAPI runs sync handlers/blocking I/O in AnyIO worker threads and Python `with sqlite3.connect(...) as conn:` only manages transactions (not closing the connection), `SupportRepository` opens a short-lived connection per operation (`contextlib.closing`, `PRAGMA foreign_keys = ON`, `PRAGMA busy_timeout = 5000`), initializes WAL mode (`PRAGMA journal_mode = WAL`) on file-backed DB creation, and uses `anyio.to_thread.run_sync` when invoked from async FastAPI routes.
  - **Avoiding redundant indexes**: SQLite automatically creates unique B-tree indexes for `TEXT PRIMARY KEY` (`orders.order_id`, `tickets.ticket_id`), and composite leftmost prefixes cover leading-column lookups. Therefore `idx_orders_awb ON orders(awb)` (`WHERE awb IS NOT NULL`), `idx_orders_customer_created ON orders(customer_phone, created_at DESC, order_id DESC)`, `idx_orders_status_shipped ON orders(status, shipped_at)`, `idx_tickets_customer_status_created ON tickets(customer_phone, status, created_at DESC)`, and `idx_tickets_status_created ON tickets(status, created_at DESC, ticket_id DESC)` provide full coverage without duplicate single-column indexes or temporary `ORDER BY` B-tree sorts.
- **Staff endpoint authentication & privacy**: Use FastAPI `APIKeyHeader(name="X-Support-API-Key", auto_error=False)` with `Security(...)`, `hmac.compare_digest` against dedicated `SUPPORT_STAFF_API_KEY`, and fail closed (`503` if staff auth is unconfigured; `401` if missing/invalid), completely separate from public `DAILY_BREW_API_KEY` and never connected to Brew Buddy's LLM path.

## Deterministic serving repair and Hinglish completeness — 11 December 2026

Reviewed official Groq, OpenAI, and code-mixed RAG verification practices to fix `H03` (Hinglish Original cold brew serving) without adding LLM calls or weakening verification:

- **Sources**: [Groq prompting](https://console.groq.com/docs/prompting), [Groq reasoning](https://console.groq.com/docs/reasoning), [Groq GPT-OSS 20B model card](https://console.groq.com/docs/model/openai/gpt-oss-20b), [OpenAI evaluation best practices](https://developers.openai.com/api/docs/guides/evaluation-best-practices), [OpenAI graders guide](https://developers.openai.com/api/docs/guides/graders).
- **Root cause & alternatives compared**:
  - *A. More restrictive system instructions*: Already tested in Prompts 7–8; `openai/gpt-oss-20b` (`temperature=0`) still generated `"(or any milk alternative)"` on code-mixed Hinglish serving (`H03`).
  - *B. Improved LLM correction prompts*: Prompt 8 added explicit revision rules, yet the single retry failed verification again (`741.96 ms`, `1,080` extra tokens) and fell back to generic `ABSTAIN`, preserving groundedness while losing serving completeness.
  - *C. Deterministic evidence-grounded serving repair (selected)*: Mirrors OpenAI's deterministic grader separation—when deterministic verification flags `UNSUPPORTED_CLAIM` on a serving query backed by verified `KB-009a` and `KB-010a` evidence, compose a grounded English or Hinglish response strictly from those chunk facts and re-run `verify_answer(...)` before returning. Takes sub-millisecond time and **0 extra LLM calls**; falls back to the single LLM correction attempt if evidence is incomplete or repair fails verification.
  - *D. Global template rendering*: Rejected to preserve natural LLM RAG responses across all non-failing topics.
- **Proven vs experimental**: Deterministic verification and serving repair are 100% deterministic given verified chunks; code-mixed Hinglish detection relies on curated Romanized Hindi markers without external translation APIs.

## FastAPI chatbot lifecycle, validation, and security — 11 December 2026

Reviewed official documentation for FastAPI lifespan, dependencies, error handling, Pydantic v2 model configuration, and HTTPX async client pooling before integrating Brew Buddy into the HTTP API:

- **Sources**: [FastAPI lifespan events](https://fastapi.tiangolo.com/advanced/events/), [FastAPI dependencies](https://fastapi.tiangolo.com/tutorial/dependencies/), [FastAPI error handling](https://fastapi.tiangolo.com/tutorial/handling-errors/), [Pydantic v2 models](https://docs.pydantic.dev/latest/concepts/models/), [HTTPX async client](https://www.python-httpx.org/async/).
- **Findings and architecture choices**:
  - **Shared lifespan resources (`app.state`)**: FastAPI recommends initializing long-lived resources in an `asynccontextmanager` `lifespan` and closing them in `finally`. Storing one `httpx.AsyncClient` (with explicit connection pool limits), one `KnowledgeRetriever`, and one `BrewBuddyService` on `app.state` avoids rebuilding the FTS5 index or opening new TCP sockets per request.
  - **Liveness vs readiness separation**: Keep `GET /health` credential-free so process liveness does not depend on Groq configuration, and add `GET /ready` to report whether retrieval and `LLMSettings` are ready (`200` vs `503`) without exposing configuration secrets.
  - **Pydantic v2 strict input validation**: Use `ConfigDict(str_strip_whitespace=True, extra="forbid")` with `min_length=1, max_length=500` on `ChatRequest.question` so empty, whitespace-only, over-length, and malformed payloads fail deterministically at the FastAPI boundary (`422`).
  - **Safe error mapping and access control**: Map `ProviderError` codes (`timeout`, `rate_limited`, `authentication_error`, `provider_unavailable`, etc.) to `HTTPException` (`504`, `429`, `502`, `503`) with fixed safe detail messages. Guard `POST /api/v1/chat` with optional `DAILY_BREW_API_KEY` (`hmac.compare_digest` on `X-API-Key` or `Authorization: Bearer`), fail-closed `403` for non-loopback requests when unconfigured, and an in-memory per-client sliding-window rate limiter (`429`).
- **Rejected alternatives**:
  - *Per-request `AsyncClient` or `KnowledgeRetriever`*: adds TCP/TLS handshake latency and repeated index construction on every call.
  - *Database-backed sessions or Redis rate limiting*: unnecessary infrastructure for a stateless single-process local/demo API.
  - *Exposing an unauthenticated public LLM endpoint*: unsafe because `GroqProvider` invokes a metered external API.

## Evidence-based answer verification and structured judging — 11 December 2026

Reviewed Self-RAG, CRAG, Groq structured outputs, and evaluation literature before adding post-generation answer verification to Brew Buddy:

- **Sources**: [Self-RAG (arXiv:2310.11511)](https://arxiv.org/abs/2310.11511), [CRAG (arXiv:2401.15884)](https://arxiv.org/abs/2401.15884), [Groq structured outputs](https://console.groq.com/docs/structured-outputs), [OpenAI evaluation best practices](https://developers.openai.com/api/docs/guides/evaluation-best-practices).
- **Groq `openai/gpt-oss-20b` structured output verification**: Confirmed via Groq's structured-outputs documentation that `openai/gpt-oss-20b` supports `response_format: {"type": "json_schema", "json_schema": {"name": ..., "strict": true, "schema": ...}}` using constrained decoding (requiring `"additionalProperties": false` and all properties in `"required"`). Customer-facing replies remain plain text; strict JSON Schema is restricted to the optional internal LLM verifier.
- **Architectural distinctions**:
  - **Deterministic verification (default)**: Evaluates generated answers against evidence-linked contracts (`chunk_id`, `product`, `intent`, required facts, forbidden unsupported claims, partial-evidence abstention, medical safety, and escalation rules) in sub-millisecond time with zero extra LLM tokens or confirmation bias.
  - **Optional LLM-based verification (`llm` mode)**: Uses a second `openai/gpt-oss-20b` call with strict JSON Schema to compare the answer against retrieved evidence. Structured output guarantees schema validity only—not factual correctness—and shares generator blind spots or confirmation bias, so deterministic checks remain authoritative.
  - **Full Self-RAG (not implemented)**: Full Self-RAG trains a single model on special reflection tokens (`[Retrieve]`, `[IsRelevant]`, `[IsSupported]`, `[IsUseful]`) using token logprobs; prompting or adding a second LLM verifier call is an external verification approximation, not full Self-RAG.
- **Decisions and rejected alternatives**:
  - *Selected*: Authoritative deterministic contracts (`PASS` / `REVISE` / `ABSTAIN`) with at most one targeted correction regeneration and safe fallback/abstention on persistent failure, plus an opt-in structured LLM verifier and a 6-case experiment against saved Prompt 6 drafts.
  - *Rejected*: Replacing plain-text customer answers with JSON, running unguarded multi-turn correction loops (latency/cost risk), or relying solely on an LLM judge without deterministic rules.

## Grounded RAG retrieval, hybrid ranking, and corrective gating — 11 December 2026

Evaluated sparse retrieval, rank fusion, corrective retrieval, and self-reflection literature before replacing Brew Buddy's full-KB prompt with a retrieval pipeline:

- **Sources**: [SQLite FTS5](https://www.sqlite.org/fts5.html), [Reciprocal Rank Fusion (Cormack et al., 2009)](https://research.google/pubs/reciprocal-rank-fusion-outperforms-condorcet-and-individual-rank-learning-methods/), [CRAG paper (arXiv:2401.15884)](https://arxiv.org/abs/2401.15884), [CRAG in Findings of AACL 2026](https://aclanthology.org/2026.findings-aacl.151/), [Self-RAG paper (arXiv:2310.11511)](https://arxiv.org/abs/2310.11511).
- **Runtime verification**: Verified Python 3.13's bundled SQLite `3.49.1` supports `FTS5` with `porter unicode61` tokenization and `bm25()` scoring. Also implemented an identical-interface standard-library Okapi BM25 fallback (`k1=1.5`, `b=0.75`) so retrieval works without FTS5 and can be tested deterministically.
- **Findings and architecture choices**:
  - **SQLite FTS5 + BM25 + atomic chunks**: FTS5 (`porter unicode61`) handles English stemming and fast in-memory lexical scoring with zero extra dependencies. Splitting multi-fact entries (`KB-001`, `KB-004`, `KB-005`) into 19 verbatim, parent-validated chunks prevents cross-product leakage (e.g., coffee beans vs cold brew bottle storage or instant coffee moisture).
  - **Hybrid RRF ($k=60$) + metadata filtering**: Combining original-query BM25, Hinglish-normalized BM25, and structured entity/intent ranking via $\text{RRF}(d) = \sum 1/(60 + \text{rank}(d))$ avoids brittle score scaling across rankers while product-scope metadata filters block unrelated product entries.
  - **CRAG-inspired retrieval evaluator**: Adapts CRAG's three-way gating (`Correct` / `Ambiguous` / `Incorrect` → `SUPPORTED` / `PARTIAL` / `UNSUPPORTED`) to a closed-world support KB: a weak first pass triggers one controlled alias-expanded corrective retry; `PARTIAL` passes documented facts plus explicit missing-detail boundaries; `UNSUPPORTED` abstains deterministically with a support offer instead of using external web search (which would invent Daily Brew policies).
  - **Self-RAG (roadmap only)**: Full Self-RAG relies on model-trained reflection tokens (`Retrieve`, `IsRelevant`, `IsSupported`, `IsUseful`) not trained into `openai/gpt-oss-20b`; documented a future deterministic-vs-LLM post-generation verification roadmap without claiming full Self-RAG parity.
- **Rejected alternatives**:
  - *External vector database or dense embedding service*: unnecessary operational complexity and latency/cost overhead for 16 KB entries (19 atomic chunks).
  - *LLM-based query rewriting on every turn*: adds an extra Groq round-trip per question; deterministic English/Hinglish normalization is sub-millisecond and auditable.
  - *Web search fallback for CRAG `UNSUPPORTED`*: violates closed-world grounding for Daily Brew product and order policies.

## Prompt compression and holdout evaluation — 11 December 2026

Reviewed current official Groq and OpenAI guidance before tightening Brew Buddy's instructions and adding an unseen holdout benchmark:

- **Sources**: [Groq prompting](https://console.groq.com/docs/prompting), [Groq reasoning](https://console.groq.com/docs/reasoning), [Groq GPT-OSS 20B model card](https://console.groq.com/docs/model/openai/gpt-oss-20b), [Groq structured outputs](https://console.groq.com/docs/structured-outputs), [OpenAI evaluation best practices](https://developers.openai.com/api/docs/guides/evaluation-best-practices).
- **Pricing verification**: Checked Groq's official `openai/gpt-oss-20b` model card and catalog on 11 December 2026. Current published list rates remain **$0.17** per 1M uncached input tokens, **$0.09** per 1M cached input tokens, and **$0.36** per 1M output tokens (131,072 context window; 65,536 max completion tokens). Actual billing depends on account plan and provider-side cache hits, which are only partially reported (`prompt_tokens_details.cached_tokens`).
- **Findings**:
  - Groq recommends concise system prompts that lead with hard constraints, keep static instruction/KB prefixes stable for prefix caching, and avoid verbose repetition.
  - Groq's reasoning documentation keeps `include_reasoning: false` as a separate API parameter so prompt changes remain isolated from reasoning-effort settings.
  - Groq's structured-outputs (`response_format: {"type": "json_schema", "strict": true}`) constrains JSON schemas via constrained decoding; it is suited to future typed integrations rather than changing Brew Buddy's plain-text support chat baseline, and would confound a prompt-only comparison.
  - OpenAI's evaluation best practices warn against tuning solely on a small static dataset and recommend pairing frozen regression cases with unseen holdout inputs (including adversarial and paraphrase cases) graded by humans or human-calibrated rubrics.
- **Decisions and rejected alternatives**:
  - *Selected*: Compress `INSTRUCTIONS` in `src/daily_brew/chatbot/baseline.py` by removing redundant phrasing while adding an explicit guard against undocumented serving options/flavorings (targeting Q06 and H03) and partial missing-detail abstention (targeting H04). Add a 10-question unseen holdout set (`eval/holdout_questions.txt` / `eval/holdout_expected.md`) and a combined 25-question dataset (`eval/questions_prompt5.txt`) via `--dataset` under `eval/`, while blocking overwrites of frozen baseline/Prompt 4 outputs.
  - *Rejected*: Switching to `json_schema` structured outputs (changes response contract and confounds prompt-only comparison), adding few-shot examples (increases input tokens and risks teaching answers), or using an LLM judge as final grading authority (introduces unvalidated grading drift).

## Grounded support answers — 11 December 2026

Reviewed official guidance for Groq `openai/gpt-oss-20b` prompting, knowledge grounding, instruction hierarchy, context delimitation, and evaluation before revising Brew Buddy's instructions.

- **Sources**: [Groq prompting](https://console.groq.com/docs/prompting), [Groq reasoning](https://console.groq.com/docs/reasoning), [OpenAI prompt engineering](https://developers.openai.com/api/docs/guides/prompt-engineering), [OpenAI evaluation best practices](https://developers.openai.com/api/docs/guides/evaluation-best-practices), [GPT-OSS model card](https://openai.com/index/gpt-oss-model-card/).
- **Findings**:
  - Groq's prompting guidance recommends leading with clear task rules, keeping system prompts concise, separating reference context from instructions with explicit delimiters, and putting static prefixes first for prompt caching.
  - Groq's reasoning docs specify that GPT-OSS reasoning controls (`reasoning_effort`, `include_reasoning`, `reasoning_format`) are request parameters; keeping `include_reasoning: false` isolates prompt changes from sampling/reasoning parameter drift.
  - OpenAI's GPT-OSS model card describes `openai/gpt-oss-20b` as a 21B total / 3.6B active MoE reasoning model supporting instruction hierarchy and 128k context, but model-card benchmarks do not establish adherence to Daily Brew's KB-only policy.
  - OpenAI's prompt engineering and evaluation guides recommend enforcing developer/system authority over user text, explicitly instructing models to treat supplied reference blocks as the sole source of facts and abstain when missing, and evaluating prompt revisions against a frozen rubric while tracking per-case regressions.
- **Techniques selected**: Keep the existing `system`/`user` message roles and `Knowledge base` delimiter unchanged; organize `INSTRUCTIONS` in `src/daily_brew/chatbot/baseline.py` into concise sections (grounding, medical safety, support/complaints, style) that point to `KB-003` and the matching KB entry's required details/options without duplicating business facts; add `--output` under `results/` with atomic writes to isolate candidate results from `results/results_baseline.json`.
- **Rejected alternatives**:
  - *Few-shot Q&A examples*: increases per-request input tokens and risks overfitting to the 15 evaluation questions.
  - *Hardcoding KB facts into `INSTRUCTIONS`*: duplicates business policy (e.g., `KB-003`, `KB-014`) outside `kb/entries.json` and creates drift risk.
  - *RAG / vector retrieval or model/parameter changes*: alters which facts are visible and confounds measurement of prompt-only improvements.
  - *LLM-as-a-judge scoring*: introduces a second model's variability instead of preserving direct comparison against `eval/expected.md`.

## Live baseline measurement — 11 December 2026

Groq's current production catalog lists `openai/gpt-oss-20b` with a 131,072-token context window and 65,536 maximum output tokens. The current model card quotes USD per million tokens of $0.17 for uncached input, $0.09 for cached input and $0.36 for output. The benchmark retains its own 2,048 completion-token cap. [Model card](https://console.groq.com/docs/model/openai/gpt-oss-20b?ref=benchmark) · [Production catalog](https://console.groq.com/docs/models)

Groq can reuse computation for an exact prompt prefix. Matching text is eligible but a hit is best-effort. Cached data expires after two hours of inactivity. Every baseline request still transmits the full system prompt and knowledge base. Read total input from `usage.prompt_tokens`, generated tokens from `completion_tokens`, overall usage from `total_tokens`, and the cached subset of input from `prompt_tokens_details.cached_tokens`. An absent cache counter leaves caching unknown. [Prompt caching and usage example](https://console.groq.com/docs/prompt-caching) · [Chat API](https://console.groq.com/docs/api-reference)

Rate limits depend on the organization, model and tier. Request and token limits can both apply. HTTP 429 indicates throttling. Groq deducts cached tokens from rate-limit accounting after processing. This single-run protocol spaces requests by 10 seconds and records failures without retries. [Rate limits](https://console.groq.com/docs/rate-limits) · [Error codes](https://console.groq.com/docs/errors)

Manual rubric review allows equivalent English and Hinglish phrasing and distinguishes missing required facts from invented claims. Exact-string scoring would penalize paraphrases; a model judge would introduce another model and its grading variability. Use client-observed latency across all attempts, nearest-rank P95 and separate elapsed benchmark time. Provider counters take precedence over local tokenizer estimates. Use token-weighted cache share for cost analysis and positive-cache requests divided by requests with known counters for observed request hit rate.

## Brew Buddy provider selection — 11 December 2026

Standard paid text prices below are USD per million uncached input and output tokens. Quotas vary by account and model. Each provider offers an asynchronous Python client, usage metadata, documented errors and model-dependent structured output. Python 3.13 is within the SDKs' supported interpreter ranges. Only the chosen HTTP adapter was exercised on this interpreter.

| Provider and candidate | Input / output | Client, usage and operational trade-offs |
| --- | --- | --- |
| Google Gemini 3.1 Flash-Lite | $0.25 / $1.50 | The Gen AI SDK exposes an async client, usage metadata and response schemas. Flash-Lite targets high-volume workloads. Account tiers govern request and token limits. [Pricing](https://ai.google.dev/gemini-api/docs/pricing#gemini-3.1-flash-lite), [SDK](https://github.com/googleapis/python-genai), [limits](https://ai.google.dev/gemini-api/docs/rate-limits) |
| OpenAI GPT-5 nano | $0.05 / $0.40 | AsyncOpenAI offers typed responses, usage, schema-constrained output and configurable timeouts/retries. Low input cost favors long prompts. Reasoning tokens and tier limits affect completion time and cost. [Model and rates](https://developers.openai.com/api/docs/models/gpt-5-nano), [SDK](https://github.com/openai/openai-python) |
| Anthropic Claude Haiku 4.5 | $1 / $5 | AsyncAnthropic exposes input/output counters, typed errors and timeout/retry controls. Haiku targets latency-sensitive work. Organization and model limits apply. Higher prices for this small corpus. [Pricing](https://platform.claude.com/docs/en/about-claude/pricing), [SDK](https://github.com/anthropics/anthropic-sdk-python), [structured output](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) |
| Groq GPT OSS 20B | $0.17 / $0.36 | Production model with prompt, completion and total counters, strict structured-output support and published generation speed of 1,000 tokens/s. Catalog developer limits are 1,000 RPM and 250,000 TPM. Check account limits at run time. [Models and rates](https://console.groq.com/docs/models), [limits](https://console.groq.com/docs/rate-limits), [structured outputs](https://console.groq.com/docs/structured-outputs) |

Selected **Groq `openai/gpt-oss-20b`** for its production availability, low output price, documented usage accounting and suitability for short interactive answers. Whether it reliably follows the medical, escalation and Hinglish requirements needs live review. No comparable end-to-end latency or availability measurements were collected for the four providers. Network delay, queueing, prompt size and output length all affect latency. Account-specific 429s and transient failures are recorded separately from answer quality.

The official Groq Python SDK offers AsyncGroq, typed responses, configurable timeouts and automatic retries. This one-operation integration uses the documented HTTPS endpoint with the already locked HTTPX and Pydantic packages. A typed response boundary and zero retries keep request counts auditable. A future SDK adapter can implement the same provider protocol. The application structures telemetry locally and asks the model for plain answer text. [SDK](https://github.com/groq/groq-python), [chat API](https://console.groq.com/docs/api-reference), [GPT-OSS parameters](https://console.groq.com/docs/reasoning)

The 2026 deprecation of Groq's general developer access to Llama 3.1 8B rules out an older low-cost candidate. Recheck the catalog before future comparisons and version the benchmark separately if the provider retires the selected model. [Deprecations](https://console.groq.com/docs/deprecations)

## Foundation

Reviewed 11 December 2026. Decisions apply to the Windows take-home environment. The implementation uses released features and leaves preview modes disabled.

| Question | Selection and trade-off | Official source |
| --- | --- | --- |
| Python compatibility | Keep installed CPython 3.13.5. The 3.13 series has a published support lifecycle. Restrict the initial dependency resolution to 3.13.x. Widen the range after running the suite on a later minor. | [CPython version status](https://devguide.python.org/versions/) |
| Project and lock | Use standard project metadata and a development dependency group in pyproject.toml. Commit uv.lock for transitive versions and artifact hashes. Locked sync detects stale metadata. uv adds one developer tool and needs package index access for an uncached setup. | [uv project workflow](https://docs.astral.sh/uv/guides/projects/) |
| pip or Poetry | pip with pinned, hashed requirements can reproduce installs but needs a separate lock maintenance workflow. Poetry also manages environments and lockfiles. Choose uv for its integrated lock and sync commands. Bootstrap it with pip in an isolated tools environment when unavailable on PATH. A future move to Poetry would require generating and verifying a replacement lock. | [pip repeatable installs](https://pip.pypa.io/en/stable/topics/repeatable-installs/), [Poetry workflow](https://python-poetry.org/docs/basic-usage/) |
| API and concurrency | FastAPI provides typed routing and generated OpenAPI on ASGI. Bare Starlette would require more explicit schema work. The async liveness route performs constant in-memory work. Blocking SDK calls in future routes need a synchronous boundary or a thread pool. | [FastAPI](https://fastapi.tiangolo.com/), [concurrency](https://fastapi.tiangolo.com/async/) |
| Tests | Choose pytest for plain assertions, fixtures and environment isolation. unittest is built in but would require more setup for these tests. The first run passed with a Starlette warning about TestClient's HTTPX adapter. Use AnyIO and HTTPX ASGITransport with an explicit lifespan context so startup and shutdown run during the test. | [pytest](https://docs.pytest.org/en/stable/), [FastAPI async tests](https://fastapi.tiangolo.com/advanced/async-tests/) |
| Code quality | Ruff handles formatting, import sorting and selected lint rules from one configuration. Black plus separate lint/import tools would add dependencies. Static rules complement behavioral tests. Keep preview rules off and review formatter diffs on upgrades. | [Ruff](https://docs.astral.sh/ruff/) |
