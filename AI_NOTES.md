# Engineering evidence

Fill entries as events occur. Link to a diff, test, issue or review that supports each account.

| Entry | Observed proposal or behavior | Impact | Correction and verification |
| --- | --- | --- | --- |
| AI mistake 1 | Selected TestClient with HTTPX for the initial health test. | The first five-test run passed with a StarletteDeprecationWarning. | Switched to HTTPX ASGITransport with explicit lifespan. Verify with `python -m pytest -W error`. |
| AI mistake 2 | The first Groq request draft used `reasoning_format` for GPT-OSS. | The model-specific documentation identifies that parameter as unsupported. This was caught in review before a live call. | Switched to `include_reasoning: false` and checked the outbound payload in the transport test. [Groq reasoning parameters](https://console.groq.com/docs/reasoning) |
| AI mistake 3 | The draft live report counted seven cases requiring a referral or handoff. | This overstated escalation coverage even though the individual grades were correct. | Recounted the marked [rubric cases](eval/expected.md): Q08–Q12 and Q15 total six. Corrected the [report](docs/baseline-evaluation.md) before commit. |
| AI mistake 4 | Prompt 5 prompt compression replaced `"offer to connect the customer to the support team"` with `"offer support team review"` and shortened cross-entry constraints. | Live 25-question evaluation showed `Q11` lost the support connection offer (`"help you find the right resource"`), `Q03` bled `"dry"` storage from `KB-011`, and `H04` failed to abstain on bean refrigeration/freezing. | Graded strictly and recorded the Core 15 regressions (`13/15`) and Holdout 10 score (`6/10`) in [Prompt 5 evaluation](docs/prompt5-evaluation.md) rather than relaxing the rubric. |
| AI mistake 5 | Prompt 5 edits introduced an extra blank line in `__main__.py` imports and >88-character lines in `test_evaluation.py`. | `ruff check .` and `ruff format --check .` flagged 3 style/formatting issues during offline verification. | Fixed formatting and re-verified all 56 tests plus Ruff checks cleanly before running the live benchmark. |

## Independent engineering decision

Pending input from the engineer. Record the problem, alternatives considered, the engineer's choice and rationale, and evidence of the outcome.
