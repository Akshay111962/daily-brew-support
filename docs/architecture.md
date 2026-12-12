# Architecture

## Support database recovery

The online backup command pins a SQLite read snapshot and writes a standalone database plus a manifest with its SHA-256 and table counts. Restore validates this pair and creates a new database while the original remains available. Redis security state has an independent lifecycle from SQLite order and draft data. [Recovery runbook](database-backup-recovery.md)

## Browser application

`frontend/src/Website.tsx` composes the storefront, navigation and coffee guides. `Chat.tsx` manages the conversation, readiness, retry and input validation. `Staff.tsx` composes session sign-in, queue, search, alerts and draft editing. They share browser API types, local photography and Tailwind design tokens. FastAPI serves the built entry point at the two known page routes and serves Vite's asset directory separately.

Browser requests use `/api/v1/browser`. The browser and programmatic chat endpoints share the verified chat handler and quota. The browser adapter requires the configured exact origin for unsafe methods and the browser request header. Staff writes also require the session-bound CSRF token. Staff sign-in rotates the opaque session cookie. Redis stores its digest, CSRF token and deadlines. Local development can use the in-memory adapter. Logout revokes the digest. Existing programmatic endpoints retain header authentication.

Shared Redis uses atomic fixed windows with independent quotas for chat, login, browser staff and programmatic staff operations. Production Redis failures deny affected operations and make readiness unavailable. Dashboard results use server-side limits and offsets. SQLite still persists support data and drafts on a local volume. A shared staff credential provides no per-operator identity. [Production controls](production-deployment.md)

Uvicorn serves a single FastAPI ASGI application hosting both the Part B Brew Buddy chatbot (`/health`, `/ready`, `/api/v1/chat`) and the Part C internal support API (`/api/v1/internal/*`). During lifespan startup the application reads logging, API security, support storage, and optional LLM settings, builds one `httpx.AsyncClient` connection pool, one `KnowledgeRetriever` index, one `BrewBuddyService`, a `SlidingWindowRateLimiter`, and initializes `SupportRepository` + `SupportService` on `app.state`, closing the retriever and HTTP client on shutdown. A logging configuration error stops startup; missing/invalid LLM credentials leave the chatbot unready without breaking liveness or internal support endpoints. `GET /health` returns a constant JSON response for process liveness only, while `GET /ready` checks retrieval and LLM readiness separately. `POST /api/v1/chat` enforces API access control (`DAILY_BREW_API_KEY` or loopback-only local access) and delegates to `daily_brew.chatbot.baseline.ask` (with `verification_mode="deterministic"`). The internal endpoints under `/api/v1/internal/*` require a separate `SUPPORT_STAFF_API_KEY` via `X-Support-API-Key` (failing closed with `503` when unconfigured), isolate blocking SQLite I/O via `anyio.to_thread.run_sync`, and keep the order database completely inaccessible to the public LLM.

| Module | Responsibility |
| --- | --- |
| `daily_brew.api.main` | Application lifecycle, `/health` liveness, `/ready` readiness, and router registration |
| `daily_brew.api.routes.chat` | `POST /api/v1/chat` transport, API key/rate-limit dependencies, and safe error mapping |
| `daily_brew.api.routes.internal_support` | Protected `/api/v1/internal/*` staff endpoints and constant-time `X-Support-API-Key` auth |
| `daily_brew.api.schemas.chat` | Pydantic v2 request/response and readiness validation contracts for chat |
| `daily_brew.api.schemas.support` | Pydantic v2 contracts for internal order search, open tickets, drafts, and flags |
| `daily_brew.api.services` | `BrewBuddyService` adapter over `chatbot.baseline.ask` and `SlidingWindowRateLimiter` |
| `daily_brew.support.models` | Typed domain records, status constants, and canonical UTC timestamp helpers |
| `daily_brew.support.repository` | Parameterized SQLite WAL persistence, non-redundant indexes, and query plans |
| `daily_brew.support.replies` | Deterministic, grounded status reply templates (`sent=False`) |
| `daily_brew.support.flags` | Strict 7-day delayed-shipment evaluator (requires `shipped_at`) |
| `daily_brew.support.service` | Internal support orchestration for search, tickets, drafts, and flags |
| `daily_brew.support.import_data` | Validated, single-transaction idempotent CSV-to-SQLite importer |
| `daily_brew.support.cli` | Command-line and interactive support staff walkthrough tool |
| `daily_brew.chatbot.routing` | Deterministic 21-intent English/Hinglish classifier, conservative coffee typo normalization, and social clarifications |
| `daily_brew.chatbot.catalogue` | Grounded KB product catalogue, product list/comparison, honesty-first popularity & preference recommendation builders, and INR budget filtering |
| `daily_brew.chatbot.context` | Bounded `ChatHistoryTurn` validation, allowlisted follow-up resolution, and stateless preference/task state reconstruction |
| `daily_brew.chatbot.retrieval` | Atomic chunk validation, FTS5/BM25 (with non-medical `KB-003a` guard), normalization, RRF, product overviews, and CRAG-inspired gating |
| `daily_brew.chatbot.verification` | Evidence-contract & catalogue-policy verification (`PASS`, `REVISE`, `ABSTAIN`) and optional LLM verifier |
| `daily_brew.chatbot.response_repair` | Deterministic, evidence-bound serving repair for unsupported additions on `KB-009a`/`KB-010a` |
| `daily_brew.chatbot.baseline` | Intent-routed RAG + catalogue + context + verification orchestration and CLI benchmark runner |
| `daily_brew.core.config` | Immutable settings (`Settings`, `LLMSettings`, `APISettings`, `SupportSettings`) across env, `.env`, and defaults |
| `daily_brew.core.logging` | JSON formatting and application-scoped stderr handler |
| `tests/unit` | Configuration precedence, retrieval metrics, verification contracts, and Part C domain tests |
| `tests/integration` | HTTP contract (`/health`, `/ready`, `/api/v1/chat`, `/api/v1/internal/*`), lifecycle, and CSV/CLI |

