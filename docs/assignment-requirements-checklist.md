# Assignment requirements checklist

This audit covers the Part B and Part C requirements supplied in the Daily Brew prompts and corroborated by the repository. A standalone original assignment handout was not present among the available Daily Brew materials. Exact rubric wording and any external submission rules remain unverified.

## Part B · Brew Buddy

| Supplied requirement | Evidence |
| --- | --- |
| Knowledge base and grounded customer-support chatbot | [Knowledge entries](../kb/entries.json), [retrieval](../src/daily_brew/chatbot/retrieval.py), [API](../src/daily_brew/api/routes/chat.py) and the storefront chat widget |
| Required evaluation questions and expected behaviors | [Core questions](../eval/questions.txt), [rubric](../eval/expected.md), and [holdout questions](../eval/holdout_questions.txt) |
| Baseline comparison, quality, cost and latency | [Original live baseline](baseline-evaluation.md) and [25-question grounded comparison](prompt9-serving-completeness.md) |
| Grounding, safety and correction | [Evidence-based verifier](../src/daily_brew/chatbot/verification.py), [response repair](../src/daily_brew/chatbot/response_repair.py) and [verification tests](../tests/unit/test_verification.py) |
| Technical decisions and reproducibility | [Research log](RESEARCH_LOG.md), [architecture](architecture.md), automated tests and the committed lockfiles |

## Part C · Internal support

| Supplied requirement | Evidence |
| --- | --- |
| Synthetic orders and tickets | [1,000 orders](../data/orders.csv), [120 tickets](../data/tickets.csv) and [seed generator](../scripts/generate_support_data.py) |
| Phone, order ID, AWB and customer order history | [Repository](../src/daily_brew/support/repository.py), [staff routes](../src/daily_brew/api/routes/internal_support.py) and [service tests](../tests/unit/test_support_service.py) |
| Open tickets, suggested replies and editable drafts | [Support service](../src/daily_brew/support/service.py), [reply templates](../src/daily_brew/support/replies.py) and [staff UI](../frontend/src/Staff.tsx) |
| Delayed shipments and customers with multiple open tickets | [Part C report](part-c-order-tracking.md), [flags](../src/daily_brew/support/flags.py) and browser/endpoint tests |
| 100,000-order search benchmark | [Benchmark script](../scripts/benchmark_sqlite_100k.py) and [measured results](part-c-order-tracking.md#100000-order-sqlite-benchmark) |
| Staff interface and authorization | [Staff workflow tests](../frontend/e2e/staff.spec.ts) and [live HTTPS browser security test](../frontend/e2e/security.spec.ts) |

The supplied project deliverables are present and independently reviewable. The final release assessment covers operational gates that go beyond the take-home deliverables.

## Final submission packaging

| Requirement supplied in Prompt 16 | Status |
| --- | --- |
| Root `AGENTS.md` and `AI_NOTES.md` | Present. The notes preserve observed AI mistakes and the author's SQLite decision. [Contributor instructions](../AGENTS.md) · [AI notes](../AI_NOTES.md) |
| Exported AI session logs | Partial. Genuine excerpts cover Prompts 1–4 and 11–16, with Prompt 16 captured in progress. Prompts 5–10 lack retained user-facing transcripts. [Export and coverage](../ai-logs/README.md) |
| README setup, measured chatbot quality, latency and cost in INR, and another-week plan | Present. Cost and latency use the same 15-question subset in both runs. [Reviewer README](../README.md) |
| Five-minute demo | Script ready. The recording and a share link are pending. [Timed script](final-demo-script.md) |

Prompt 16 verified the locked installs and production frontend build in an isolated source snapshot, imported 1,000 synthetic orders and 120 tickets, and checked health, both pages and an authenticated staff lookup. The regression run passed 171 Python tests with isolated Redis, 3 Vitest tests, 7 mock-backed Chromium tests and 1 real loopback HTTPS test. Two narrow staff viewport tests were intentionally skipped as configured. Ruff, ESLint, Prettier and TypeScript checks passed. The mock chatbot runner produced all 15 records. Benchmark figures use saved live measurements.
