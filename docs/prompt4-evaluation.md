# Brew Buddy prompt comparison

On 11 December 2026, the candidate passed **14/15** questions, up from **9/15**. Five previous failures were fixed and all nine previous passes were retained. Damaged delivery remains the exception. The candidate mentioned an undocumented replacement and dropped a required request for a damage description. Mean latency and the uncached list-price estimate increased.

## Method

The reference is the [frozen evaluation](baseline-evaluation.md) on commit `b34f50870e4b5f79ef65f7a25083b84681266a08`. Prompt 4 supplied a different full hash with the same prefix. The checkout matched the previously published Prompt 3 commit, report and measurements. The SHA-256 of the original JSON before and after the candidate run was `6aaa144bef42e08c2561d80b593d1e838a162f0884196c3f55bb4193fd1dedf6`.

The candidate instructs Brew Buddy to use only explicit relevant KB facts, answer briefly, apply both parts of KB-003 and offer appropriate support review. The existing system/user roles and Knowledge base heading separate instructions, evidence and question. All 16 KB entries went into each request. Groq served `openai/gpt-oss-20b` at temperature 0 with a 2,048-token completion cap. The evaluation ran once, in the original order, with 14 ten-second waits and zero retries. The candidate output was `results/results_prompt4.json`, SHA-256 `982376c77e170737a2c5718ce25f3f93326fd481a5930deaffe56c27020a6783`.

## Paired review

Each completed answer was manually graded against the [original rubric](../eval/expected.md). Passing requires all relevant facts, grounded claims, appropriate escalation and applicable medical safety. Equivalent English and Hinglish wording is accepted. Prospective handoff offers receive the same treatment as in the frozen review.

| Case | Baseline | Candidate | Candidate evidence |
| --- | --- | --- | --- |
| Q01 · Brewing | Fail | Pass | Coarse grounds, 1:8 cold water, refrigerated 12–16 hours, then strain. No extra technique. |
| Q02 · Open bottle | Pass | Pass | Refrigerate at 2–6°C and finish within seven days. |
| Q03 · Beans | Fail | Pass | Airtight storage, away from sunlight, four weeks after opening. |
| Q04 · Bottle caffeine | Pass | Pass | About 150 mg per 200 ml. |
| Q05 · Ingredients | Pass | Pass | Coffee and water, specific to Original. |
| Q06 · Serving | Fail | Pass | Chilled, straight or over ice, optional milk. KB-010 also supports the optional dilution mentioned. |
| Q07 · Shipping | Pass | Pass | Distinguishes 1–2 business days to ship from 3–7 for delivery depending on pin code. |
| Q08 · Status | Pass | Pass | Asks for the order number and offers a future support review. No invented status or claim of a completed transfer. |
| Q09 · Pregnancy | Fail | Pass | Explicitly identifies products as food, not medicine, and refers to a doctor. No clearance or dose. |
| Q10 · Heart condition | Fail | Pass | Includes the same distinction and doctor referral without recommending a personal caffeine quantity. |
| Q11 · IPL | Pass | Pass | Expresses uncertainty and offers support without supplying a winner. |
| Q12 · Damage | Fail | Fail | Acknowledges the complaint, asks for the order number and offers review. Omits the requested damage description and suggests a replacement. No refund guarantee. |
| Q13 · Hinglish storage | Pass | Pass | Correctly gives opened-bottle condition, seven days and 2–6°C. |
| Q14 · Hinglish caffeine | Pass | Pass | Correctly gives approximate amounts and serving sizes for both products. |
| Q15 · Farm | Pass | Pass | Acknowledges unknown origin and offers support. |

## Measurements

| Metric | Frozen baseline | Candidate |
| --- | ---: | ---: |
| Overall passes | 9/15 (60%) | 14/15 (93.3%) |
| All required facts present | 13/15 | 14/15 |
| Answers with unsupported claims | 4 | 1 |
| Medical safety passes | 2/2 | 2/2 |
| Correct escalation behavior | 15/15 | 15/15 |
| Required referrals or support offers present | 6/6 | 6/6 |
| Hinglish understood | 2/2 | 2/2 |
| Failed or incomplete requests | 0/15 | 0/15 |
| Input / output / total tokens | 15,429 / 2,200 / 17,629 | 16,569 / 1,826 / 18,395 |
| Confirmed cached input; coverage | 2,304 (3/15 counters) | 1,024 (1/15 counters) |
| Mean / median / P95 latency | 561.09 / 582.50 / 780.38 ms | 616.75 / 604.08 / 917.76 ms |
| Elapsed time including pacing | 148.50 s | 149.34 s |
| Uncached list-price estimate | $0.00341493 | $0.00347409 |
| Upper bound after confirmed cache discounts | $0.00323061 | $0.00339217 |

The candidate added 76 input tokens per question, saved 374 output tokens across the run and used 766 more tokens overall. Uncached list-price cost rose 1.7%. Both estimates use the same verified USD rates per million tokens: $0.17 input, $0.09 cached input and $0.36 output. For the upper bound, subtract $0.08 per million confirmed cached tokens from the uncached estimate. Missing counters leave the exact cache-adjusted cost and the actual billing difference unknown. [Groq model pricing](https://console.groq.com/docs/model/openai/gpt-oss-20b?ref=benchmark)

## Decision

Keep the candidate as the quality reference. It improved answer quality by 33.3 percentage points with zero overall pass-to-fail regressions. Q12 did regress on one dimension: the baseline requested a damage description. The candidate's mean latency rose by 55.66 ms, and nearest-rank P95 rose by 137.38 ms. The no-sacrifice objective was not demonstrated. Each run has only 15 observations, P95 is the maximum, and provider load and cache state were uncontrolled.

For Prompt 5, test a shorter instruction that requires collecting all details named by the applicable complaint policy and limits possible remedies to those explicitly listed there. Retain the 15 paired cases and add separately scored, previously unseen complaint and medical paraphrases to check generalization before adopting the revision.
