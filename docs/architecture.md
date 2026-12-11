# Architecture

Uvicorn serves a single FastAPI ASGI application. During lifespan startup the application reads settings once, validates the log level and configures the application logger. A configuration error stops startup. The health handler returns a constant JSON response without disk, database or network access. It measures process liveness only.

| Module | Responsibility |
| --- | --- |
| `daily_brew.api.main` | Application lifecycle, HTTP contract and response typing |
| `daily_brew.core.config` | Immutable settings and precedence across environment, local file and defaults |
| `daily_brew.core.logging` | JSON formatting and application-scoped stderr handler |
| `tests/unit` | Configuration precedence, validation and log encoding |
| `tests/integration` | HTTP contract through ASGI with application lifespan |

## Planned boundaries

### Implemented chatbot baseline

From the repository root, the command-line entry point selects the live Groq adapter or the explicit offline fixture. For each question, `chatbot.knowledge` validates and serializes the complete ordered JSON array from disk. IDs identify independent entries, topics describe their subject and source distinguishes assignment facts from fictional additions. `chatbot.baseline.ask` builds a system prompt and invokes the same async provider protocol exactly once. The adapter sends the model ID and separate system/user messages to a fixed HTTPS endpoint, validates response content and token counts, and maps failures to safe error codes. The total request deadline is 30 seconds with zero retries.

The evaluator runs this same path 15 times with one reusable HTTP client, measures each provider call with a monotonic clock and atomically replaces the completed report. The rubric stays outside the prompt. The current entry point is a local CLI; the HTTP application serves health independently of credentials.

### Future order support

Brew Buddy will interpret customer questions. A knowledge module can supply approved support content. Order support will own order identities, lookup rules and persistence. The HTTP layer should call these services. The chatbot should request only the order information the caller is authorized to see through an order-service interface. Keep internal order actions behind a separate authenticated boundary.

The stateless API can later run in multiple processes. Put durable order state in a shared store when persistence is required. Use async clients for network I/O, timeouts for external providers and separate workers for CPU-heavy or long-running ingestion if measurements justify them. Add a separate readiness check when external dependencies become necessary.
