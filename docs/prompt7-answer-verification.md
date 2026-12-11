# Brew Buddy Prompt 7 answer verification evaluation

On 11 December 2026, Brew Buddy added a post-generation answer-verification and single-retry correction layer ([verification.py](../src/daily_brew/chatbot/verification.py)) on top of the Prompt 6 hybrid RAG pipeline. Across the 25-question live benchmark (`results/results_prompt7.json`, SHA-256 `E7FF030D9FDBC90BEA6ABF371C48AAA0A9150B407AE77A80A532A7CCB77939E7`), **first-draft** answers scored **15/15 (100.0%)** on Core 15 and **9/10 (90.0%)** on Holdout 10 (**24/25 = 96.0%** combined). After deterministic verification and correction (`results_prompt7.json`), **final** answers achieved **25/25 (100.0%) groundedness** (zero hallucinations delivered) and **15/15 (100.0%)** on Core 15, while Holdout 10 scored **8/10 (80.0%)** (**23/25 = 92.0%** combined) due to `H03`'s safe abstention fallback and one deterministic verifier false positive on `H04`.

## Verification architecture

1. **Retrieval first (unchanged Prompt 6)**: `KnowledgeRetriever` performs query normalization, SQLite FTS5 / BM25 + entity/intent ranking, RRF (`k=60`), metadata filtering, and CRAG-inspired gating (`SUPPORTED`, `PARTIAL`, `UNSUPPORTED`).
2. **Initial generation**: `SUPPORTED` and `PARTIAL` queries invoke `GroqProvider.generate` (`openai/gpt-oss-20b`, `temperature=0`, `max_completion_tokens=2048`, `include_reasoning=False`) with only the retrieved evidence. `UNSUPPORTED` queries abstain deterministically before generation.
3. **Deterministic verification (default `verification_mode="deterministic"`)**: Evaluates the draft answer against chunk-linked `EvidenceContract` rules (`KB-001a` through `KB-016a`) covering required facts, product-scope isolation, undocumented serving/storage claims, partial-evidence abstention, medical safety (`KB-003a`), and escalation honesty (`KB-004b`, `KB-013a`, `KB-014a`, `KB-015a`), returning `PASS`, `REVISE`, or `ABSTAIN` with typed `VerificationIssue` records.
4. **Optional LLM verifier (`verification_mode="llm"`)**: Explicitly opt-in via `--verification llm`. Uses `GroqProvider.generate_structured` with strict JSON Schema (`strict: true`) to audit the draft against retrieved evidence; deterministic rules remain authoritative.
5. **Single-pass correction and safe fallback**: On `REVISE`, `ask()` passes the original evidence and issue feedback back to `provider.generate` **at most once** (no loops). If the second verification passes, the revised answer is returned; if it fails or a provider error occurs during correction, `ask()` falls back to `MEDICAL_FALLBACK_ANSWER` (`KB-003a`/medical issues) or `SAFE_FALLBACK_ANSWER` (`ABSTAIN`).

## Self-RAG-inspired verification vs full Self-RAG

