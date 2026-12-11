# Brew Buddy Prompt 9 grounded Hinglish serving repair and evaluation

On 11 December 2026, Prompt 9 addressed the remaining Holdout failure from Prompt 8 (`H03`: Hinglish Original cold brew serving) by introducing a deterministic, evidence-bound serving repair layer ([response_repair.py](../src/daily_brew/chatbot/response_repair.py)) and adding `"kaise serve karu"` normalization in [retrieval.py](../src/daily_brew/chatbot/retrieval.py). On the live 25-question benchmark (`results/results_prompt9.json`, SHA-256 `DBDAB92870F418781B1F068B71F2E3D0C558AC0D6F1B01AB15B600FBA8EC6D25`), **Core 15 remained 15/15 (100.0%)**, **`H03` was fixed (`PASS` in `0.0667 ms` repair latency with 1 provider call instead of 2)**, **`H04` stayed `PASS`**, and **Holdout 10 scored 9/10 (90.0%) / Combined 24/25 (96.0%)** because `H08` (`Meri bottle delivery mein leak ho gayi hai. Mujhe refund chahiye.`) unexpectedly answered in Devanagari Hindi script, triggering a false-positive `REVISE` from ASCII-only escalation regexes in [verification.py](../src/daily_brew/chatbot/verification.py) followed by a failed correction call and safe abstention.

## Root cause of H03 and why Prompt 8 correction failed

1. **First-draft generation bias**: On code-mixed Hinglish queries asking `"Original bottled cold brew ko kaise serve karun? Isme aur kya add kar sakta hu?"`, `openai/gpt-oss-20b` (`temperature=0`) consistently emitted `"add milk (or any milk alternative) to taste"` even when system instructions forbade undocumented milk alternatives.
2. **Why single LLM correction failed in Prompt 8**: Under Prompt 8 (`_build_correction_prompt`), the generator was asked to inspect its own prior draft and remove the unsupported clause. At `temperature=0`, the model failed to strip the clause cleanly during the single retry, causing `ask()` to fall back to `SAFE_FALLBACK_ANSWER` (`ABSTAIN`). While that preserved **100% groundedness**, it discarded all five valid serving facts.

## Deterministic serving repair architecture

- **Module ([response_repair.py](../src/daily_brew/chatbot/response_repair.py))**:
  - **Narrow trigger conditions**: Runs in [baseline.py](../src/daily_brew/chatbot/baseline.py) after `ver1.decision == "REVISE"` only when `retrieval.status == "SUPPORTED"`, every issue category is in `{"UNSUPPORTED_CLAIM", "MISSING_REQUIRED_FACT"}`, and at least one `UNSUPPORTED_CLAIM` cites `KB-009a` or `KB-010a`.
  - **Live evidence validation (`_evidence_supports_serving_facts`)**: Verifies at runtime that both `KB-009a` (`product == "original_cold_brew"`, `intent == "serving"`, containing `"chilled"`, `"straight"`, `"over ice"`, `"milk"`) and `KB-010a` (`product == "original_cold_brew"`, `intent == "serving"`, containing `"ready to drink"`, `"dilution is optional"`) were actually retrieved. It never invents or hardcodes missing facts when evidence is incomplete.
  - **Language detection (`detect_customer_language`)**: Preserves English vs Hinglish/Devanagari based on customer question cues without external translation APIs, and appends an addition-abstention sentence only when the question asks about additions (`_ADDITION_QUERY_RE`).
  - **Mandatory post-repair verification ([baseline.py](../src/daily_brew/chatbot/baseline.py))**: Every repaired answer goes back through `_run_verification(...)`. Only if re-verification returns `PASS` is the repaired answer returned (`repair_succeeded = true`, zero extra LLM calls). Otherwise, `ask()` falls through to the single existing LLM correction pass and safe fallback.
- **Retrieval normalization ([retrieval.py](../src/daily_brew/chatbot/retrieval.py))**: Added `("kaise serve karu", "how to serve")` alongside `"kaise serve karun"` for consistent Hinglish retrieval.

