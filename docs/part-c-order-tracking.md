# Part C: Internal order tracking, ticket management, and verification refinement

On 12 December 2026, Prompt 10 resolved the Prompt 9 Devanagari Hindi verification regression (`H08`) and implemented Part C of the Daily Brew assignment: an internal staff order tracking, ticket-triage, reply-drafting, and flagging system backed by SQLite, protected FastAPI endpoints, and a command-line interface. All generated dataset records beyond the 4 sample orders (`DB10231`–`DB10234`) and 2 sample tickets (`T501`–`T502`) are **100% synthetic** (`seed=20261212`); no real customer data is stored in this repository.

## Preliminary fix: Devanagari Hindi verification and `correction_error`

- **Devanagari regex support ([verification.py](../src/daily_brew/chatbot/verification.py))**:
  - Updated `_normalize_for_verification` with Unicode NFC normalization and added Devanagari danda (`।`) to `_sentence_is_negated` plus Devanagari negation tokens (`नहीं`, `नही`, `मत`, `बिना`) to `_NEGATION_RE`.
  - Extended `KB-014a` (damaged delivery), `KB-015a` (complaint empathy + support), `KB-004b` (order status), `KB-012a`, `KB-013a`, `KB-003a` (medical safety), and `UNSUPPORTED`/`PARTIAL` checks to recognize Hindi in Devanagari script alongside English and Romanized Hinglish without relaxing any required fact or forbidden-claim rule.
  - Verified against the exact Prompt 9 live Devanagari `H08` output plus negative cases (missing order number, missing damage description, replacement/refund promise, medical clearance).
- **Correction error diagnostics ([baseline.py](../src/daily_brew/chatbot/baseline.py))**: Added `correction_error: str | None = None` to `Result` so when a single LLM correction call raises `ProviderError`, `ask()` records the safe fixed error code (`str(exc)`) and any returned `Usage` while preserving `SAFE_FALLBACK_ANSWER` (`ABSTAIN`).

## Data model, synthetic data, and `shipped_at` handling

- **Source CSVs**:
  - [orders.csv](../data/orders.csv): **1,000 rows** preserving the 4 original seed rows (`DB10231`–`DB10234`) with empty `shipped_at`, plus 996 synthetic rows (`DB10235`–`DB11230`).
  - [tickets.csv](../data/tickets.csv): **120 rows** preserving the 2 original seed rows (`T501`–`T502`), plus 118 synthetic rows (`T503`–`T620`), including `62` total `open` tickets, `13` customers with >1 open ticket, and one open-ticket synthetic customer (`9000999999`) with zero orders to test the missing-order fallback.
- **Why `shipped_at` is optional and never inferred**: The assignment seed rows provide `created_at` without `shipped_at`. Guessing `shipped_at = created_at` would fabricate shipment delays (e.g., falsely flagging `DB10231`). Therefore `shipped_at` is nullable, left blank on seed rows without an explicit shipment timestamp, and required (`shipped_at IS NOT NULL`) when evaluating `status == "shipped"` rows against the `> 7 days` threshold.

## SQLite schema, indexes, and concurrency

- **Repository ([repository.py](../src/daily_brew/support/repository.py))**:
  - Uses standard-library `sqlite3` (`3.49.1`) in WAL mode (`PRAGMA journal_mode = WAL`), `PRAGMA foreign_keys = ON`, and `PRAGMA busy_timeout = 5000`, opening short-lived connections per operation wrapped in `contextlib.closing` and invoked from FastAPI via `anyio.to_thread.run_sync`.
  - Generated `.sqlite*` database files remain local and Git-ignored.
  - **Non-redundant indexes**:
    - `orders.order_id` and `tickets.ticket_id` use SQLite's `TEXT PRIMARY KEY` autoindexes.
    - `idx_orders_awb ON orders(awb) WHERE awb IS NOT NULL` (partial unique index).
    - `idx_orders_customer_created ON orders(customer_phone, created_at DESC, order_id DESC)` (serves exact customer lookup and deterministic newest-first pagination without a temporary B-tree sort).
    - `idx_orders_status_shipped ON orders(status, shipped_at)`.
    - `idx_tickets_customer_status_created ON tickets(customer_phone, status, created_at DESC)` and `idx_tickets_status_created ON tickets(status, created_at DESC, ticket_id DESC)`.
- **Idempotent import ([import_data.py](../src/daily_brew/support/import_data.py))**: Validates headers, 10-digit phone numbers, UTC timestamps, allowed statuses (`packed`, `shipped`, `delivered`, `returned`; `open`, `closed`), numeric totals (`>= 0`), and uniqueness before executing inserts/updates in one transaction and reporting `inserted`, `updated`, `skipped`, and `rejected` counts.

