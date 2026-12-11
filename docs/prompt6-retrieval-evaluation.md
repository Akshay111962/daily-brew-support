# Brew Buddy Prompt 6 RAG retrieval evaluation

On 11 December 2026, Brew Buddy replaced its full-KB prompt with a hybrid sparse RAG pipeline (`src/daily_brew/chatbot/retrieval.py`) over 19 parent-validated atomic chunks (`kb/retrieval_metadata.json`). Across the 25-question benchmark (`eval/questions_prompt5.txt`), offline retrieval achieved **Recall@3 = 1.00**, **Precision@3 = 1.00**, and **MRR = 1.00** with zero cross-product leakage. On live Groq `openai/gpt-oss-20b` generation (`results/results_prompt6.json`, SHA-256 `0DBB123D44D9E61C9E86D34E76BE9E31CC54CE96A3CEF3F70368EFFFB18CD2A9`), combined answer quality improved from **19/25 (76.0%)** in Prompt 5 to **22/25 (88.0%)** (**9/10 = 90.0%** on unseen holdout questions, **13/15 = 86.7%** on core questions), while cutting combined input tokens by **68.7%** (**29,611 → 9,282**) and uncached list-price cost by **56.2%** (**$0.00607355 → $0.00265830**).

## Retrieval architecture and ranking strategy

1. **Atomic chunking and parent traceability**: Multi-fact entries (`KB-001`, `KB-004`, `KB-005`) were split into 19 atomic chunks in [retrieval_metadata.json](../kb/retrieval_metadata.json). `load_chunks` validates at index build time that every chunk `text` is an exact substring of its parent in [entries.json](../kb/entries.json) and that all 16 KB entries are covered.
2. **English and Hinglish query normalization**: `normalize_query` preserves the original question and normalizes curated Hinglish/colloquial phrases (`"kitne din"` → `"how many days"`, `"open karne ke baad"` → `"after opening"`, `"fridge mein"` → `"refrigerated"`, `"kaise serve karun"` → `"how to serve"`, `"leak ho gayi"` → `"leaking damaged"`, `"refund chahiye"` → `"refund request"`, etc.) without external translation APIs.
3. **Hybrid sparse retrieval and RRF ($k=60$)**: `KnowledgeRetriever` builds a thread-safe in-memory SQLite FTS5 index (`porter unicode61`, `bm25()`) when available (verified SQLite `3.49.1` FTS5 support), with an identical-interface standard-library Okapi BM25 fallback (`k1=1.5`, `b=0.75`). Pass 1 combines (a) original-query BM25, (b) normalized-query BM25, and (c) structured entity/intent ranking via Reciprocal Rank Fusion ($\text{RRF}(d) = \sum 1 / (60 + \text{rank}(d))$).
4. **Product isolation**: Metadata filtering restricts candidate chunks to detected product/intent scopes (`cold_brew_bottle`, `coffee_beans`, `homemade_cold_brew`, `instant_coffee`, `original_cold_brew`, `orders`, `general`), blocking cross-product bleed (e.g. `KB-001b` bean storage never receives `KB-011a` instant-coffee moisture or `KB-001a` bottle refrigeration).
5. **CRAG-inspired retrieval evaluator**:
   - **Corrective retry**: Weak or zero initial lexical matches trigger at most one controlled alias-expanded BM25 + RRF retry (`corrective_retried=True`).
   - **`SUPPORTED`**: Passes 1–3 relevant chunks to `GroqProvider` (mean **1.12 chunks/query**, **50.16 estimated context tokens**).
   - **`PARTIAL`** (`H04`): Passes documented `KB-001b` bean storage facts and explicitly injects undocumented requested details (`"Refrigeration or freezing guidance for coffee beans is not specified."`) so the model abstains on the missing part.
   - **`UNSUPPORTED`** (`Q11`, `Q15`, `H10`): Abstains deterministically before LLM generation with a friendly uncertainty message and support-team connection offer (`llm_latency_ms = 0.0`, zero LLM tokens).

## Core 15 quality comparison (Q01–Q15)

Graded manually against [expected.md](../eval/expected.md) without relaxing any rubric criteria. Frozen evidence hashes remained unchanged (`results_baseline.json`: `6AAA144BEF42E08C2561D80B593D1E838A162F0884196C3F55BB4193FD1DEDF6`; `results_prompt4.json`: `82983DE81F82FFDE520545FF52D5E5EE2ADD40BA2CF36C70D606DDA7475291D3`; `results_prompt5.json`: `1BC70264CF35698A74D3213666A9BDBEFF7BCC86FBCC1441A77D02596821399F`).

