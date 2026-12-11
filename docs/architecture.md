# Architecture

Uvicorn serves a single FastAPI ASGI application. During lifespan startup the application reads logging, API security, and optional LLM settings, builds one `httpx.AsyncClient` connection pool, one `KnowledgeRetriever` index, one `BrewBuddyService`, and a per-client `SlidingWindowRateLimiter` on `app.state`, closing the retriever and HTTP client on shutdown. A logging configuration error stops startup; missing/invalid LLM credentials leave the chatbot unready without breaking liveness. `GET /health` returns a constant JSON response for process liveness only, while `GET /ready` checks retrieval and LLM readiness separately. `POST /api/v1/chat` enforces API access control (`DAILY_BREW_API_KEY` or loopback-only local access), validates `ChatRequest`, delegates to `BrewBuddyService` (which invokes `daily_brew.chatbot.baseline.ask` with `verification_mode="deterministic"`), and maps upstream errors to sanitized HTTP status codes.

| Module | Responsibility |
| --- | --- |
| `daily_brew.api.main` | Application lifecycle, `/health` liveness, `/ready` readiness, and router registration |
| `daily_brew.api.routes.chat` | `POST /api/v1/chat` transport, API key/rate-limit dependencies, and safe error mapping |
| `daily_brew.api.schemas.chat` | Pydantic v2 request/response and readiness validation contracts |
| `daily_brew.api.services` | `BrewBuddyService` adapter over `chatbot.baseline.ask` and `SlidingWindowRateLimiter` |
| `daily_brew.chatbot.retrieval` | Atomic chunk validation, FTS5/BM25, normalization, RRF, and CRAG-inspired gating |
| `daily_brew.chatbot.verification` | Evidence-contract verification (`PASS`, `REVISE`, `ABSTAIN`) and optional LLM verifier |
| `daily_brew.chatbot.response_repair` | Deterministic, evidence-bound serving repair for unsupported additions on `KB-009a`/`KB-010a` |
| `daily_brew.chatbot.baseline` | RAG + verification + deterministic repair orchestration, single-pass correction, and CLI runner |
| `daily_brew.core.config` | Immutable settings (`Settings`, `LLMSettings`, `APISettings`) across env, `.env`, and defaults |
| `daily_brew.core.logging` | JSON formatting and application-scoped stderr handler |
| `tests/unit` | Configuration precedence, retrieval metrics, verification contracts, and chatbot error paths |
| `tests/integration` | HTTP contract (`/health`, `/ready`, `/api/v1/chat`), lifecycle cleanup, and evaluation CLI |

## Planned boundaries

### Implemented chatbot baseline

From the repository root, the command-line entry point selects the live Groq adapter or the explicit offline fixture. `chatbot.retrieval.KnowledgeRetriever` validates `kb/retrieval_metadata.json` against `kb/entries.json` (19 parent-verified chunks), builds a reusable in-memory SQLite FTS5 index (with a stdlib Okapi BM25 fallback), normalizes English/Hinglish queries, applies entity/intent metadata filters, fuses rankings with RRF (`k=60`), and gates output via a CRAG-inspired evaluator (`SUPPORTED`, `PARTIAL`, `UNSUPPORTED`). `chatbot.baseline.ask` abstains immediately on `UNSUPPORTED` queries or builds a grounded prompt with only the retrieved evidence and invokes the async provider protocol (`generate` for plain customer text, and optionally `generate_structured` with strict JSON Schema for `--verification llm`). `chatbot.verification` validates draft answers against deterministic evidence contracts (`PASS`, `REVISE`, `ABSTAIN`) independent of retrieval and provider transport, triggering at most one targeted correction pass and falling back safely on persistent failure. The adapter sends the model ID and separate system/user messages to a fixed HTTPS endpoint, validates response content and token counts, and maps failures to safe error codes. The total request deadline per call is 30 seconds with zero automatic retries.

The evaluator runs this same path 15 times with one reusable HTTP client, measures each provider call with a monotonic clock and atomically replaces the completed report. The rubric stays outside the prompt. The current entry point is a local CLI; the HTTP application serves health independently of credentials.

### Future order support

Brew Buddy will interpret customer questions. A knowledge module can supply approved support content. Order support will own order identities, lookup rules and persistence. The HTTP layer should call these services. The chatbot should request only the order information the caller is authorized to see through an order-service interface. Keep internal order actions behind a separate authenticated boundary.

The stateless API can later run in multiple processes. Put durable order state in a shared store when persistence is required. Use async clients for network I/O, timeouts for external providers and separate workers for CPU-heavy or long-running ingestion if measurements justify them. Add a separate readiness check when external dependencies become necessary.
