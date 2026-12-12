# Prompt 18 — Hybrid AI Routing, Business Database, Persistent Memory & Streaming

**Branch:** `prompt18-hybrid-ai-memory` (branched from `prompt17-conversational-intelligence` at `f4c091e8a3f604c5b4fd5ebe6c7cb35bbbadfd56`)

**Scope note on synthetic demo business data:** The Daily Brew product catalogue (`data/business.sqlite3`), promotional codes (`BREW15`, `COMBO20`, `OLDFEST25`), sales metrics, stock counts, and Ahmedabad/Gandhinagar store locations are explicitly labeled **synthetic demonstration data** built for this academic project. The authoritative product/policy assignment knowledge base (`kb/entries.json`) and internal order-tracking SQLite database (`data/support.sqlite3`) remain completely isolated.

---

## 1. Hybrid 4-Route Chatbot Architecture

```mermaid
flowchart TD
    Msg["Customer Message + Session Cookie"] --> MemLoad["Load RedisConversationMemoryStore / DevelopmentMemoryStore"]
    MemLoad --> Route["classify_intent() + resolve_with_context()"]
    Route -->|DETERMINISTIC| Det["Greetings / Identity / Gratitude / Goodbye / Small Talk / Nav / Clarify (0 LLM, 0 RAG)"]
    Route -->|DIRECT_LLM| Direct["Groq GPT-OSS 20B Direct Answer (1 LLM, 0 RAG, live-fact disclosure)"]
    Route -->|DATABASE| BizDB["BusinessService -> WAL SQLite data/business.sqlite3 (0 LLM, 0 RAG)"]
    Route -->|RAG / SAFE_HANDLER| Rag["KnowledgeRetriever (FTS5/BM25 + RRF + CRAG) -> Verification -> Response Repair"]
    Det --> SaveMem["Save Bounded Allowlisted State (Lua idle 30m + absolute 24h TTL, max 20 turns)"]
    Direct --> SaveMem
    BizDB --> SaveMem
    Rag --> SaveMem
    SaveMem --> Resp["JSON Response or SSE Stream (event: delta + event: done)"]
```

### Routing Responsibilities
- **Route A (`DIRECT_LLM`)**: Handles general-knowledge questions (`"Who is the Prime Minister of India?"`, `"What is artificial intelligence?"`, `"Explain how coffee is made."`, `"What is the difference between tea and coffee?"`, `"Tell me a joke."`) directly via `GroqProvider` with `DIRECT_LLM_INSTRUCTIONS` (no KB abstention, transparent disclosure when facts change over time).
- **Route B (`DATABASE`)**: Executes deterministic parameterized queries via `BusinessService` (`src/daily_brew/business/service.py`) over `BusinessRepository` (`src/daily_brew/business/repository.py`) for `PRODUCT_LIST`, `PRODUCT_PRICE` (including cheaper comparisons), `BUDGET_QUERY` (`price_inr <= budget`), `POPULARITY_QUERY`, `PRODUCT_COMPARISON`, `OUTLET_DISCOVERY`, `OUTLET_HOURS`, `OUTLET_INVENTORY`, `OFFERS_ELIGIBILITY`, `PREFERENCE_DISCOVERY`, and `CONTEXTUAL_FOLLOWUP`.
- **Route C (`RAG` / `SAFE_HANDLER`)**: Preserves Prompt 6–9 hybrid retrieval (`kb/entries.json` + `kb/retrieval_metadata.json`), deterministic verification contracts (`verification.py`), deterministic serving repair (`response_repair.py`), and medical/prompt-injection guardrails (`SAFE_HANDLER`).
- **Route D (`DETERMINISTIC`)**: Zero-LLM replies for greetings (`GREETING`), thanks (`GRATITUDE`), farewells (`GOODBYE`), bot identity (`BOT_IDENTITY`), small talk (`SMALL_TALK`), site navigation (`NAVIGATION`), and generic coffee clarification (`GENERAL_COFFEE`).

---

## 2. Synthetic Demo Business Database (`data/business.sqlite3`)

Initialized idempotently on FastAPI startup or manually via `scripts/seed_business_data.py` with WAL mode, `PRAGMA foreign_keys = ON`, indexed lookups, and tracked `schema_migrations`:

| Product ID | Name | Category | Size | Price | Availability |
| --- | --- | --- | --- | ---: | --- |
| `original_cold_brew` | Original Cold Brew | `cold_brew` | 200 ml | ₹149 | Available |
| `vanilla_cold_brew` | Vanilla Cold Brew | `cold_brew` | 200 ml | ₹169 | Available |
| `instant_coffee_classic` | Instant Coffee Classic | `instant_coffee` | 100 g | ₹179 | Available |
| `dark_roast_instant_coffee` | Dark Roast Instant Coffee | `instant_coffee` | 100 g | ₹189 | Out of stock |
| `whole_coffee_beans` | Whole Coffee Beans | `coffee_beans` | 100 g | ₹199 | Available (`low_stock` at Gandhinagar) |