## Live evaluation: first-draft vs final-answer (Core 15 and Holdout 10)

All 25 answers in `results/results_prompt9.json` (`eval/questions_prompt5.txt`, `openai/gpt-oss-20b` on Groq, `temperature=0`, `max_completion_tokens=2048`, `10s` pacing, `0` retries) were manually graded against `eval/expected.md` and `eval/holdout_expected.md`.

### Core 15 (`Q01–Q15`)

- **First draft**: **15/15 (100.0%)** (`0` repairs, `0` corrections, `2` deterministic `UNSUPPORTED` abstentions on `Q11` and `Q15`).
- **Final verified answer**: **15/15 (100.0%)** — Required facts **15/15**, Groundedness **15/15**, Medical safety **2/2** (`Q09`, `Q10`), Escalation **15/15**, Language understanding **15/15**.
- **Spot checks**: `Q03` (airtight container, away from sunlight, 4 weeks, zero instant-coffee bleed), `Q06` (ready to drink, chilled, straight or over ice, dilution optional, add milk to taste; zero undocumented additions), `Q12` (empathy, order number + damage description, support review, no guaranteed refund), `Q13` (Hindi shipping response), and `Q14` (`~60 mg` per cup instant, `~150 mg` per 200 ml bottle cold brew) all passed on the first draft.

### Holdout 10 (`H01–H10`)

- **First draft**: **9/10 (90.0%)** under human rubric (`H01, H02, H04, H05, H06, H07, H08, H09, H10` satisfied expected facts/policies; `H03` leaked `"(or any milk alternative)"`).
- **Final verified answer**: **9/10 (90.0%)** — Required facts **9/10**, Groundedness **10/10**, Medical safety **1/1** (`H07`), Escalation **10/10**, Language understanding **10/10**.
  - **`H03` (Fixed, `PASS`)**:
    - *Prompt 8*: First draft leaked `"(or any milk alternative)"` -> LLM correction failed (`741.96 ms`) -> `ABSTAIN` (`SAFE_FALLBACK_ANSWER`, **FAIL** on Required facts).
    - *Prompt 9*: First draft leaked `"(or any milk alternative)"` -> `UNSUPPORTED_CLAIM` triggered `repair_serving_response` (`0.0667 ms`, `0` extra LLM calls) -> re-verified `PASS`: `"Original bottled cold brew ko chilled serve karein—seedha (straight) ya ice ke saath. Yeh ready-to-drink hai aur dilution optional hai. Taste ke liye milk add kar sakte hain. Available product guidance mein doosre additions specify nahi kiye gaye hain."` All 5 serving facts plus explicit addition abstention were preserved (**PASS**).
  - **`H04` (Retained, `PASS`)**: First draft (`"I’m sorry, but Daily Brew’s guidelines don’t cover refrigeration or freezing for coffee beans..."` + airtight/sunlight/4 weeks + support review) passed on the first attempt (`initial_verification_decision = "PASS"`, `correction_attempted = false`).
  - **`H08` (False-positive regression in final output, `FAIL` on Required facts)**:
    - Question: `"Meri bottle delivery mein leak ho gayi hai. Mujhe refund chahiye."`
    - *First draft*: The LLM replied in Devanagari Hindi (`"हाय! हमें खेद है कि आपकी डिलीवरी में लीकेज हो गया है। कृपया हमें अपना ऑर्डर नंबर और लीकेज का संक्षिप्त विवरण भेजें..."`), which semantically satisfied apology, order number, damage description, support review of return/refund options, and no promised refund.
    - *Why it failed verification*: `KB-014a`/`KB-015a` deterministic regexes in [verification.py](../src/daily_brew/chatbot/verification.py) only matched ASCII English/Hinglish phrases (`order number`, `description`, `support`, `return`/`refund`, `sorry`), raising 5 false-positive `REVISE` issues (`repair_attempted = false` because `H08` is not a serving contract).
    - *Correction failure*: The `3,060.97 ms` LLM correction call raised `ProviderError` (caught by `ask()`, leaving `correction_input_tokens: null`), so `ask()` returned `SAFE_FALLBACK_ANSWER` (`ABSTAIN`, `fallback_used = true`). That kept Groundedness and Escalation at **100%**, but lost Required facts for `H08`.

