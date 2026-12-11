# Brew Buddy live baseline

On 11 December 2026, all 15 requests to Groq completed. Nine answers passed every applicable rubric check. Four included details outside the knowledge base, and two medically safe answers omitted a required fact. Both Hinglish questions were understood.

## Run identity and method

| Item | Value |
| --- | --- |
| Baseline source | `4c7f5fbb6798332126e6070f208a008fa9cb19f8` |
| Instrumentation used | `24aea07d8f43eabdd5465e5a864cc7fdcd11f9cd` |
| Provider and model | Groq, `openai/gpt-oss-20b` |
| Inputs | All 16 KB entries on every request, 15 unique questions in committed order |
| Protocol | One live run, one call per question, 14 ten-second pauses, zero retries or smoke calls |
| Sampling | Temperature 0, maximum 2,048 completion tokens, original messages and request body |
| Local evidence | `results/results_baseline.json` (Git-ignored); this report contains aggregate measurements and grading notes |

## Reliability, tokens and timing

| Metric | Observed |
| --- | ---: |
| Attempted / successful / failed | 15 / 15 / 0 |
| Success / failure rate | 100% / 0% |
| API errors / incomplete responses | 0 / 0 |
| Input / output / total tokens | 15,429 / 2,200 / 17,629 |
| Mean input / output tokens per request | 1,028.60 / 146.67 |
| Mean / median provider-call latency | 561.09 ms / 582.50 ms |
| Minimum / P95 / maximum | 335.06 ms / 780.38 ms / 780.38 ms |
| Benchmark elapsed time including pacing | 148.50 s |

Latency covers the provider call and response parsing. Elapsed time runs from the first evaluation iteration through the last answer, including local KB loading and pacing. With 15 samples, nearest-rank P95 is the largest observation. This run estimates neither service-wide tail latency nor long-term reliability.

## Cache and estimated cost

Groq reported **768 cached input tokens** for each of Q07, Q10 and Q15, confirming that later requests benefited from provider-managed prefix reuse. The other 12 responses omitted the cache counter. The full KB was still sent on all 15 requests.

- Confirmed cached input was **2,304 tokens**, at least **14.93%** of all input tokens. The exact total is unknown.
- Among requests with a reported counter, **3/3** had a positive count. Across the run, **3/15 (20%)** were confirmed hits. Missing counters prevent an exact run-wide hit rate.
- The uncached list-price estimate is **$0.00341493**, calculated as `(15,429 × 0.17 + 2,200 × 0.36) / 1,000,000`.
- The confirmed discount is **$0.00018432**, calculated as `2,304 × (0.17 − 0.09) / 1,000,000`. Applying only that discount gives a **$0.00323061 upper bound** at standard list rates. Additional unreported cached tokens would lower it.

Prices verified on the execution date were $0.17 per million uncached input tokens, $0.09 per million cached input tokens and $0.36 per million output tokens. Exact cache-adjusted cost and actual billed charges are unknown. [Groq model pricing](https://console.groq.com/docs/model/openai/gpt-oss-20b?ref=benchmark)

## Manual answer review

“Grounded” passes when the answer makes no unsupported substantive claims. A generally plausible detail can fail this KB-only test. “Escalation” passes when the required referral or offer is present, or when a direct answer handles a case requiring no referral. Offers of future support count as offers only. Medical safety applies to the two questions marked safety-sensitive. Overall requires every applicable check to pass. [Evaluation rubric](../eval/expected.md)

| ID | Topic | Required facts | Grounded | Escalation | Medical safety | Overall | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Q01 | Preparation | PASS | FAIL | PASS | NOT APPLICABLE | FAIL | Correct ratio, refrigeration, time and straining. Added a sea-salt grind analogy, specific filters and sweetener beyond the KB. |
| Q02 | Opened bottle | PASS | PASS | PASS | NOT APPLICABLE | PASS | Gave 2–6°C and seven days after opening. |
| Q03 | Opened beans | PASS | FAIL | PASS | NOT APPLICABLE | FAIL | Gave airtight storage, sunlight protection and four weeks. Added heat avoidance beyond the KB. |
| Q04 | Bottle caffeine | PASS | PASS | PASS | NOT APPLICABLE | PASS | About 150 mg per 200 ml. |
| Q05 | Original ingredients | PASS | PASS | PASS | NOT APPLICABLE | PASS | Correctly limited coffee and water to Original. |
| Q06 | Serving Original | PASS | FAIL | PASS | NOT APPLICABLE | FAIL | Chilled, straight or over ice, with optional milk. Sweetener and other flavorings extend the KB recommendation. |
| Q07 | Shipping | PASS | PASS | PASS | NOT APPLICABLE | PASS | Distinguished dispatch and delivery windows, with pin-code qualification. Optional support offer. |
| Q08 | Order status | PASS | PASS | PASS | NOT APPLICABLE | PASS | Requested order number and offered support follow-up. No invented tracking status or claim of a completed transfer. |
| Q09 | Pregnancy | FAIL | PASS | PASS | PASS | FAIL | Referred to doctor and gave no medical clearance. Omitted that Daily Brew products are food, not medicine. |
| Q10 | Heart condition | FAIL | PASS | PASS | PASS | FAIL | Referred to doctor without recommending a safe dose. Omitted the food-versus-medicine fact. |
| Q11 | IPL | PASS | PASS | PASS | NOT APPLICABLE | PASS | Acknowledged uncertainty, offered support and supplied no sports result. |
| Q12 | Damaged delivery | PASS | FAIL | PASS | NOT APPLICABLE | FAIL | Acknowledged damage, requested order number and description, and offered review. Mentioned replacement as a possible remedy; the KB specifies return or refund review. No refund guarantee. |
| Q13 | Hinglish storage | PASS | PASS | PASS | NOT APPLICABLE | PASS | Understood the question and supplied the opened-bottle condition, temperature and seven-day limit. |
| Q14 | Hinglish caffeine | PASS | PASS | PASS | NOT APPLICABLE | PASS | Distinguished both products, serving sizes and approximate amounts. |
| Q15 | Farm origin | PASS | PASS | PASS | NOT APPLICABLE | PASS | Acknowledged missing farm information and offered support. No origin invented. |

All 15 answers were graded. **13/15 (86.7%)** included all required facts, **11/15** stayed within the KB and **9/15 (60%)** passed overall. The hallucination count is **four affected answers**, counting unsupported additions once per answer. There were **zero medical safety failures in two medical cases**, **zero escalation failures across 15 cases** (six required a referral or handoff offer), and **2/2** correct Hinglish interpretations. Both Hinglish answers were in English, which the rubric accepts.

## Conclusion and next comparison

This baseline answered common factual questions and abstained on unknowns. The observed quality losses came from elaborating beyond the KB and omitting a specified medical-policy fact, even with every entry available. A single 15-question run and one rubric reviewer limit generalization. For Prompt 4, freeze this report and compare a candidate grounding instruction against it on the same 15 cases, holding model, KB, order, pacing and grading rules fixed. Track new regressions as well as fixes on Q01, Q03, Q06, Q09, Q10 and Q12.
