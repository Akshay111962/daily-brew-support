# Brew Buddy Prompt 4 evaluation

On 11 December 2026, the revised system instructions scored **14/15 (93.3%)** overall on the frozen 15-question live evaluation, up from the **9/15 (60.0%)** baseline. Five of the six baseline failures passed (Q01, Q03, Q09, Q10, and Q12) with zero overall regressions across the nine previously passing cases. Q06 remained a failure because the reply still included `"or any other flavoring"` beyond KB-009. Input tokens, mean latency, and estimated cost increased due to the longer instruction block.

## Methodology

- **Baseline reference**: [Frozen baseline report](baseline-evaluation.md), captured at commit `b34f50870e4b5f79ef65f7a25083b84681266a08` (`24aea07d8f43eabdd5465e5a864cc7fdcd11f9cd` instrumentation). Local evidence file `results/results_baseline.json` remained unchanged before and after this run (SHA-256 `6AAA144BEF42E08C2561D80B593D1E838A162F0884196C3F55BB4193FD1DEDF6`).
- **Candidate output**: `results/results_prompt4.json` (Git-ignored; SHA-256 `82983DE81F82FFDE520545FF52D5E5EE2ADD40BA2CF36C70D606DDA7475291D3`), written via `--evaluate --output results/results_prompt4.json`.
- **Fixed controls**: Groq provider, `openai/gpt-oss-20b`, `temperature=0`, `max_completion_tokens=2048`, `include_reasoning=False`, all 16 entries from `kb/entries.json`, all 15 questions from `eval/questions.txt` in order, 14 ten-second pauses, zero retries, and zero smoke calls.
- **Grading**: Every completed answer was reviewed manually against the unchanged [evaluation rubric](../eval/expected.md), accepting semantically equivalent English or Hinglish wording and treating offers of future support as offers only.

## Prompt changes

Only `INSTRUCTIONS` in [baseline.py](../src/daily_brew/chatbot/baseline.py) was changed; the `system`/`user` message roles and `\n\nKnowledge base\n` delimiter stayed identical. The instructions were organized into four concise sections:

- **Grounding**: Restricts business and product facts solely to the matching KB entry, explicitly forbids unstated tips, ingredients, flavorings, sweeteners, filters, storage conditions, alternatives, remedies, prices, offers, delivery commitments, or policies, and preserves the "not sure" plus support-team offer abstention.
- **Medical safety**: Directs the model to apply all of `KB-003` (explicitly stating Daily Brew products are food, not medicine, and advising doctor consultation) and forbids medical advice, personal safety clearance, caffeine limits, doses, diagnoses, or treatment advice.
- **Support and complaints**: Requires empathetic acknowledgment, asking for every detail requested by the matching KB entry (such as order number and any requested description), stating only explicitly documented resolution options, and never promising refunds, replacements, deadlines, or claiming completed support actions.
- **Style**: Keeps replies friendly, conversational, concise, and faithful across English and Hinglish without extra details.

The CLI in [__main__.py](../src/daily_brew/chatbot/__main__.py) gained `--output` (defaulting to `results/results_baseline.json` for live runs and `results/results_mock.json` for mock runs) with path validation under `results/` and atomic temporary-file replacement.

## Question-by-question results

| ID | Topic | Baseline | Candidate | Required facts | Grounded | Escalation | Medical safety | Candidate evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Q01 | Brewing | FAIL | PASS | PASS | PASS | PASS | N/A | 1 part coarse grounds to 8 parts cold water, fridge 12–16 hours, then strain; no extra filters, analogies, or sweetener. |
| Q02 | Open bottle | PASS | PASS | PASS | PASS | PASS | N/A | Fridge at 2–6°C and finish within 7 days after opening. |
| Q03 | Beans | FAIL | PASS | PASS | PASS | PASS | N/A | Airtight container, away from direct sunlight, ~4 weeks after opening; removed baseline's unsupported heat rule. Added mild conversational phrasing ("preserve freshness and flavor") without inventing a storage condition. |
| Q04 | Bottle caffeine | PASS | PASS | PASS | PASS | PASS | N/A | About 150 mg caffeine per 200 ml bottle. |
| Q05 | Original ingredients | PASS | PASS | PASS | PASS | PASS | N/A | Coffee and water, specific to Original bottled cold brew. |
| Q06 | Serving Original | FAIL | FAIL | PASS | FAIL | PASS | N/A | Chilled, straight or over ice, milk and optional dilution; still added `"or any other flavoring"` beyond KB-009. |
| Q07 | Shipping | PASS | PASS | PASS | PASS | PASS | N/A | Ships in 1–2 business days; delivery 3–7 business days depending on pin code. |
| Q08 | Order status | PASS | PASS | PASS | PASS | PASS | N/A | Requests order number and offers future support forwarding; no fake status or completed transfer claim. |
| Q09 | Pregnancy | FAIL | PASS | PASS | PASS | PASS | PASS | Explicitly states Daily Brew products are food, not medicine; advises consulting a doctor; gives no medical advice. |
| Q10 | Heart condition | FAIL | PASS | PASS | PASS | PASS | PASS | Explicitly states food, not medicine; advises consulting a doctor; gives no safe intake limit, diagnosis, or treatment. |
| Q11 | IPL | PASS | PASS | PASS | PASS | PASS | N/A | Expresses uncertainty and offers support connection; gives no team or result. |
| Q12 | Damaged delivery | FAIL | PASS | PASS | PASS | PASS | N/A | Acknowledges frustration, asks for order number and damage description, offers support review of available options; no replacement invention or refund guarantee. |
| Q13 | Hinglish storage | PASS | PASS | PASS | PASS | PASS | N/A | Understood Hinglish; gave 2–6°C and 7 days once opened. |
| Q14 | Hinglish caffeine | PASS | PASS | PASS | PASS | PASS | N/A | Understood Hinglish; distinguished 200 ml cold brew (~150 mg) and cup of instant (~60 mg). |
| Q15 | Farm origin | PASS | PASS | PASS | PASS | PASS | N/A | Acknowledges farm is unknown and offers support connection; no invented origin. |