## Support workflows, CLI, and internal API security

- **Exact order search**: Normalizes `+91`/spaced 10-digit phones, `DB...` order IDs, and courier AWBs; resolves the customer first on order ID/AWB lookups, then returns all orders for that customer sorted `created_at DESC, order_id DESC` with pagination. Partial phone fragments (`"98765"`) never match fuzzily.
- **Suggested replies & editable drafts ([replies.py](../src/daily_brew/support/replies.py))**: Generates grounded, status-specific drafts (`packed`, `shipped`, `delivered`, `returned`, or no-order fallback) with zero invented delivery dates, tracking URLs, refunds, or replacements. Staff edits persist in `reply_drafts` with `sent = false`; no email, SMS, or WhatsApp sending is wired.
- **Flags ([flags.py](../src/daily_brew/support/flags.py))**: Flags `shipped` orders with `now - shipped_at > 7 days` (excluding `<= 7 days`, missing `shipped_at`, `delivered`, `returned`, `packed`) and customers with `> 1` open ticket.
- **Internal FastAPI endpoints ([internal_support.py](../src/daily_brew/api/routes/internal_support.py))**:
  - `POST /api/v1/internal/orders/search`, `GET /api/v1/internal/tickets/open`, `GET /api/v1/internal/flags`, `PUT /api/v1/internal/tickets/{ticket_id}/draft`.
  - Protected by `X-Support-API-Key` matched via `hmac.compare_digest` against `SUPPORT_STAFF_API_KEY`; fails closed (`503`) if unconfigured and returns `401` on missing/invalid/public keys. JSON logs omit phone numbers, ticket messages, draft text, and API keys.

## Future controlled tool-calling architecture (deferred)

If internal support workflows are later exposed to a **staff-only** AI copilot (separate from the public Brew Buddy customer chatbot), expose strictly read/draft tools:

- `search_orders(query, limit, offset)` — scoped to authorized staff sessions; never permitted for unauthenticated customers or arbitrary phone enumeration by the public LLM.
- `get_open_tickets(limit, offset)` — returns open ticket summaries and latest order status.
- `get_delayed_shipments(as_of)` — returns delayed shipment flags for operational triage.
- `save_reply_draft(ticket_id, draft_text)` — stores `sent=false` drafts for explicit human approval.
- `escalate_ticket(ticket_id, reason)` — records an internal escalation flag without issuing automatic refunds, cancellations, or outbound messages.

Human staff must remain the approval boundary before sending any customer reply or modifying order state.

## 100,000-order SQLite benchmark

Executed [benchmark_sqlite_100k.py](../scripts/benchmark_sqlite_100k.py) on a temporary 100,000-row WAL database (`24.97 MB`; CSV/seed load + index creation + `ANALYZE` in `3,743.01 ms`), measuring `N=200` queries per lookup type:

| Operation (100,000 orders) | Mean (ms) | Median / P50 (ms) | P95 (ms) | Min (ms) | Max (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `search_orders` by phone (per-op conn) | 5.8032 | 5.4989 | 8.1777 | 2.7026 | 14.8824 |
| `search_orders` by order ID (per-op conn) | 5.5308 | 5.3045 | 6.7410 | 4.2013 | 18.2403 |
| `search_orders` by AWB (per-op conn) | 11.1119 | 8.8289 | 23.4000 | 4.3846 | 38.0684 |
| Direct SQL newest-first customer query (warm conn) | 0.1358 | 0.0397 | 0.3106 | 0.0287 | 6.5961 |

Verified `EXPLAIN QUERY PLAN` output:
- `phone_orders`: `SEARCH orders USING COVERING INDEX idx_orders_customer_created (customer_phone=?)`
- `order_id_lookup`: `SEARCH orders USING INDEX sqlite_autoindex_orders_1 (order_id=?)`
- `awb_lookup`: `SEARCH orders USING INDEX idx_orders_awb (awb=?)`
- `delayed_shipments`: `SEARCH orders USING INDEX idx_orders_status_shipped (status=? AND shipped_at>? AND shipped_at<?)`
- `open_tickets`: `SEARCH tickets USING COVERING INDEX idx_tickets_status_created (status=?)`

**SQLite vs PostgreSQL verdict at 1 lakh (100,000) orders**: SQLite with composite B-tree indexes and WAL mode is well suited at 100,000 orders for a single-host internal support tool (sub-millisecond indexed SQL lookups; <25 ms end-to-end P95 even when opening a fresh per-operation connection on Windows). Move to PostgreSQL when deploying across multiple stateless app containers requiring a shared database, sustaining high concurrent write throughput beyond SQLite's single-writer lock, or enforcing database-level roles/auditing across teams.