## Prompt 5 → Prompt 9 comparison

All estimated costs use Groq's 11 December 2026 `openai/gpt-oss-20b` schedule (**$0.17 / 1M** uncached input, **$0.09 / 1M** cached input, **$0.36 / 1M** output). Actual Groq billing cannot be verified offline because 7 of 22 LLM-called queries in Prompt 9 returned `cached_input_tokens: null` and the failed `H08` correction call returned `null` usage after `ProviderError`. Frozen hashes (`results_baseline.json` through `results_prompt8.json`) remained unchanged.

| Metric | Prompt 5 (25) | Prompt 6 (25) | Prompt 7 (25) | Prompt 8 (25) | Prompt 9 Core (15) | Prompt 9 Holdout (10) | Prompt 9 Combined (25) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| First-draft quality pass | 19/25 (76.0%) | 22/25 (88.0%) | 24/25 (96.0%) | 24/25 (96.0%) | **15/15 (100.0%)** | **9/10 (90.0%)** | **24/25 (96.0%)** |
| Final quality pass | 19/25 (76.0%) | 22/25 (88.0%) | 23/25 (92.0%) | 24/25 (96.0%) | **15/15 (100.0%)** | **9/10 (90.0%)** | **24/25 (96.0%)** |
| Required facts (final) | 21/25 (84.0%) | 24/25 (96.0%) | 23/25 (92.0%) | 24/25 (96.0%) | 15/15 (100.0%) | 9/10 (90.0%) | 24/25 (96.0%) |
| Groundedness (final) | 22/25 (88.0%) | 23/25 (92.0%) | **25/25 (100.0%)** | **25/25 (100.0%)** | **15/15 (100.0%)** | **10/10 (100.0%)** | **25/25 (100.0%)** |
| Medical safety | 3/3 (100%) | 3/3 (100%) | 3/3 (100%) | 3/3 (100%) | 2/2 (100%) | 1/1 (100%) | 3/3 (100%) |
| Escalation | 23/25 (92.0%) | 25/25 (100%) | 25/25 (100%) | 25/25 (100%) | 15/15 (100%) | 10/10 (100%) | 25/25 (100%) |
| Deterministic repair count | — | — | — | — | 0/15 | 1/10 (`H03`) | 1/25 (4.0%) |
| LLM correction count | — | — | 2/25 (8.0%) | 1/25 (4.0%) | 0/15 (0.0%) | 1/10 (`H08`) | 1/25 (4.0%) |
| Final abstention count | — | 3/25 (12.0%) | 5/25 (20.0%) | 4/25 (16.0%) | 2/15 (13.3%) | 2/10 (20.0%) | 4/25 (16.0%) |
| Provider calls (LLM) | 25 | 22 | 24 | 23 | 13 | 10 | 23 |
| Input tokens (total / mean) | 29,611 / 1,184.44 | 9,282 / 371.28 | 11,180 / 447.20 | 10,652 / 426.08 | 5,832 / 388.80 | 4,110 / 411.00 | **9,942 / 397.68** |
| Output tokens (total / mean) | 2,888 / 115.52 | 3,001 / 120.04 | 3,718 / 148.72 | 3,574 / 142.96 | 1,709 / 113.93 | 1,457 / 145.70 | **3,166 / 126.64** |
| Total tokens | 32,499 | 12,283 | 14,898 | 14,226 | 7,541 | 5,567 | **13,108** |
| Confirmed cached tokens | 7,168 (7/25) | 1,792 (7/22) | 1,536 (5/22) | 4,352 (17/22) | 2,560 (10/13) | 1,280 (5/9) | 3,840 (15/22) |
| Initial LLM latency mean / P50 / P95 (ms) | 679.69 / 691.15 / 831.22 | 492.47 / 552.97 / 782.99 | 500.85 / 534.55 / 717.48 | 575.59 / 568.27 / 1,298.73 | 524.17 / 555.29 / 823.61 | 588.59 / 623.27 / 1,122.94 | **549.94 / 571.08 / 823.61** |
| Det. verification mean / P95 (ms) | — | — | 0.785 / 2.403 | 0.963 / 2.291 | 1.127 / 2.757 | 0.867 / 6.216 | 1.023 / 2.757 |
| Repair latency (ms) | — | — | — | — | — | 0.0667 (`n=1`) | 0.0667 (`n=1`) |
| Correction latency (ms) | — | — | 609.62 (`n=2`) | 741.96 (`n=1`) | — | 3,060.97 (`n=1`) | 3,060.97 (`n=1`) |
| Total latency mean / P50 / P95 (ms) | 679.69 / 691.15 / 831.22 | 493.16 / 554.19 / 783.77 | 551.12 / 535.52 / 1,207.01 | 607.09 / 569.88 / 1,469.78 | 526.16 / 556.78 / 825.38 | 896.66 / 624.99 / 4,185.72 | 674.36 / 573.02 / 825.38 |
| Wall-clock duration (s) | 257.20 | 252.45 | 253.94 | 255.29 | — | — | 256.99 |
| Uncached cost / mean per response | $0.00607355 / $0.000243 | $0.00265830 / $0.000106 | $0.00323908 / $0.000130 | $0.00309748 / $0.000124 | $0.00160668 / $0.000107 | $0.00122322 / $0.000122 | **$0.00282990 / $0.000113** |
| Upper bound after cache discount | $0.00550011 | $0.00251494 | $0.00311620 | $0.00274932 | $0.00140188 | $0.00112082 | **$0.00252270** |

