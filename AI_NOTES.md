# Engineering evidence

Fill entries as events occur. Link to a diff, test, issue or review that supports each account.

| Entry | Observed proposal or behavior | Impact | Correction and verification |
| --- | --- | --- | --- |
| AI mistake 1 | Selected TestClient with HTTPX for the initial health test. | The first five-test run passed with a StarletteDeprecationWarning. | Switched to HTTPX ASGITransport with explicit lifespan. Verify with `python -m pytest -W error`. |
| AI mistake 2 | The first Groq request draft used `reasoning_format` for GPT-OSS. | The model-specific documentation identifies that parameter as unsupported. This was caught in review before a live call. | Switched to `include_reasoning: false` and checked the outbound payload in the transport test. [Groq reasoning parameters](https://console.groq.com/docs/reasoning) |
| AI mistake 3 | The draft live report counted seven cases requiring a referral or handoff. | This overstated escalation coverage even though the individual grades were correct. | Recounted the marked [rubric cases](eval/expected.md): Q08–Q12 and Q15 total six. Corrected the [report](docs/baseline-evaluation.md) before commit. |
| AI mistake 4 | Prompt 5 prompt compression replaced `"offer to connect the customer to the support team"` with `"offer support team review"` and shortened cross-entry constraints. | Live 25-question evaluation showed `Q11` lost the support connection offer (`"help you find the right resource"`), `Q03` bled `"dry"` storage from `KB-011`, and `H04` failed to abstain on bean refrigeration/freezing. | Graded strictly and recorded the Core 15 regressions (`13/15`) and Holdout 10 score (`6/10`) in [Prompt 5 evaluation](docs/prompt5-evaluation.md) rather than relaxing the rubric. |
| AI mistake 5 | Prompt 5 edits introduced an extra blank line in `__main__.py` imports and >88-character lines in `test_evaluation.py`. | `ruff check .` and `ruff format --check .` flagged 3 style/formatting issues during offline verification. | Fixed formatting and re-verified all 56 tests plus Ruff checks cleanly before running the live benchmark. |
| AI mistake 6 | Initial Prompt 6 `_analyze_query` checked `any(cue in text for cue in brew_cues)` with `"brew"` inside `brew_cues` while testing `"cold brew"` queries, and required `"beans"` alongside `"grind"`. | Offline retrieval tests (`test_retrieval.py`) caught `0.84` Recall/Precision/MRR (`Q02`, `Q13`, `H01`, `H06` routed to `KB-002a`) and extra chunks on French press grinding (`KB-011a`, `KB-001b`). | Removed `"brew"` from homemade brewing triggers and matched `"grind"`/`"french"`/`"drip"` directly to `coffee_beans` + `grinding`, achieving `1.0` Recall@3, Precision@3, and MRR before the live run. |
| AI mistake 7 | Prompt 6 retrieved `KB-016a` (`"identify both the product and serving size"`) alongside `KB-005a`/`KB-005b` on `Q14` without telling the LLM to answer all retrieved products directly, and `Q06`/`H03` allowed `"milk alternative"` phrasing. | Live 25-question evaluation regressed on `Q14` (asked a clarifying question instead of giving `150 mg` and `60 mg`) and failed `Q06`/`H03` on `"milk alternative"`. | Documented both failures strictly in [Prompt 6 RAG evaluation](docs/prompt6-retrieval-evaluation.md) and scoped both fixes for Prompt 7 rather than relaxing the rubric. |
| AI mistake 8 | Prompt 7 `FROZEN_OUTPUTS` initially added `results_prompt5.json` across both mock and live modes, and `verification.py` lacked Hinglish `"medicine nahi"` and curly-apostrophe `"don’t cover"` in `PARTIAL` checks. | Existing `test_custom_dataset_cli_evaluation_preserves_frozen_outputs` failed during offline tests, `H07` failed before fixing `"medicine nahi"`, and live `H04` hit a deterministic false positive (`REVISE` → `ABSTAIN`) on a valid first draft. | Scoped `LIVE_FROZEN_OUTPUTS` to live mode and added `"medicine nahi"` before the live run; recorded the live `H04` regex false positive honestly in [Prompt 7 verification evaluation](docs/prompt7-answer-verification.md) for Prompt 8. |
| AI mistake 9 | Local FastAPI manual validation initially called PowerShell `Invoke-WebRequest` on `/docs` without `-UseBasicParsing`, causing PowerShell 5.1's legacy HTML parser to hang past 30s. | Validation background task (`task-446`) timed out and had to be cancelled before reaching `POST /api/v1/chat`. | Cancelled `task-446`, cleared leftover Uvicorn state, and validated `/health`, `/ready`, `/docs`, and live `POST /api/v1/chat` cleanly via `httpx`. |
| AI mistake 10 | Prompt 9's `KB-014a`/`KB-015a` deterministic escalation regexes in `verification.py` only checked ASCII English/Hinglish terms, while `H08` (`Meri bottle delivery mein leak ho gayi hai. Mujhe refund chahiye.`) generated a semantically compliant reply in Devanagari Hindi script. | The deterministic verifier raised 5 false-positive `REVISE` issues on `H08`, and the subsequent LLM correction attempt failed (`ProviderError`, `3,060.97 ms`), downgrading a valid draft to `SAFE_FALLBACK_ANSWER` (`ABSTAIN`) and losing Required facts even though `H03` was fixed. | Graded `H08` strictly as `FAIL` on Required facts (retaining `100%` Groundedness and `9/10` Holdout / `24/25` Combined) in [Prompt 9 evaluation](docs/prompt9-serving-completeness.md) rather than editing code post-benchmark or relaxing the rubric; implemented Devanagari regex parity and `correction_error` diagnostics in Prompt 10 ([Part C report](docs/part-c-order-tracking.md)). |
| AI mistake 11 | Importing `daily_brew.support.import_data` inside `daily_brew/support/__init__.py` caused Python `runpy` to emit a `RuntimeWarning` when executing `python -m daily_brew.support.import_data`, and running `cli.py flags --as-of ...` initially failed because `--as-of` was registered only on the parent parser. | Both module CLI entry points emitted warnings or rejected expected subcommand flag placement on initial manual verification. | Removed `import_data` eager re-export from `support/__init__.py`, added `--as-of` on the `flags` subparser, and re-verified zero-warning execution on `python -m daily_brew.support.import_data` and `cli.py flags --as-of ...`. |
| AI mistake 12 | Initial Prompt 16 `routes/chat.py` always passed `history=payload.history` to `service.answer_question(...)`, `routing.py` placed `"brew"` in `_BREWING_TOKENS` (matching `"tell me about cold brew"`), and `extract_budget_inr` parsed `"Between 100 and 200 rupees"` as `200.0` instead of ambiguous. | Existing duck-typed `ChatService(question)` in `test_browser_chat_uses_service_and_keeps_programmatic_auth` raised `TypeError`, and 4 new tests in `test_intelligent_chatbot.py` failed. | Guarded `history=payload.history` when non-empty in `routes/chat.py`, matched `"brewing"` / explicit brew-action phrases in `routing.py`, added range ambiguity matching in `catalogue.py`, and re-verified 100% pass across all tests. |
| AI mistake 13 | Initial Prompt 17 edits put bare `"kaunsi"` in `_RECOMMEND_TOKENS`, matched `"beans"` in `_detect_preparation_signal`, and left bare `"tak"` in `catalogue._BUDGET_CUES_RE` while omitting `"one"`/`"most"` from retrieval stopwords and formatting long lines (>88 chars). | `whole coffee beans` misrouted to `PREFERENCE_DISCOVERY`, `"Aapke paas kaunsi coffee hai?"` misrouted to `PRODUCT_RECOMMENDATION`, and `"Open karne ke baad cold brew kitne din tak..."` misrouted to `BUDGET_QUERY`; Ruff flagged `E501` and Prettier warned on `flows.test.tsx`. | Removed bare `"beans"` and `"kaunsi"` from preference/recommend catch-alls, scoped `"tak"` in `_BUDGET_CUES_RE` to numeric/currency amounts, tightened retrieval stopwords & medical chunk filtering, wrapped long lines, formatted frontend test code, and re-verified the entire Python and frontend suites cleanly. |
| AI mistake 14 | Prompt 18 initial `BusinessRepository.initialize()` wrapped `conn.executescript(ddl)` inside `BEGIN IMMEDIATE ... COMMIT` (where Python `sqlite3.executescript()` issues an implicit commit before running, failing on `COMMIT`), and initial `routing.py` placed `"buy"` inside `_RECOMMEND_TOKENS`, omitted `"how much is"`/`"how much for"` from price detection, and matched bare `"prepare"` on `"easy to prepare"` due to `"that"` acting as a follow-up trigger. | First runs of `test_prompt18_business_db.py`, `test_conversational_intelligence.py`, and `test_prompt18_memory_and_routing.py` failed on schema initialization, `"What kind of coffee can I buy?"`, `"How much is Vanilla Cold Brew?"`, and `"I want coffee that is easy to prepare."`. | Executed migration statements sequentially inside `BEGIN IMMEDIATE`, scoped `"should i buy"` specifically to recommendations, added `"how much is"`/`"how much for"` to `PRODUCT_PRICE`, excluded `prep_signal`-bearing queries from bare `"prepare"` brewing overrides, and extracted multi-product comparison targets in `baseline.py`. |

## Independent engineering decision

### Prompt 21 notice verification

The first draft included unrelated Vite build-tool dependency notices because it
searched for the end of the MIT text by phrase. Inspection showed extra package
headings. The release notice now uses the upstream Vite core license section and
matches both package versions to the lock file. The notice endpoint returned the
exact final file in the rebuilt candidate.

### Prompt 20 verification observations

The initial startup wrapper caught row validation errors while malformed CSV headers
raised a plain `ValueError`. A failure-path test caught that distinction. The startup
wrapper now reports a fixed error and startup stops before any synthetic rows are
written. The first harness also reintroduced the Starlette TestClient warning from
AI mistake 1. The deployment tests use HTTPX ASGI transport with an explicit
lifespan. The first container rehearsal stopped polling before Uvicorn had
finished starting under the 0.1 CPU limit. A longer startup window verified
the original entry point and selected port. The final Docker context probe
showed the frontend directory allowlist also admitted generated local
files. Explicit child filters restrict the context to the build inputs.
[Deployment tests](tests/integration/test_render_demo.py)

### Prompt 19 verification observation

The first-stream refresh regression returned an empty history even though the SSE response had completed. The browser received one session token and the generator saved the turn under a different token. Reusing the prepared session fixed the regression. Chromium then restored the live history, and separate HTTPS checks verified persistence through worker replacement and retry after a partial stream. [Acceptance evidence](docs/prompt19-live-acceptance.md)

### SQLite instead of PostgreSQL

The project author chose SQLite with indexed queries for the internal order-tracking system. The assignment initially required about 1,000 orders. PostgreSQL would have added infrastructure and deployment complexity. SQLite supports indexing, transactions and WAL mode without a separate database server. The author chose to validate performance through a benchmark before adding that infrastructure.

The author identified PostgreSQL as the alternative. The available record does not establish an original AI recommendation to use PostgreSQL, so this entry records the author's decision without attributing a recommendation.

With 100,000 orders and 200 queries per lookup type, end-to-end P95 was **8.18 ms** for phone, **6.74 ms** for order ID and **23.40 ms** for AWB. Each lookup stayed below 25 ms in the measured setup. PostgreSQL remains a migration option for horizontal scaling and concurrent write-heavy workloads. [100,000-order benchmark](docs/part-c-order-tracking.md#100000-order-sqlite-benchmark)

### Prompt 15 verification observation

The initial Docker rehearsal allowed eight seconds for shutdown with an open TLS connection. Uvicorn was still waiting for connections, and Docker exited the container with code 137. A five-second Uvicorn drain inside a fifteen-second Docker grace period passed the second run on the same image. The runbook records the tested runtime override. [Release assessment](docs/final-release-assessment.md)

### Prompt 13 verification observation

The first backup publisher used hard links on Windows and POSIX. Windows denied the hard-link operation in the test workspace. The tool now uses Windows' exclusive rename behavior and keeps exclusive hard links on POSIX. The Windows regression checks exercise both successful publication and cleanup after a simulated storage error. [Recovery tests](tests/integration/test_database_recovery.py)

### Prompt 12 verification observation

The first desktop Playwright staff run selected an order ID globally. The same ID was in the order search results and in a closed ticket’s latest-order details, so Playwright rejected the ambiguous locator. I gave the search section an accessible name and scoped the assertion to it. The full three-viewport browser rerun passed all seven applicable tests. [Staff browser test](frontend/e2e/staff.spec.ts)