- **Outlets (Fictional Demo Locations)**: `Daily Brew Ahmedabad Central`, `Daily Brew Ahmedabad Satellite`, and `Daily Brew Gandhinagar`, with per-outlet stock tracked in `outlet_inventory` and transactional updates guarded by `BEGIN IMMEDIATE` + negative-stock rollback (`adjust_outlet_inventory`).
- **Offers & Expiry Validation**: `BREW15` (15% off eligible cold brew ≥ ₹250) and `COMBO20` (₹30 off combos ≥ ₹300) evaluate eligibility deterministically; expired offer `OLDFEST25` (`valid_until = 2025-12-31T23:59:59Z`) is never presented as active.

---

## 3. Persistent Server-Side Conversation Memory & Security

`src/daily_brew/chatbot/memory.py` replaces stateless 10-turn client replay as the primary continuity store:

- **Redis Key & TTL Enforcement**: Keys `{namespace}:chatmem:{sha256(token)}` execute atomic Lua scripts (`_LOAD_MEMORY_LUA`, `_SAVE_MEMORY_LUA`) enforcing a **30-minute idle TTL (`1800s`)** capped by a **24-hour absolute deadline (`86400s`)**.
- **Cookie & Session Isolation**: Anonymous browser sessions receive a cryptographically random 256-bit `HttpOnly`, `SameSite=Strict` cookie (`daily_brew_chat` or `__Host-daily_brew_chat` over HTTPS). Attacker-crafted / short / invalid cookies are ignored and rotated (session fixation defense).
- **Bounded Prompt-Injection Isolation**: Stored turns are capped at `MAX_MEMORY_MESSAGES = 20` (`MAX_MEMORY_TURN_CHARS = 1000`), and `build_safe_summary()` encodes only allowlisted structural fields (`active_product`, `preferred_outlet`, `budget_inr`, preferences, intent). Raw prior customer messages are never injected into LLM system instructions.
- **Graceful Degradation**: If Redis raises `RedisError`, `RedisConversationMemoryStore` degrades cleanly (`memory_status="degraded"`) without failing HTTP chat responses. `DevelopmentMemoryStore` provides identical clock-driven TTL behavior in non-Redis local environments.

---

## 4. FastAPI, SSE Streaming & Frontend Integration

- `GET /api/v1/browser/chat/session`: Restores bounded messages and active product/outlet/budget state on browser refresh without exposing the session token.
- `DELETE /api/v1/browser/chat/session`: Deletes server memory and clears the session cookie for **Clear conversation**.
- `POST /api/v1/browser/chat` (`Accept: text/event-stream`) & `POST /api/v1/chat/stream`: Stream `event: delta` token chunks followed by `event: done` metadata (`products`, `outlets`, `suggested_followups`, `intent`, `execution_route`, `memory_status`).
- Frontend `frontend/src/Chat.tsx` restores persisted sessions on load, renders SSE token deltas smoothly, displays structured product/outlet recommendation cards and one-click follow-up chips, and resets server memory on Clear.

---

## 5. Offline Multi-Turn Evaluation & Verification Results

All tests below were run offline (`MockProvider` / fake async Redis Lua client / ASGITransport) with zero live Groq API calls:

- **Hybrid Multi-Turn Evaluation (`eval/prompt18_hybrid_eval.json`)**:
  - **Coverage**: **36** multi-turn conversations, **105** customer messages (`tests/unit/test_prompt18_memory_and_routing.py`).
  - **Measured metrics**: Route & intent accuracy **100.0% (105/105)**, assertion pass rate **100.0% (105/105)**, total LLM calls across 105 turns **28** (`0` LLM calls on deterministic & database routes), RAG invocations **19**, mean response latency **3.24 ms**, P95 latency **9.30 ms**, peak serialized memory size **3,079 bytes** (`max_mem_bytes`).
  - **Medical & General Isolation**: `0` KB abstentions on `DIRECT_LLM` general questions; `0` false medical fallbacks on coffee/catalogue turns.
- **Business DB & Security Unit Tests (`tests/unit/test_prompt18_business_db.py`)**: Verified idempotent migrations, 5 seeded products, 3 fictional outlets, transactional inventory decrement & negative-stock rollback, offer expiry rejection (`OLDFEST25`), and SQL-injection parameterized safety.
- **API, Worker & Security Integration Tests (`tests/integration/test_prompt18_hybrid_api.py`)**: Verified refresh restoration, cross-session isolation, session fixation rejection, CSRF origin checks (`403`), cross-worker continuity sharing `RedisConversationMemoryStore`, Redis outage `degraded` survival, SSE streaming on `/api/v1/browser/chat` & bearer-protected `/api/v1/chat/stream`, `422` validation, `401` unauthenticated rejection, and `429` rate limiting.
- **Limitation & Unverified Scope**: Live Groq SSE streaming and live external Redis server execution were not run in this offline pass (the existing live-Redis integration test in `tests/integration/test_access_store.py` remained skipped with `DAILY_BREW_TEST_REDIS_URL` unset). Live Groq verification only requires configuring `LLM_API_KEY` and `DAILY_BREW_REDIS_URL`.