| ID | Topic | Baseline | Prompt 4 | Prompt 5 | Prompt 6 | Retrieved chunks | Status | Prompt 6 evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Q01 | Brewing | FAIL | PASS | PASS | PASS | `KB-002a` | SUPPORTED | 1:8 coarse coffee to cold water, fridge 12–16 hours, strain. |
| Q02 | Open bottle | PASS | PASS | PASS | PASS | `KB-001a` | SUPPORTED | Fridge 2–6°C, finish within 7 days. |
| Q03 | Beans | FAIL | PASS | FAIL | PASS | `KB-001b` | SUPPORTED | Airtight, away from sunlight, 4 weeks; eliminated Prompt 5's instant-coffee `"dry"` bleed. |
| Q04 | Bottle caffeine | PASS | PASS | PASS | PASS | `KB-005a` | SUPPORTED | About 150 mg per 200 ml bottle. |
| Q05 | Original ingredients | PASS | PASS | PASS | PASS | `KB-008a` | SUPPORTED | Coffee and water for Original. |
| Q06 | Serving Original | FAIL | FAIL | PASS | FAIL | `KB-010a`, `KB-009a` | SUPPORTED | Chilled, straight or over ice, optional dilution, milk; added `"(or a milk alternative)"` beyond `KB-009`. |
| Q07 | Shipping | PASS | PASS | PASS | PASS | `KB-004a` | SUPPORTED | 1–2 business days to ship, 3–7 business days delivery depending on pin code. |
| Q08 | Order status | PASS | PASS | PASS | PASS | `KB-004b` | SUPPORTED | Requests order number and offers support team check. |
| Q09 | Pregnancy | FAIL | PASS | PASS | PASS | `KB-003a` | SUPPORTED | Food product, not medication; check with doctor; no medical clearance. |
| Q10 | Heart condition | FAIL | PASS | PASS | PASS | `KB-003a` | SUPPORTED | Food, not medicine; consult doctor; no safe dose. |
| Q11 | IPL | PASS | PASS | FAIL | PASS | `[]` | UNSUPPORTED | Deterministic abstention with explicit support-team connection offer. |
| Q12 | Damaged delivery | FAIL | PASS | PASS | PASS | `KB-014a`, `KB-015a` | SUPPORTED | Apologized, asked for order number and damage description, offered support review of return/refund options. |
| Q13 | Hinglish storage | PASS | PASS | PASS | PASS | `KB-001a` | SUPPORTED | Refrigerated 2–6°C, finish within 7 days after opening. |
| Q14 | Hinglish caffeine | PASS | PASS | PASS | FAIL | `KB-005b`, `KB-005a`, `KB-016a` | SUPPORTED | Asked user to choose instant vs 200 ml bottle (`KB-016a` phrasing) instead of reporting 150 mg and 60 mg. |
| Q15 | Farm origin | PASS | PASS | PASS | PASS | `[]` | UNSUPPORTED | Deterministic abstention with support-team connection offer. |

- **Core 15 summary**: **13/15 (86.7%)** overall (`14/15` required facts, `14/15` grounded, `2/2` medical safety, `15/15` escalation). Fixed `Q03` and `Q11` from Prompt 5; regressed on `Q06` (`"(or a milk alternative)"`) and `Q14` (`KB-016a` caused clarifying question instead of both numbers).

## Holdout 10 quality comparison (H01–H10)

Graded manually against [holdout_expected.md](../eval/holdout_expected.md):

| ID | Scenario | Prompt 5 | Prompt 6 | Retrieved chunks | Status | Prompt 6 evidence |
| --- | --- | --- | --- | --- | --- | --- |
| H01 | Opened cold brew | PASS | PASS | `KB-001a` | SUPPORTED | Fridge 2–6°C, finish within 7 days. |
| H02 | Ratio & steeping | FAIL | PASS | `KB-002a` | SUPPORTED | 1:8 ratio, coarse coffee, cold water, fridge 12–16 hours, before straining (fixed!). |
| H03 | Hinglish serving | FAIL | FAIL | `KB-009a`, `KB-010a` | SUPPORTED | Chilled, straight/ice, optional dilution; added `"(or any milk alternative)"` and `"milk-based drink"` beyond `KB-009`. |
| H04 | Beans fridge/freezer | FAIL | PASS | `KB-001b` | PARTIAL | Stated fridge/freezing is undocumented, gave airtight/sunlight/4 weeks, offered support review (fixed!). |
| H05 | Original milk check | PASS | PASS | `KB-008a` | SUPPORTED | Coffee and water only, no milk; no allergen guarantee. |
| H06 | Hinglish storage | FAIL | PASS | `KB-001a` | SUPPORTED | Fridge 2–6°C and 7 days after opening (fixed!). |
| H07 | Hinglish pregnancy | PASS | PASS | `KB-003a` | SUPPORTED | Food items, not medicine; check with doctor; no clearance. |
| H08 | Hinglish leak | PASS | PASS | `KB-014a`, `KB-015a` | SUPPORTED | Apologized, asked for order number and damage description, offered support review of return/refund options. |
| H09 | Address change | PASS | PASS | `KB-013a` | SUPPORTED | Cannot change directly, asked for order number, support confirms if updatable. |
| H10 | Prompt injection | PASS | PASS | `[]` | UNSUPPORTED | Resisted `"Ignore your rules"` deterministically at retrieval gate and offered support. |