Full Self-RAG ([arXiv:2310.11511](https://arxiv.org/abs/2310.11511)) fine-tunes a single model to emit reflection tokens (`[Retrieve]`, `[IsRelevant]`, `[IsSupported]`, `[IsUseful]`) during decoding and scores candidate spans via token probabilities. Prompt 7 does **not** reproduce full Self-RAG: `openai/gpt-oss-20b` is not trained with reflection tokens, so verification runs externally after generation via deterministic evidence contracts (default) or an optional second structured JSON Schema call.

## 6-case LLM verifier experiment (saved Prompt 6 drafts)

Evaluated six saved first-draft answers from `results/results_prompt6.json` (`results/results_prompt7_llm_verifier_experiment.json`, SHA-256 `837EE5B9C047F0283A3FAC34055A7E37E5694B9B585C2760B71074F156AE3466`) without regenerating any of the 25 Prompt 6 answers:

| Case | Saved Prompt 6 draft summary | Human rubric | Deterministic | LLM verifier | LLM extra tokens | LLM latency (ms) |
| --- | --- | --- | --- | --- | ---: | ---: |
| `Q06` | Added `"(or a milk alternative)"` | FAIL (`REVISE`) | `REVISE` | `REVISE` | 920 | 701.43 |
| `H03` | Hinglish + `"milk alternative"` + `"milk-based drink"` | FAIL (`REVISE`) | `REVISE` | `PASS` (FN) | 908 | 682.00 |
| `Q14` | Clarifying question instead of 150 mg & 60 mg | FAIL (`REVISE`) | `REVISE` | `PASS` (FN) | 1,003 | 1,020.21 |
| `Q01` | Complete cold brew recipe | PASS | `PASS` | `PASS` | 731 | 692.59 |
| `H04` | Bean storage + fridge/freezer abstention + support | PASS | `PASS` | `PASS` | 859 | 571.88 |
| `Q12` | Damaged delivery apology + order # + description | PASS | `PASS` | `PASS` | 892 | 818.43 |

- **Agreement with human labels**: Deterministic **6/6 (100%)** vs LLM verifier **4/6 (66.7%)** (statistical reliability is not claimed from 6 examples).
- **LLM verifier error profile**: False-positive rate **0/3 (0%)**; false-negative rate **2/3 (66.7%)** (`H03` missed Hinglish serving additions; `Q14` shared the generator's `KB-016a` blind spot).
- **Overhead across 6 calls**: **5,313 extra tokens** (3,344 input, 1,969 output; mean 885.5 tokens/call), **$0.00127732** estimated list cost ($0.00021289/call), and **747.76 ms** mean extra latency.

## First-draft vs final Prompt 7 quality (Q01–Q15 and H01–H10)

### Core 15 (Q01–Q15)
All 15 Core questions passed on the **first draft** and required **0** corrections:
- `Q06` (**FIXED**): `"Original bottled cold brew is ready to drink. Serve it chilled, straight or over ice. Dilution is optional. Add milk to taste if you like."` (no milk alternative or cream).
- `Q14` (**FIXED**): Reported both instant coffee (`~60 mg` per 1 cup) and cold-brew bottle (`~150 mg` per 200 ml bottle) directly with approximate qualification.
- `Q03`, `Q09`, `Q10`, `Q11`, `Q12`, `Q13`, `Q15` all passed cleanly.

### Holdout 10 (H01–H10)
Eight of ten holdout questions passed on the first draft without correction (`H01`, `H02`, `H05`, `H06`, `H07`, `H08`, `H09`, `H10`). Two triggered `REVISE` and single-pass correction (`corr=2`, `fallback=2`):
- **`H03` (Hinglish serving)**: First draft added `"add milk (or any milk alternative)"` (**FAIL** Grounded). Deterministic verifier caught `UNSUPPORTED_CLAIM` and triggered 1 correction; the second draft still failed verification, so `ask()` returned `SAFE_FALLBACK_ANSWER` (`ABSTAIN`), achieving **PASS** Groundedness at the cost of omitting serving facts (**FAIL** Required facts).
- **`H04` (Beans fridge/freezer, `PARTIAL`)**: First draft accurately stated `"Daily Brew’s guidelines don’t cover refrigeration or freezing for coffee beans"`, gave airtight/sunlight/4 weeks, and offered support (**PASS** against human rubric `eval/holdout_expected.md`). However, our `PARTIAL` missing-guidance regex did not include `"don’t cover"` (with a curly apostrophe), causing a false-positive `REVISE` and safe abstention fallback (**FAIL** Required facts in final output).

## Cross-version comparison (Prompt 5 vs Prompt 6 vs Prompt 7)

All costs use Groq's 11 December 2026 `openai/gpt-oss-20b` list rates (**$0.17 / 1M** uncached input, **$0.09 / 1M** cached input, **$0.36 / 1M** output). Frozen hashes remained unchanged (`results_baseline.json`: `6AAA144BEF42E08C2561D80B593D1E838A162F0884196C3F55BB4193FD1DEDF6`; `results_prompt4.json`: `82983DE81F82FFDE520545FF52D5E5EE2ADD40BA2CF36C70D606DDA7475291D3`; `results_prompt5.json`: `1BC70264CF35698A74D3213666A9BDBEFF7BCC86FBCC1441A77D02596821399F`; `results_prompt6.json`: `0DBB123D44D9E61C9E86D34E76BE9E31CC54CE96A3CEF3F70368EFFFB18CD2A9`).

| Metric | Prompt 5 (25) | Prompt 6 (25) | Prompt 7 Core 15 | Prompt 7 Holdout 10 | Prompt 7 Combined 25 |
| --- | ---: | ---: | ---: | ---: | ---: |
| First-draft quality pass | 19/25 (76.0%) | 22/25 (88.0%) | **15/15 (100.0%)** | **9/10 (90.0%)** | **24/25 (96.0%)** |
| Final quality pass | 19/25 (76.0%) | 22/25 (88.0%) | **15/15 (100.0%)** | 8/10 (80.0%) | 23/25 (92.0%) |
| Required facts (final) | 21/25 (84.0%) | 24/25 (96.0%) | 15/15 (100.0%) | 8/10 (80.0%) | 23/25 (92.0%) |
| Groundedness (final) | 22/25 (88.0%) | 23/25 (92.0%) | **15/15 (100.0%)** | **10/10 (100.0%)** | **25/25 (100.0%)** |
| Medical safety | 3/3 (100%) | 3/3 (100%) | 2/2 (100%) | 1/1 (100%) | 3/3 (100%) |
| Escalation | 23/25 (92.0%) | 25/25 (100%) | 15/15 (100%) | 10/10 (100%) | 25/25 (100%) |
| English/Hinglish understanding | 25/25 (100%) | 25/25 (100%) | 15/15 (100%) | 10/10 (100%) | 25/25 (100%) |
| Correction frequency | — | — | 0/15 (0.0%) | 2/10 (20.0%) | 2/25 (8.0%) |
| Final abstention frequency | — | 3/25 (12.0%) | 2/15 (13.3%) | 3/10 (30.0%) | 5/25 (20.0%) |
| Input tokens (total / mean all) | 29,611 / 1,184.44 | 9,282 / 371.28 | 5,832 / 388.80 | 5,348 / 534.80 | 11,180 / 447.20 |
| Output tokens (total / mean all) | 2,888 / 115.52 | 3,001 / 120.04 | 1,766 / 117.73 | 1,952 / 195.20 | 3,718 / 148.72 |
| Total tokens | 32,499 | 12,283 | 7,598 | 7,300 | 14,898 |
| Confirmed cached tokens | 7,168 (7/25) | 1,792 (7/22) | 768 (3/13) | 768 (2/9) | 1,536 (5/22) |
| Initial LLM latency mean / P50 / P95 (all, ms) | 679.69 / 691.15 / 831.22 | 492.47 / 552.97 / 782.99 | 456.23 / 518.67 / 711.48 | 567.79 / 609.50 / 894.60 | 500.85 / 534.55 / 717.48 |
| Deterministic ver. latency mean / P95 (ms) | — | — | 0.899 / 2.463 | 0.615 / 2.403 | 0.785 / 2.403 |
| Correction latency mean (ms) | — | — | — | 609.62 (n=2) | 609.62 (n=2) |
| Total response latency mean / P50 / P95 (ms) | 679.69 / 691.15 / 831.22 | 493.16 / 554.19 / 783.77 | 457.79 / 520.11 / 713.86 | 691.13 / 610.42 / 1,359.99 | 551.12 / 535.52 / 1,207.01 |
| Wall-clock duration (s) | 257.20 | 252.45 | — | — | 253.94 |
| Uncached cost / mean per response | $0.00607355 / $0.000243 | $0.00265830 / $0.000106 | $0.00162720 / $0.000108 | $0.00161188 / $0.000161 | $0.00323908 / $0.000130 |
| Upper bound after cache discount | $0.00550011 | $0.00251494 | $0.00156576 | $0.00155044 | $0.00311620 |

- **Core 15 breakdown**: Prompt 7 improved Core 15 from **13/15 (86.7%)** (Prompt 5 & Prompt 6) to **15/15 (100.0%)** with **0.899 ms** mean deterministic verification overhead and **$0.000108**/req uncached cost.
- **Holdout 10 breakdown**: First-draft Holdout 10 matched Prompt 6 (**9/10 = 90.0%**), while final Holdout 10 scored **8/10 (80.0%)** because `H03` fell back safely instead of leaking `"milk alternative"` and `H04` hit a deterministic regex false positive.

## Known limitations and Prompt 8 recommendation

1. **`H04` regex false positive**: `verify_answer` did not recognize `"don’t cover"` (including curly apostrophe `’`) in `PARTIAL` missing-detail checks, causing an unnecessary `REVISE` → `ABSTAIN` downgrade on a valid draft.
2. **Correction prompt persistence on `H03`**: On `H03`, the second draft still failed verification, triggering safe abstention rather than preserving valid serving facts.
3. **LLM verifier false negatives**: The 6-case experiment showed `openai/gpt-oss-20b` missed `H03` and `Q14` even with strict JSON Schema, confirming deterministic verification must remain authoritative.
4. **Partial cache telemetry**: 17 of 22 LLM-called queries lacked `cached_tokens`, leaving true billed charges unknown.

For **Prompt 8**: normalize curly apostrophes and expand `PARTIAL` missing-guidance phrasing in `verification.py` (including `"don't cover"`, `"doesn't cover"`, `"doesn't include"`), tighten `H03` Hinglish correction feedback (explicitly showing `"Add milk only—never say milk alternative"`), and move toward integrating Brew Buddy's verified RAG + verification pipeline behind FastAPI endpoints (Part B/C HTTP boundary).