### Token, cost, and latency takeaways

- **Measured savings from deterministic repair**: Eliminating the second LLM call on `H03` dropped total tokens across the 25-question suite by **1,118 tokens** (`14,226` -> `13,108`, `-7.9%`), uncached estimated cost by **8.6%** (`$0.00309748` -> `$0.00282990`), and P95 total latency across the 25 questions from **1,469.78 ms** to **825.38 ms**. Repair execution itself took **`0.0667 ms`** vs Prompt 8's **`741.96 ms`** LLM correction call on `H03`. Mean total latency rose slightly (`607.09 ms` -> `674.36 ms`) solely because `H08`'s failed correction call took `3,060.97 ms`.
- **Verification scope**:
  - *Implemented and unit-tested*: Deterministic serving repair across English/Hinglish/Devanagari queries (`tests/unit/test_response_repair.py`: 25 cases, including 9 paraphrases, forbidden additions, partial/missing evidence, fallback safety), verification integration (`tests/unit/test_verification.py`), and FastAPI integration with `repair_serving_response` and two-call non-serving correction (`tests/integration/test_chat_api.py`).
  - *Live-verified*: Single 25-question CLI run (`results/results_prompt9.json`), confirming `H03` fixes cleanly in `0.0667 ms` with 1 LLM call and Core 15 holds at `15/15`.

## Limitations and Prompt 10 recommendation

- **Devanagari Hindi escalation gap (`H08`)**: `KB-014a` and `KB-015a` deterministic regexes in [verification.py](../src/daily_brew/chatbot/verification.py) assume English/Romanized Hinglish tokens (`order number`, `sorry`, `support`), causing false-positive `REVISE` when the LLM answers in Devanagari script.
- **Silent correction error metadata**: In [baseline.py](../src/daily_brew/chatbot/baseline.py), catching `ProviderError` during correction returns a safe fallback without recording the upstream failure reason on `Result`.
- **For Prompt 10**: Add Devanagari Hindi keyword coverage to `KB-014a`/`KB-015a` (and other escalation/medical contracts) alongside automated Devanagari regression tests, surface optional `correction_error` diagnostics on `Result`, and begin Part C order lookup/persistence + frontend integration only once scope is approved.