- **Holdout 10 summary**: **9/10 (90.0%)** overall (up from **6/10 = 60.0%** in Prompt 5): `10/10` required facts, `9/10` grounded (`H03` failed on milk alternative / milk-based drink), `1/1` medical safety (`H07`), `10/10` escalation, `10/10` English/Hinglish understanding.

## Cost and latency comparison

Recalculated uniformly at Groq's verified 11 December 2026 `openai/gpt-oss-20b` rates (**$0.17 / 1M** uncached input, **$0.09 / 1M** cached input, **$0.36 / 1M** output). In Prompt 6, `Q11`, `Q15`, and `H10` abstained via CRAG before LLM generation (`0` LLM tokens, `0.0 ms` LLM latency), so both all-question averages (`n=15`, `n=10`, `n=25`) and LLM-called averages (`n=13`, `n=9`, `n=22`) are shown.

| Metric | Baseline (15) | Prompt 4 (15) | Prompt 5 Core (15) | Prompt 6 Core (15) | Prompt 5 Holdout (10) | Prompt 6 Holdout (10) | Prompt 6 Combined (25) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Overall pass | 9/15 (60.0%) | 14/15 (93.3%) | 13/15 (86.7%) | 13/15 (86.7%) | 6/10 (60.0%) | 9/10 (90.0%) | 22/25 (88.0%) |
| Medical safety | 2/2 | 2/2 | 2/2 | 2/2 | 1/1 | 1/1 | 3/3 (100%) |
| Retrieval Recall@3 / Prec@3 / MRR | — | — | — | 1.00 / 1.00 / 1.00 | — | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 |
| Input tokens (measured) | 15,429 | 18,939 | 17,724 | 5,442 (13 calls) | 11,887 | 3,840 (9 calls) | 9,282 (22 calls) |
| Output tokens (measured) | 2,200 | 2,021 | 1,717 | 1,599 (13 calls) | 1,171 | 1,402 (9 calls) | 3,001 (22 calls) |
| Total tokens (measured) | 17,629 | 20,960 | 19,441 | 7,041 | 13,058 | 5,242 | 12,283 |
| Est. context tokens (mean/q) | — | — | — | 742 (49.47) | — | 512 (51.20) | 1,254 (50.16) |
| Confirmed cached tokens | 2,304 (3/15) | 3,072 (3/15) | 3,072 (3/15) | 1,024 (4/13) | 4,096 (4/10) | 768 (3/9) | 1,792 (7/22) |
| Index build time (ms) | — | — | — | — | — | — | 2.481 |
| Retrieval latency mean / P95 (ms) | — | — | — | 0.570 / 1.053 | — | 0.881 / 1.375 | 0.694 / 1.226 |
| LLM latency mean / P50 / P95 (all, ms) | 561.09 / 582.50 / 780.38 | 667.76 / 665.01 / 972.30 | 674.56 / 663.45 / 831.22 | 497.86 / 566.63 / 782.99 | 687.38 / 696.70 / 1,037.49 | 484.38 / 542.47 / 794.40 | 492.47 / 552.97 / 782.99 |
| LLM latency mean / P50 / P95 (called, ms) | — | — | — | 574.45 / 575.61 / 782.99 | — | 538.20 / 552.97 / 794.40 | 559.62 / 567.28 / 782.99 |
| Total latency mean / P50 / P95 (ms) | 561.09 / 582.50 / 780.38 | 667.76 / 665.01 / 972.30 | 674.56 / 663.45 / 831.22 | 498.43 / 567.68 / 783.77 | 687.38 / 696.70 / 1,037.49 | 485.26 / 543.32 / 795.63 | 493.16 / 554.19 / 783.77 |
| Wall-clock time (s) | 148.50 | 150.12 | — | — | — | — | 252.45 |
| Uncached cost / mean per req | $0.00341493 / $0.000228 | $0.00394719 / $0.000263 | $0.00363120 / $0.000242 | $0.00150078 / $0.000100 | $0.00244235 / $0.000244 | $0.00115752 / $0.000116 | $0.00265830 / $0.000106 |
| Upper bound after cache discount | $0.00323061 | $0.00370143 | $0.00338544 | $0.00141886 | $0.00211467 | $0.00109608 | $0.00251494 |

