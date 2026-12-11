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

Brew Buddy will interpret customer questions. A knowledge module can supply approved support content. Order support will own order identities, lookup rules and persistence. The HTTP layer should call these services. The chatbot should request only the order information the caller is authorized to see through an order-service interface. Keep internal order actions behind a separate authenticated boundary.

The stateless API can later run in multiple processes. Put durable order state in a shared store when persistence is required. Use async clients for network I/O, timeouts for external providers and separate workers for CPU-heavy or long-running ingestion if measurements justify them. Add a separate readiness check when external dependencies become necessary.