## Boundaries and future work

### Implemented chatbot baseline (Part B)

From the repository root, the command-line entry point selects the live Groq adapter or the explicit offline fixture. Before retrieval, `chatbot.routing.classify_intent`, `chatbot.context.extract_conversation_context`, and `chatbot.context.resolve_with_context` handle conversational greetings, generic clarification, INR budget/catalogue lookups (`chatbot.catalogue`), and follow-up product references using allowlisted identifiers without exposing raw prior text as system instructions. For domain RAG intents, `chatbot.retrieval.KnowledgeRetriever` validates `kb/retrieval_metadata.json` against `kb/entries.json` (19 parent-verified chunks), builds a reusable in-memory SQLite FTS5 index (with a stdlib Okapi BM25 fallback), normalizes English/Hinglish queries, applies entity/intent metadata filters, fuses rankings with RRF (`k=60`), and gates output via a CRAG-inspired evaluator (`SUPPORTED`, `PARTIAL`, `UNSUPPORTED`). `chatbot.baseline.ask` abstains immediately on `UNSUPPORTED` queries or builds a grounded prompt with only the retrieved evidence and invokes the async provider protocol (`generate` for plain customer text, and optionally `generate_structured` with strict JSON Schema for `--verification llm`). `chatbot.verification` validates draft answers against deterministic evidence contracts (`PASS`, `REVISE`, `ABSTAIN`) independent of retrieval and provider transport, triggering deterministic serving repair (`response_repair`) when applicable or at most one targeted LLM correction pass and falling back safely on persistent failure. The adapter sends the model ID and separate system/user messages to a fixed HTTPS endpoint, validates response content and token counts, and maps failures to safe error codes. The total request deadline per call is 30 seconds with zero automatic retries.

The evaluator runs cleanly with one reusable HTTP client, measures each call with a monotonic clock and atomically replaces the completed report. The rubric stays outside the prompt.

### Implemented internal order support (Part C)

`daily_brew.support` owns internal order search, open-ticket aggregation, grounded reply-draft persistence, and operational flags over SQLite (`data/support.sqlite3`, imported from synthetic `data/orders.csv` and `data/tickets.csv`). `POST /api/v1/internal/orders/search`, `GET /api/v1/internal/tickets/open`, `GET /api/v1/internal/flags`, and `PUT /api/v1/internal/tickets/{ticket_id}/draft` enforce dedicated `SUPPORT_STAFF_API_KEY` authentication (`X-Support-API-Key`). Brew Buddy's public `/api/v1/chat` path has no access to internal order repositories.

### Future frontend, messaging, and horizontal scaling

- Wait for the React design reference before adding a frontend or configuring origin-specific CORS.
- Any future customer-facing order lookup must verify customer ownership before querying `SupportService`.
- Move from WAL SQLite to PostgreSQL if deploying across multiple worker containers or high concurrent write volume, and keep outbound messaging (`email`/`WhatsApp`) or refund actions behind explicit human-staff confirmation.