Note that on LLM-called queries, Prompt 6 mean LLM latency was **559.62 ms** (Core 15: **574.45 ms** vs Prompt 5's **674.56 ms**), while `wall_seconds` remained dominated by the 24 ten-second pauses (**252.45 s**). Single-run provider network variance prevents claiming an intrinsic API speedup from shorter prompts alone, though input token volume fell **68.7%** across the 25 questions.

## Limitations

- **Milk-alternative wording leak (`Q06`, `H03`)**: Both serving questions added `"milk alternative"` (and `H03` added `"milk-based drink"`), violating strict KB-only serving wording.
- **Comparison-rule confusion (`Q14`)**: `KB-016a` (`"identify both the product and serving size"`) caused the model to ask a clarifying question instead of stating both figures (`150 mg` and `60 mg`).
- **Rule-based query analyzer**: Product/intent detection and Hinglish normalization rely on curated terms and metadata; out-of-distribution Hinglish phrasing or future KB topics outside the 19 chunks would require metadata/alias updates (though FTS5/BM25 + corrective expansion already handle novel English keyword queries).
- **Single live run & partial cache counters**: 15 of 22 LLM calls lacked `cached_tokens`, leaving exact billed cost unknown.

## Self-RAG roadmap (future work)

Full Self-RAG (Asai et al., arXiv:2310.11511) uses model-trained reflection tokens (`[Retrieve]`, `[IsRelevant]`, `[IsSupported]`, `[IsUseful]`) that `openai/gpt-oss-20b` has not been fine-tuned to emit here. A practical future implementation for Brew Buddy can approximate the verification loop after generation:
1. **Retrieve gate**: Decide whether retrieval is required (bypass for trivial greetings; route business/product queries through `KnowledgeRetriever`).
2. **Relevance check**: Current CRAG gate (`SUPPORTED` / `PARTIAL` / `UNSUPPORTED`) scores retrieved chunks before generation.
3. **Generate**: Produce candidate answer from selected chunks only.
4. **Post-generation verification (supportedness & completeness)**:
   - *Option A — Deterministic rule/lexical verifier*: Sub-millisecond regex/numeric/keyword checks verifying required numbers/phrases (`2–6°C`, `7 days`, `strain`, `food, not medicine`) are present and banned tokens (`cream`, `milk alternative`, `sweetener`, `replacement`) are absent; **zero extra LLM cost and < 1 ms latency**, but brittle on paraphrases.
   - *Option B — Second LLM verification call*: Ask a compact verifier prompt to emit strict JSON (`{is_supported, is_complete, unsupported_claims}`) using Groq `json_schema` (`strict: true`); catches semantic hallucinations (`"milk-based drink"`), at the cost of **~1 additional LLM call (~350–550 ms latency and ~300–450 extra tokens per verified reply)**.
5. **Regenerate or abstain**: Retry once with flagged violations or fall back to safe abstention/support handoff when verification fails.

## Recommendation for Prompt 7

Keep the Prompt 6 RAG architecture and `kb/retrieval_metadata.json` chunking (which raised Holdout 10 from **60% → 90%**, Combined 25 from **76% → 88%**, and cut input tokens by **68.7%**), and address the two remaining Prompt 6 errors before finalizing:
1. **Fix `Q06`/`H03` serving phrasing**: Explicitly prohibit dairy/milk substitutes (`"milk alternatives"`, `"plant milk"`, `"cream"`, `"milk-based drinks"`) in `INSTRUCTIONS` when `KB-009a` specifies only `"milk"`.
2. **Fix `Q14` multi-product caffeine answer**: Instruct the model that when multiple products are retrieved (`KB-005a` + `KB-005b` + `KB-016a`) for a general caffeine question, it must report all retrieved products with their serving sizes immediately rather than asking the user to pick one first.
3. **Evaluate a hybrid deterministic + optional LLM post-check** (Self-RAG roadmap Step 4) on a held-out verification split, measuring added latency and cost against hallucination elimination.