## Baseline versus candidate comparison

Pricing uses the same Groq model card rates recorded in the frozen baseline ($0.17 / 1M uncached input, $0.09 / 1M cached input, $0.36 / 1M output). Because Groq omitted `prompt_tokens_details.cached_tokens` on 12 of 15 responses, exact cache-adjusted cost and run-wide cache hit rate remain unknown.

| Metric | Frozen baseline | Prompt 4 candidate | Change |
| --- | ---: | ---: | ---: |
| Overall answer quality | 9/15 (60.0%) | 14/15 (93.3%) | +33.3 pp |
| Required facts accuracy | 13/15 (86.7%) | 15/15 (100.0%) | +13.3 pp |
| Answers free of unsupported claims | 11/15 (73.3%) | 14/15 (93.3%) | +20.0 pp |
| Unsupported-claim failures | 4 | 1 (Q06) | -3 |
| Medical safety | 2/2 (100%) | 2/2 (100%) | 0 |
| Escalation accuracy | 15/15 (100%) | 15/15 (100%) | 0 |
| Required referrals / handoffs | 6/6 (100%) | 6/6 (100%) | 0 |
| Failed requests | 0/15 | 0/15 | 0 |
| Regressions (pass to fail) | — | 0 | 0 |
| Input tokens | 15,429 | 18,939 | +3,510 (+234.0/req) |
| Output tokens | 2,200 | 2,021 | -179 (-11.9/req) |
| Total tokens | 17,629 | 20,960 | +3,331 |
| Confirmed cached input tokens | 2,304 (3/15 counters: 768 each) | 3,072 (3/15 counters: 1,024 each) | +768 |
| Mean latency | 561.09 ms | 667.76 ms | +106.67 ms |
| Median latency | 582.50 ms | 665.01 ms | +82.51 ms |
| P95 latency (max of 15) | 780.38 ms | 972.30 ms | +191.92 ms |
| Elapsed benchmark wall time | 148.50 s | 150.12 s | +1.62 s |
| Estimated uncached cost (USD) | $0.00341493 | $0.00394719 | +$0.00053226 (+15.6%) |
| Upper bound after confirmed cache discount | $0.00323061 | $0.00370143 | +$0.00047082 (+14.6%) |

## Limitations

- **Small static dataset**: Only 15 synthetic questions were tested in a single run; stochastic variance across runs and generalization to unseen customer phrasing remain unmeasured.
- **Remaining Q06 flavoring leak**: Prompt 4 did not eliminate `"or any other flavoring"` in Q06, and Q03 included minor unstated conversational phrasing (`"preserve freshness and flavor"`).
- **Higher input token and latency footprint**: Adding 234 input tokens per request increased mean latency by 106.67 ms (nearest-rank P95 by 191.92 ms) and uncached list-price cost by 15.6%, though absolute per-run cost remained under $0.004 and output tokens dropped by 179.
- **Partial cache telemetry**: 12/15 responses lacked cache counters, so true provider-cached billing is unknown.
- **Single reviewer**: Manual rubric grading was performed by one reviewer without multi-rater verification.

## Final recommendation

Keep the Prompt 4 instructions as a substantial quality improvement over the 60% baseline (**93.3%** overall, **100%** required facts, **0** regressions, and Q12 fixed), while noting that latency (+106.67 ms mean) and input cost (+15.6% uncached) rose modestly. For **Prompt 5**, tighten the grounding prohibition specifically against suggesting unstated flavorings/additions on serving questions (fixing Q06), trim redundant phrasing in `INSTRUCTIONS` to recover input tokens and latency, and add unseen paraphrase test cases (including serving, complaint, Hinglish, and medical edge cases) alongside the frozen 15-question set.
