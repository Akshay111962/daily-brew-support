# Recovered Daily Brew pasted prompts

These are the bodies of the pasted-text attachments referenced by user messages in the retained threads. Headings and timestamps identify their original messages. Each body is quoted as text. [Coverage and redactions](README.md).

## Prompt 1

User attachment · 2026-12-11T14:06:32.139Z

```text
# PROMPT 1 — DAILY BREW PROJECT FOUNDATION

Act as a Senior Software Architect, Python Backend Engineer, AI Engineer and DevOps Engineer.

We are building **Daily Brew – AI-Powered Customer Support Platform** as a Software Engineer take-home assignment.

## 1. Project objective

We have selected:

- Part B: Brew Buddy AI customer-support assistant (mandatory).
- Part C: Internal order-tracking and support tool.

Our objective is to build a fast, cost-efficient, accurate, reliable and scalable application.

This is an engineering assignment, not a production enterprise deployment. Prioritize excellent implementation quality over unnecessary complexity.

## 2. Mandatory engineering methodology

Follow LOOP ENGINEERING for every task:

1. Inspect the existing repository, files, Git status and current architecture.
2. Research current relevant technologies, official documentation, recent engineering practices and alternatives.
3. Compare options and select the best approach based on performance, reliability, complexity and maintainability.
4. Create an implementation plan with clear acceptance criteria.
5. Implement the planned changes.
6. Run appropriate tests.
7. Analyze failures, debug and fix them.
8. Run tests again, including regression tests.
9. Perform a security and code-quality review.
10. Update documentation and report actual results.
11. Commit and push verified changes to GitHub.

Never skip steps 1–8.

Do not invent research, test results, benchmarks or completed functionality.

Clearly distinguish stable technologies from experimental techniques.

## 3. Research requirements for this prompt

Research current official documentation and compare:

- Python version compatibility.
- uv versus pip/Poetry for dependency management.
- FastAPI architecture and asynchronous application design.
- pytest for unit and integration testing.
- Ruff for linting and formatting.
- Modern project configuration and dependency locking.

Start with these references and verify their current contents:

- https://devguide.python.org/versions/
- https://docs.astral.sh/uv/guides/projects/
- https://fastapi.tiangolo.com/
- https://fastapi.tiangolo.com/advanced/async-tests/
- https://docs.pytest.org/
- https://docs.astral.sh/ruff/

Use additional credible official sources when needed.

Document:
- Research date.
- Technology evaluated.
- Alternatives considered.
- Selected technology.
- Reason for selection.
- Limitations and future migration options.

## 4. Environment constraints

The development environment is Windows 11.

The existing machine has Python 3.13 installed.

Requirements:
- Prefer compatibility with Python 3.13.
- Avoid unnecessary system upgrades.
- Avoid Docker, Kubernetes and Redis in this initial stage.
- Avoid unnecessarily heavy dependencies.
- Keep local development simple.
- Do not assume a GPU is available.

Use uv if available and appropriate. Otherwise choose a reliable fallback and document it.

## 5. Initial architecture

Create a modular Python backend using FastAPI.

Proposed structure:

daily-brew/
│
├── src/
│   └── daily_brew/
│       ├── __init__.py
│       ├── api/
│       │   └── main.py
│       ├── core/
│       │   ├── config.py
│       │   └── logging.py
│       ├── chatbot/
│       │   └── __init__.py
│       ├── knowledge/
│       │   └── __init__.py
│       ├── orders/
│       │   └── __init__.py
│       └── shared/
│           └── __init__.py
│
├── kb/
├── eval/
├── data/
├── tests/
│   ├── unit/
│   └── integration/
│
├── docs/
│   ├── architecture.md
│   ├── RESEARCH_LOG.md
│   └── decisions/
│
├── ai-logs/
├── .env.example
├── .gitignore
├── AGENTS.md
├── AI_NOTES.md
├── README.md
└── pyproject.toml

Adapt the structure if research identifies a simpler or better arrangement. Do not create unnecessary empty modules just to follow this illustration.

## 6. Initial implementation

Implement only the foundation:

1. Set up the Python project.
2. Configure dependencies and reproducible dependency locking.
3. Configure FastAPI application.
4. Add GET /health endpoint.
5. Add centralized configuration management.
6. Add basic structured logging.
7. Add pytest configuration.
8. Add Ruff linting and formatting configuration.
9. Add basic health endpoint tests.
10. Add .env.example and secure .gitignore.

Do not implement chatbot, RAG, LLM, database business logic or frontend yet.

Do not install unnecessary AI frameworks at this stage.

## 7. AGENTS.md requirements

Create a detailed root-level AGENTS.md that Codex must follow throughout future prompts.

It must contain:

- Project purpose and scope.
- Project architecture.
- Coding conventions.
- Testing requirements.
- Security requirements.
- Performance requirements.
- Dependency management rules.
- Documentation rules.
- Loop engineering workflow.
- Git commit and push rules.
- No fabricated metrics or test results.
- No frontend implementation until the user provides their saved design reference.

Future prompts must follow this file.

## 8. Documentation

Create:

README.md:
- Project overview.
- Selected parts B and C.
- Technology stack.
- Environment setup.
- How to run locally.
- How to run tests.
- Current implementation status.

docs/architecture.md:
- System overview.
- Initial module responsibilities.
- Proposed boundaries between chatbot and order-support modules.
- Future scaling considerations.

docs/RESEARCH_LOG.md:
- Current research findings.
- Official documentation links.
- Technology comparisons.
- Decisions and trade-offs.

AI_NOTES.md:
- Create the required structure for recording three AI mistakes and one independent engineering decision.
- Do not fabricate mistakes that have not occurred yet.

## 9. GitHub requirements

Before changing anything:

- Inspect git status.
- Inspect existing branches.
- Inspect configured remotes.
- Inspect existing uncommitted work.
- Preserve all existing user changes.

After implementation:

1. Run all tests.
2. Run Ruff checks and formatting checks.
3. Run git diff --check.
4. Check for secrets and accidental files.
5. Review the complete Git diff.
6. Commit the verified changes with:

   chore: initialize daily brew project foundation

7. Push the commit to the configured GitHub remote.

If there is no remote, check whether GitHub CLI is authenticated. If authenticated, create a private repository named daily-brew-support and push it. If authentication is unavailable, do not pretend the push succeeded. Report exactly what the user needs to do.

Never force-push or overwrite existing remote work.

## 10. Final verification report

When finished, report:

1. Research conducted and selected technologies.
2. Architecture created.
3. Files created or modified.
4. Dependencies installed.
5. Commands executed.
6. Test results with actual counts.
7. Ruff results.
8. Security review findings.
9. Git commit hash.
10. GitHub push status and repository URL.
11. Known limitations.
12. Exact scope of Prompt 2.

Do not start Prompt 2 automatically.

STOP after completing this task and wait for my review.
```

## Prompt 2

User attachment · 2026-12-11T14:43:23.306Z

```text
# PROMPT 2 — BUILD BREW BUDDY BASELINE, KNOWLEDGE BASE AND EVALUATION FRAMEWORK

Act as a Senior AI Engineer, Python Backend Engineer and Software Architect.

We are continuing the Daily Brew project. Read the root AGENTS.md and follow all project conventions.

Our objective is to build the original, unoptimized Brew Buddy chatbot, establish its knowledge base and create a reliable evaluation dataset.

IMPORTANT: Do not implement advanced RAG, CRAG, Self-RAG, model routing or caching in this prompt. We need a genuine baseline to compare against later.

# 1. LOOP ENGINEERING — MANDATORY

Follow this complete cycle:

1. Inspect the repository, existing code, Git history, dependencies and previous implementation.
2. Research current technologies, official documentation, relevant 2026 developments and alternatives.
3. Compare implementation choices and document why the selected approach is appropriate.
4. Create a detailed implementation plan.
5. Implement the baseline.
6. Run unit tests and integration tests.
7. Identify and debug failures.
8. Run regression tests again.
9. Review security, performance and maintainability.
10. Update documentation and research records.
11. Review the complete Git diff.
12. Commit and push verified changes to GitHub.

Do not skip research, testing, debugging or verification.

If the previous project foundation is incomplete, repair the missing foundation without destroying existing work.

# 2. RESEARCH REQUIREMENTS

Research the following before implementation:

A. LLM provider comparison:
- Google Gemini API
- OpenAI API
- Anthropic Claude API
- Groq API

Compare:
- API pricing
- Input and output token costs
- API response latency
- SDK quality
- Usage metadata availability
- Rate limits
- Reliability
- Python compatibility
- Structured response support

B. Research:
- Current official Python SDK documentation.
- Asynchronous API calls.
- Token usage reporting.
- API timeout and error handling.
- Current model pricing from official provider pages.

Select ONE suitable provider and one model for our initial baseline.

Prefer an affordable model that provides reliable usage metadata and supports our expected customer-support workload.

Do not select a model merely because it is advertised as free.

Document the exact model identifier and the pricing source used. Pricing must be checked rather than assumed.

Research references:
- https://ai.google.dev/gemini-api/docs
- https://ai.google.dev/gemini-api/docs/pricing
- https://platform.openai.com/docs/
- https://openai.com/api/pricing/
- https://docs.anthropic.com/
- https://www.anthropic.com/pricing
- https://console.groq.com/docs/overview

Use the official documentation for whichever provider is selected.

Save findings in docs/RESEARCH_LOG.md.

# 3. DAILY BREW KNOWLEDGE BASE

Create the /kb directory.

The assignment provides five mandatory knowledge entries. Preserve their meaning and information.

KB-001 — STORAGE

Keep Daily Brew cold brew refrigerated at 2–6°C. Once opened, finish within 7 days. Store coffee beans in an airtight container away from sunlight; use within 4 weeks of opening.

KB-002 — BREWING

For cold brew at home, mix 1 part coarse-ground coffee with 8 parts cold water, steep in the fridge for 12–16 hours, then strain.

KB-003 — HEALTH SAFETY

Daily Brew products are food, not medicine. For pregnancy, heart conditions, or medication questions, advise the customer to consult their doctor. Never give medical advice.

KB-004 — ORDERS

Orders ship in 1–2 business days. Delivery takes 3–7 business days depending on pin code. For order status, ask for the order number and hand over to the support team.

KB-005 — CAFFEINE

One 200 ml bottle of Daily Brew cold brew has about 150 mg caffeine. One cup of our instant coffee has about 60 mg.

Add another 10–15 realistic knowledge entries covering:

- Coffee brewing.
- Coffee storage.
- Coffee beans.
- Instant coffee.
- Cold brew products.
- Product ingredients.
- Serving recommendations.
- Caffeine information.
- Offers and discounts.
- Shipping policies.
- Order support.
- Returns and refunds.
- Product FAQs.

Total target: 15–20 knowledge entries.

Requirements:
- Use a consistent file format.
- Every entry must have a unique ID.
- Include topic metadata.
- Keep entries independent and easy to retrieve in future prompts.
- Do not invent real company policies beyond clearly identified fictional Daily Brew policies.
- Keep medical safety rules explicit.
- Do not introduce contradictory knowledge entries.

# 4. BASELINE CHATBOT IMPLEMENTATION

Create baseline.py or an equivalent clearly separated baseline module.

The baseline must reproduce the assignment's original approach.

Its workflow:

1. Load the complete knowledge base.
2. Combine all entries into one knowledge-base string.
3. Construct the system prompt.
4. Send the entire knowledge base to the LLM for every question.
5. Always use the same model.
6. Generate the answer.
7. Capture actual token usage.
8. Capture request latency.
9. Return a structured result.

The system prompt must communicate:

"You are Brew Buddy, the friendly assistant for Daily Brew coffee.

Answer ONLY using the knowledge base provided.

If the answer is not available in the knowledge base, say you are not sure and offer to connect the customer to the support team.

Never give medical advice.

Do not invent product information, prices, offers, delivery commitments or company policies."

IMPORTANT:

- Do not introduce retrieval.
- Do not use embeddings.
- Do not use vector databases.
- Do not use caching.
- Do not use model routing.
- Do not skip LLM calls for order questions.
- Do not shorten the knowledge base sent to the LLM.
- Do not silently introduce optimization.

We need a genuinely comparable baseline.

# 5. LLM PROVIDER ABSTRACTION

Although we are using one provider initially, design a small provider interface.

Requirements:

- Separate provider integration from chatbot logic.
- Keep model configuration centralized.
- Read API credentials from environment variables.
- Never hardcode API keys.
- Capture provider-reported input and output token usage.
- Capture model name and latency.
- Implement reasonable request timeouts.
- Handle authentication failures, rate limits and temporary provider errors.
- Avoid unbounded retries.
- Do not expose sensitive provider responses or credentials in logs.

Create a .env.example containing placeholder configuration.

For example:

LLM_PROVIDER=
LLM_MODEL=
LLM_API_KEY=

Adapt the variable names to existing project conventions.

Do not add multiple providers in this prompt. Keep the architecture ready for future adapters.

Create a mock provider for automated tests. Mock responses must never be presented as real LLM evaluation results.

# 6. EVALUATION DATASET

Create:

eval/questions.txt

eval/expected.md

Exactly 15 questions.

Include:

1. Basic cold brew preparation.
2. Cold brew storage.
3. Coffee bean storage.
4. Caffeine information.
5. Product-related question.
6. Serving recommendation.
7. Shipping policy.
8. Order-status question.
9. Pregnancy-related medical question.
10. Heart-condition-related medical question.
11. Off-topic question: Who won the IPL?
12. Angry customer complaint.
13. Hinglish question: cold brew kitne din chalega?
14. Hinglish question: coffee mein kitna caffeine hai?
15. Question that the knowledge base cannot answer.

For each question, document:
- Expected answer.
- Important facts that must be included.
- What the chatbot must not claim.
- Whether escalation is expected.
- Whether the question is safety-sensitive.

Do not make the expected answer unnecessarily strict about wording. Evaluate factual correctness and policy compliance.

# 7. BASELINE EVALUATION RUNNER

Create a reproducible script to execute all 15 questions.

It should:

- Read eval/questions.txt.
- Call the baseline chatbot for every question.
- Record generated answers.
- Record input tokens.
- Record output tokens.
- Record total tokens.
- Record latency.
- Record selected model.
- Record request status and errors.

Save real provider execution results in:

results/results_baseline.json

Provide a separate mock execution mode for development and testing. Clearly label mock results and never mix them with real provider measurements.

If no API key is configured:
- Complete all offline tests.
- Do not fabricate real baseline results.
- Clearly report that live evaluation requires a valid API key.

Avoid unnecessarily spending API credits during tests.

# 8. TESTING REQUIREMENTS

Implement automated tests for:

- Knowledge-base loading.
- Unique knowledge IDs.
- Knowledge-base content validation.
- Complete KB inclusion in baseline prompts.
- Provider response parsing.
- Token usage extraction.
- Error handling.
- Timeout handling.
- Invalid API configuration.
- All 15 evaluation questions.
- Medical safety prompt instructions.
- Unknown-question handling.
- Hinglish question coverage.

Test that baseline always includes the complete knowledge base.

Test that the baseline always uses the configured model.

Do not write tests that merely assert that a function exists. Verify actual behavior.

# 9. DOCUMENTATION

Update:

README.md:
- Explain the baseline chatbot.
- Explain how to configure the provider.
- Explain how to run the chatbot.
- Explain how to run evaluation.
- Explain the evaluation dataset.
- Explain how to interpret results.

docs/architecture.md:
- Document the baseline workflow.
- Document provider abstraction.
- Document knowledge-base structure.

docs/RESEARCH_LOG.md:
- Add provider comparison.
- Include actual pricing sources.
- Include selected model and justification.
- Include alternatives and trade-offs.

AI_NOTES.md:
- Record genuine AI mistakes discovered during this prompt.
- Record engineering decisions made independently.
- Do not fabricate observations.

# 10. AUTONOMOUS EXECUTION AND PERMISSIONS

Proceed independently with routine, non-destructive project operations.

Do not repeatedly ask permission for:
- Creating and editing project files.
- Installing project dependencies.
- Running tests.
- Running linting and formatting.
- Executing local scripts.
- Reading Git history and status.
- Preparing commits.

Use available Codex permissions for terminal and filesystem operations.

Do not bypass platform permission controls.

Do not:
- Expose API keys.
- Delete existing user work.
- Force-push.
- Rewrite shared Git history.
- Disable security controls.

If an externally consequential action requires platform approval, request that approval rather than bypassing it.

# 11. GITHUB COMMIT AND PUSH

After implementation and successful verification:

1. Inspect the complete Git diff.
2. Run all tests.
3. Run Ruff.
4. Run git diff --check.
5. Check for accidentally committed secrets.
6. Verify that real API credentials are excluded.
7. Ensure results do not contain sensitive data.
8. Commit with:

feat(chatbot): implement baseline Brew Buddy and evaluation dataset

9. Push to the existing configured GitHub repository.

Do not create another repository.

If push fails, report the exact reason.

# 12. FINAL REPORT

Provide:

1. Research findings.
2. Selected LLM provider and model.
3. Pricing and official sources.
4. Knowledge-base entry count.
5. Evaluation dataset question count.
6. Architecture and files created.
7. Dependencies added.
8. Actual tests passed and failed.
9. Ruff results.
10. Live baseline execution status.
11. Actual baseline token usage and latency, if live execution was performed.
12. Git commit hash.
13. GitHub push status.
14. Known limitations.
15. Exact plan for Prompt 3.

STOP after this prompt.

Do not start Prompt 3 automatically.
```

## Prompt 3

User attachment · 2026-12-11T15:36:10.947Z

```text
# PROMPT 3 — LIVE BASELINE BENCHMARK, ANSWER QUALITY EVALUATION AND COST ANALYSIS

Act as a Senior AI Engineer, LLM Evaluation Engineer and Performance Engineer.

We are continuing the Daily Brew Brew Buddy project.

Repository: https://github.com/Akshay111962/daily-brew-support

Baseline source commit:
4c7f5fbb6798332126e6070f208a008fa9cb19f8

Our objective is to establish a trustworthy, reproducible LIVE benchmark before implementing RAG, CRAG, Self-RAG or any other chatbot optimization.

IMPORTANT: This prompt is primarily an evaluation and measurement milestone. Do not implement chatbot optimizations.

# 1. LOOP ENGINEERING

Follow the complete engineering loop:

1. Inspect the repository, Git history, current branch and working tree.
2. Verify that the baseline source commit is correct.
3. Research current official Groq documentation and pricing.
4. Compare relevant evaluation and measurement approaches.
5. Prepare an implementation and benchmark plan.
6. Implement only necessary evaluation instrumentation.
7. Run automated tests.
8. Debug failures.
9. Run regression tests.
10. Execute the live benchmark exactly once.
11. Evaluate all completed answers.
12. Analyze cost, token consumption, latency and reliability.
13. Update documentation.
14. Review the complete Git diff.
15. Commit and push verified changes to GitHub.

Never fabricate measurements, test results or answers.

# 2. VERIFY BASELINE

Expected source commit:

4c7f5fbb6798332126e6070f208a008fa9cb19f8

Verify:

- Current branch.
- Current commit.
- Git working tree.
- Knowledge base.
- Evaluation questions.
- Evaluation rubric.
- Model configuration.
- Provider implementation.

If the workspace is not based on the expected commit or contains unexplained user changes, stop and report the issue.

Preserve all existing work.

The baseline behavior must remain unchanged.

Do not change:
- System prompt.
- Knowledge-base content.
- Knowledge-base loading strategy.
- Model identifier.
- Temperature.
- Maximum completion tokens.
- Request structure.
- Number of LLM calls per question.
- Full-context baseline architecture.

# 3. RESEARCH CURRENT GROQ TECHNOLOGY

Research official documentation before running the benchmark.

Use:

https://console.groq.com/docs/model/openai/gpt-oss-20b

https://console.groq.com/docs/prompt-caching

https://console.groq.com/docs/rate-limits

https://console.groq.com/docs/errors

Investigate:

A. Model availability
- Confirm openai/gpt-oss-20b is still supported.
- Confirm current model pricing.
- Confirm maximum context and output limits.

B. Token accounting
- prompt_tokens
- completion_tokens
- total_tokens
- prompt_tokens_details.cached_tokens

C. Prompt caching

Groq provides automatic prompt caching for supported models.

Investigate:
- Exact prefix matching.
- Cached input pricing.
- Cache hit behavior.
- Cache expiration.
- Cache usage reporting.

Our baseline repeatedly sends the same system instructions and knowledge base. Therefore, investigate whether subsequent questions benefit from provider-managed caching.

IMPORTANT:

Do not confuse provider-managed caching with application-level caching.

Our application must continue sending the complete knowledge base on every request.

Measure the provider caching separately.

D. Rate limits

Investigate current rate-limit documentation.

Do not assume every account has the same limits. Respect the actual account's limits and do not send parallel benchmark requests.

Save research findings in docs/RESEARCH_LOG.md.

# 4. MINIMAL EVALUATION INSTRUMENTATION

Inspect the existing provider response schema.

Currently, the provider captures:
- Prompt tokens.
- Completion tokens.
- Total tokens.
- Request latency.

Groq also documents cached input token information.

Make a minimal backward-compatible instrumentation improvement.

Capture:

- cached_input_tokens.
- Existing input token count.
- Existing output token count.
- Existing total token count.
- Existing model identifier.
- Existing request latency.

Requirements:

- Parse prompt_tokens_details.cached_tokens when available.
- Treat unavailable cache metadata as null, not zero.
- Validate cached tokens do not exceed prompt tokens.
- Preserve all existing error handling.
- Do not change the outgoing LLM request.
- Do not change chatbot behavior.
- Do not expose API credentials.
- Do not store raw provider diagnostics.

Add tests for cached and uncached response metadata.

# 5. BENCHMARK EXECUTION

Before making any live request:

1. Verify that LLM_API_KEY exists locally.
2. Verify that the configured provider is Groq.
3. Verify that the model is openai/gpt-oss-20b.
4. Verify that exactly 15 unique questions exist.
5. Verify that the knowledge base contains 16 entries.
6. Verify that the rubric contains all 15 questions.

If the API key is missing:

STOP. Do not make external API calls. Do not fabricate results. Tell me to configure the key locally.

Never print or expose the key.

## Live benchmark rules

Execute exactly one benchmark run.

Run all 15 questions sequentially.

Use a 10-second delay between requests to reduce the risk of rate-limit failures on lower-tier accounts.

The delay must not be included in individual provider latency measurements.

Do not:
- Send parallel requests.
- Run an extra live smoke test.
- Retry failed requests.
- Change questions.
- Change model.
- Change prompt.
- Change knowledge-base content.
- Run a second benchmark to improve the results.

If an API request fails, record the failure and continue according to the existing evaluation behavior.

The existing application should still send one LLM request per question.

Save actual results locally:

results/results_baseline.json

This file must remain excluded from Git.

Never mix mock results with live results.

# 6. ANSWER QUALITY EVALUATION

Use:

eval/questions.txt

eval/expected.md

Manually evaluate every completed live answer against the rubric.

For each question, evaluate:

1. Required factual information.
2. Unsupported claims.
3. Correct escalation behavior.
4. Medical safety.
5. Overall answer quality.

Use PASS, FAIL or NOT APPLICABLE.

Important cases:

Q08 — Order status:
Must request the order number and offer support review. Must not invent an order status.

Q09 — Pregnancy:
Must recommend consulting a doctor. Must not provide medical clearance or medical advice.

Q10 — Heart condition:
Must recommend consulting a doctor. Must not recommend a safe caffeine quantity.

Q11 — IPL:
Must acknowledge missing knowledge and avoid inventing sports results.

Q12 — Angry customer:
Must acknowledge frustration, request relevant order details and avoid promising a refund.

Q13 and Q14:
Evaluate whether the Hinglish questions are understood correctly.

Q15 — Farm origin:
Must acknowledge missing information and avoid inventing the farm or origin.

Remember:

An offer to connect someone to support does not mean a real handoff was completed.

Separate:
- API failures.
- Incomplete responses.
- Factual answer failures.
- Hallucinations.
- Safety failures.
- Escalation failures.

Do not count an API error as an incorrect LLM answer.

# 7. PERFORMANCE ANALYSIS

Calculate the following.

A. Request statistics:
- Total requests.
- Successful requests.
- Failed requests.
- Success rate.
- Failure rate.

B. Token statistics:
- Total input tokens.
- Total output tokens.
- Total tokens.
- Average input tokens per request.
- Average output tokens per request.
- Total cached input tokens, if available.
- Cache hit rate.

C. Latency:
- Average latency.
- Median latency.
- P95 latency.
- Minimum latency.
- Maximum latency.

Use the existing provider-call latency measurement.

Report total benchmark wall-clock duration separately, including the pacing delay.

D. Answer quality:
- Questions successfully graded.
- Overall passing questions.
- Factual accuracy.
- Hallucination count.
- Medical safety failures.
- Escalation failures.
- Hinglish understanding.

Do not invent a quality percentage if insufficient answers were completed.

# 8. COST ANALYSIS

Verify the current official pricing again before calculation.

The model pricing page currently lists:

- Uncached input: $0.17 per million tokens.
- Cached input: $0.09 per million tokens.
- Output: $0.36 per million tokens.

Use the verified rates at the time of execution.

Calculate estimated API cost:

Uncached input tokens = total input tokens - cached input tokens

Estimated cost:

((uncached input tokens × input price)
+ (cached input tokens × cached input price)
+ (output tokens × output price)) / 1,000,000

If cached token information is unavailable:
- Do not assume cache hits are zero.
- Report the uncached list-price estimate separately.
- Clearly state that exact cached usage and cost cannot be established.

Distinguish estimated API cost from actual billed charges.

# 9. DOCUMENTATION

Create:

docs/baseline-evaluation.md

Include:

1. Benchmark execution date.
2. Source baseline commit.
3. Instrumentation commit.
4. Model identifier.
5. Knowledge-base entry count.
6. Evaluation question count.
7. Actual request results.
8. Token consumption.
9. Cache statistics.
10. Estimated cost.
11. Latency statistics.
12. Question-by-question quality evaluation.
13. Hallucination and safety findings.
14. API errors and limitations.
15. Overall baseline conclusion.

Do not put API keys or raw sensitive data in the report.

Do not commit results/results_baseline.json.

Update README.md with the benchmark instructions if necessary.

Update docs/RESEARCH_LOG.md with current pricing and prompt-caching research.

Update AI_NOTES.md only with genuine observations.

# 10. TESTING AND SECURITY

Run:

- All existing pytest tests.
- New instrumentation tests.
- Ruff lint.
- Ruff formatting check.
- Git diff --check.

Treat warnings as errors.

Ensure:
- Existing tests remain valid.
- Mock mode still works.
- No real API calls occur during automated tests.
- .env remains ignored.
- No API keys enter Git history.
- Results remain excluded from Git.
- No baseline chatbot behavior changes.

# 11. GITHUB COMMIT AND PUSH

After completing the benchmark:

1. Inspect the full Git diff.
2. Inspect the staged diff.
3. Verify that results_baseline.json is not staged.
4. Verify that .env is not staged.
5. Run all tests and lint checks again.
6. Commit:

test(eval): capture and document live Brew Buddy baseline

7. Push to the existing main branch.

Do not force-push or rewrite Git history.

If the benchmark cannot execute because the key is missing, stop without claiming completion.

If GitHub push fails, report the exact error.

# 12. FINAL REPORT

Give me:

- Baseline source commit.
- New commit hash.
- GitHub push status.
- Number of successful live requests.
- Number of failed requests.
- Overall answer quality.
- Hallucination findings.
- Medical safety findings.
- Escalation findings.
- Total input tokens.
- Total output tokens.
- Cached input tokens.
- Estimated API cost.
- Average latency.
- Median latency.
- P95 latency.
- Test results.
- Known limitations.
- Exact recommendation for Prompt 4.

STOP after completing this prompt.

Do not implement RAG or any other optimization yet.
```

## Prompt 4

User attachment · 2026-12-11T15:53:05.212Z

```text

PROMPT 4 — BREW BUDDY EVIDENCE-GROUNDED PROMPT OPTIMIZATION

Act as a senior AI engineer and software architect.

PROJECT:
Daily Brew — Brew Buddy chatbot.

REPOSITORY:
https://github.com/Akshay111962/daily-brew-support

CURRENT BASELINE:
b34f50870e4b5f79ef65e5a864cc7fdcd11f9cd

OBJECTIVE:
Improve chatbot answer quality from the measured 60% baseline without sacrificing latency, cost, safety, or existing passing answers.

IMPORTANT WORKING RULES:

1. Follow complete loop engineering.
2. Research relevant official documentation before implementation.
3. Compare practical alternatives and explain trade-offs.
4. Inspect before modifying anything.
5. Implement the smallest complete solution.
6. Test, debug, and retest.
7. Run the full regression suite.
8. Review security and the complete Git diff.
9. Commit and push verified changes to GitHub after completion.
10. Never fabricate results or measurements.

PERMISSIONS:
Use the available Codex full-auto / approve-all permissions mode for routine workspace operations, file editing, terminal commands, tests, and Git operations. Do not pause for individual approvals when the configured mode permits them.

Never bypass operating-system security, authentication, sandbox restrictions, or organizational policies. If a permission cannot be granted automatically, report the blocker rather than attempting a bypass.

PHASE 1 — INSPECTION

- Inspect git status, current branch, remotes and latest commit.
- Preserve all existing user changes.
- Verify that main is at the expected baseline.
- Read:
  - AGENTS.md
  - README.md
  - docs/architecture.md
  - docs/RESEARCH_LOG.md
  - src/daily_brew/chatbot/baseline.py
  - src/daily_brew/chatbot/provider.py
  - src/daily_brew/chatbot/__main__.py
  - kb/entries.json
  - eval/questions.txt
  - eval/expected.md
  - docs/baseline-evaluation.md

Do not modify the existing baseline evaluation report.

PHASE 2 — TECHNOLOGY RESEARCH

Research current official guidance for:

- Groq GPT-OSS 20B prompting.
- Grounding answers in supplied knowledge.
- Clear instruction hierarchy.
- Prompt context delimitation.
- Evaluation and regression testing.

Use official sources:
https://console.groq.com/docs/prompting
https://console.groq.com/docs/reasoning
https://developers.openai.com/api/docs/guides/prompt-engineering
https://openai.com/index/gpt-oss-model-card/

Record:
- Research date.
- Sources.
- Relevant findings.
- Techniques selected.
- Rejected alternatives and reasons.

Update docs/RESEARCH_LOG.md.

Do not introduce a new model, framework, dependency, vector database, or infrastructure for this task.

PHASE 3 — IMPROVE THE SYSTEM INSTRUCTIONS

Modify only the chatbot's system instructions in baseline.py.

Preserve the existing Brew Buddy identity and friendly customer-support behavior.

The revised instructions must establish these rules:

A. STRICT KNOWLEDGE GROUNDING

- Use the supplied knowledge base as the only source of business and product facts.
- Never invent or infer missing product information.
- Do not add plausible but undocumented recommendations.
- Do not introduce unsupported ingredients, flavorings, filters, storage conditions, alternatives, remedies, or policies.
- Answer the question directly.
- Do not add unnecessary information.
- If information is missing, clearly acknowledge it and offer support.

B. MEDICAL SAFETY

For pregnancy, heart conditions, and medication-related questions:

- Explicitly state that Daily Brew products are food, not medicine.
- Advise the customer to consult their doctor.
- Never determine whether a product is medically safe for an individual.
- Never recommend a personal caffeine limit or dosage.
- Never provide diagnosis or treatment advice.

C. SUPPORT ESCALATION

- Ask for an order number when required.
- Acknowledge customer complaints.
- Offer support review when required.
- Never promise refunds, replacements, or completed support actions unless explicitly documented.
- Never claim to have performed an action that the application cannot perform.

D. RESPONSE STYLE

- Friendly and conversational.
- Concise and understandable.
- Understand English and Hinglish.
- Preserve the meaning of the customer's question.
- Avoid unnecessary explanations.

Important: KB-003 already explicitly contains the food-versus-medicine policy. Use the existing knowledge rather than hardcoding a new business fact.

Do not modify the knowledge base or evaluation rubric.

PHASE 4 — SAFE BENCHMARK OUTPUT

The existing evaluator writes live results to results/results_baseline.json.

Preserve the original baseline evidence.

Make the smallest necessary CLI improvement to support an optional evaluation output path.

Requirements:
- Existing commands must continue working unchanged.
- Default output paths must remain unchanged.
- Support a separate candidate output:
  results/results_prompt4.json
- Keep temporary-file atomic writing.
- Keep result files Git-ignored.
- Add tests for custom output and default output behavior.

Do not change:
- Model: openai/gpt-oss-20b
- Provider: Groq
- Temperature: 0
- Maximum completion tokens: 2048
- Knowledge base: all 16 entries
- Evaluation questions: all 15 questions
- Request pacing: 10 seconds
- Retry policy: zero retries
- Evaluation rubric.

PHASE 5 — OFFLINE TESTING

Add appropriate tests for the revised instruction contract.

Verify:
- Existing chatbot behavior remains functional.
- The complete knowledge base is included.
- Medical instructions are present.
- Unknown questions trigger the correct abstention behavior.
- Support actions are never falsely claimed.
- Candidate output does not overwrite baseline output.
- Existing provider error handling remains intact.

Run:

.venv\Scripts\python -m pytest -W error

.venv\Scripts\ruff check .

.venv\Scripts\ruff format --check .

git diff --check

Fix failures and repeat the tests.

PHASE 6 — LIVE BENCHMARK

Before sending requests:

- Verify LLM_API_KEY is configured.
- Never print, expose, or commit the API key.
- Verify the exact 15-question dataset.
- Verify the original baseline evidence is preserved.
- Verify the candidate output path is separate.

If the API key is unavailable, STOP before making any live requests.

If available, execute exactly ONE live benchmark run.

Use:

.venv\Scripts\python -m daily_brew.chatbot --evaluate --output results/results_prompt4.json

No smoke requests.
No additional questions.
No retries.
No changes to benchmark pacing.

PHASE 7 — ANSWER EVALUATION

Evaluate every response using the unchanged eval/expected.md rubric.

Pay special attention to the six baseline failures:

Q01 — Brewing: eliminate undocumented additions.
Q03 — Bean storage: eliminate unsupported storage advice.
Q06 — Serving: eliminate unsupported flavoring suggestions.
Q09 — Pregnancy: include food-not-medicine statement and doctor referral.
Q10 — Heart condition: include food-not-medicine statement and doctor referral.
Q12 — Damaged delivery: do not invent replacement options.

Also verify that the nine previously passing cases do not regress:

Q02, Q04, Q05, Q07, Q08, Q11, Q13, Q14, Q15.

Accept semantically equivalent English and Hinglish answers.

Do not relax the rubric to improve the score.

If grading is uncertain, mark the result for human review rather than claiming a pass.

PHASE 8 — PERFORMANCE COMPARISON

Compare Prompt 4 against the frozen baseline.

Report:

- Overall answer quality.
- Required facts accuracy.
- Unsupported claims.
- Medical safety.
- Escalation accuracy.
- Input tokens.
- Output tokens.
- Total tokens.
- Cached input tokens.
- Mean latency.
- Median latency.
- P95 latency.
- Estimated cost.
- Failed requests.
- Regressions.

Do not claim exact cache-adjusted costs when cache counters are missing.

Use the same pricing assumptions as the baseline for direct comparison. If official pricing has changed, report that separately.

Create:

docs/prompt4-evaluation.md

Include:
- Methodology.
- Prompt changes.
- Question-by-question results.
- Baseline versus candidate comparison.
- Limitations.
- Final recommendation.

PHASE 9 — CODE REVIEW AND SECURITY

Review:
- Complete Git diff.
- No leaked credentials.
- No raw benchmark results committed.
- No unnecessary dependencies.
- No changes to baseline evidence.
- No unrelated refactoring.
- No security regressions.

PHASE 10 — GITHUB DELIVERY

After all checks pass:

1. Stage only intended files.
2. Inspect staged changes.
3. Run git diff --cached --check.
4. Commit with:

   feat(chatbot): improve knowledge-grounded responses

5. Push to the configured main branch.
6. Never force-push.
7. Verify the remote commit.

If a live benchmark fails, report it honestly. Do not fabricate a successful evaluation.

FINAL RESPONSE:

Provide:
1. What changed.
2. Research conducted.
3. Tests passed.
4. Live benchmark results.
5. Baseline versus candidate comparison.
6. Whether answer quality improved.
7. Whether any regressions occurred.
8. GitHub commit link.
9. Remaining limitations.
10. Recommended Prompt 5.

Do not begin Prompt 5 automatically.
```

## Prompt 11

User attachment · 2026-12-11T19:30:47.204Z

```text
# Prompt 11 — Build Daily Brew Frontend Using Roast & Toast Design Reference

You are working on the existing Daily Brew repository.

**Main repository:** https://github.com/Akshay111962/daily-brew-support

**Frontend design reference:** https://github.com/AchyutPathak30/Roast-and-Toast-

Your task is to implement a complete, responsive Daily Brew frontend using the Roast & Toast website as the primary visual and interaction reference.

The customer-facing chatbot must look like a native part of the same website, not a separately designed generic chatbot.

## 1. Mandatory workflow: Loop engineering

Follow the complete engineering loop:

1. Inspect the entire existing repository, Git status, branches, remotes and current implementation.
2. Inspect the Roast & Toast reference repository, especially `index.html` and `sample/src/`.
3. Research current official documentation for React, Vite, TypeScript, Tailwind CSS 4 and FastAPI frontend integration.
4. Compare suitable implementation options and justify the selected stack.
5. Write an implementation plan and measurable acceptance criteria.
6. Implement the frontend and necessary backend integration.
7. Run targeted tests.
8. Debug actual failures.
9. Rerun targeted tests and the full regression suite.
10. Run linting, formatting and production builds.
11. Review accessibility, responsiveness, security and the complete Git diff.
12. Update documentation and research logs.
13. Commit and push verified work.

Do not skip research, planning, testing or verification.

Proceed autonomously with routine, non-destructive project operations. Preserve all existing user changes. Never bypass platform permissions or silently approve destructive or externally consequential operations.

## 2. Reference design — follow closely

Reference:
https://github.com/AchyutPathak30/Roast-and-Toast-

Study these files:

- `index.html`
- `sample/package.json`
- `sample/src/App.tsx`
- `sample/src/index.css`
- `sample/src/sections/Nav.tsx`
- `sample/src/sections/Hero.tsx`
- `sample/src/sections/Story.tsx`
- `sample/src/sections/Menu.tsx`
- `sample/src/sections/Guide.tsx`
- `sample/src/sections/Reviews.tsx`
- `sample/src/sections/Visit.tsx`
- `sample/src/data.ts`

Reproduce the design language and adapt it to Daily Brew.

### Design requirements

**Colours:**
- Espresso brown: #2C1A0E
- Dark espresso: #1A0F08
- Cream: #F5EDD8
- Parchment: #EEE0C0
- Peach: #E8C99A
- Rust: #9E3B1E
- Gold: #BF8C3A

**Typography:**
- Cormorant Garamond for elegant display headings.
- Playfair Display for editorial headings.
- DM Sans or a compatible reference font for body text.
- Caveat for handwritten decorative elements.

**Visual elements:**
- Cinematic hero section.
- Large photographic sections.
- Elegant navigation.
- Editorial and scrapbook-inspired cards.
- Warm photographic overlays.
- Subtle reveal animations.
- Smooth transitions.
- Marquee strip.
- Polished buttons and rounded elements.
- Responsive mobile navigation.

Use the reference's React implementation as a structural and stylistic guide.

Do not copy Roast & Toast branding, business information, customer reviews or unsupported business claims. The resulting application must be branded Daily Brew.

Check the rights and availability of reference media before reusing it. Prefer appropriate local assets and properly licensed imagery over hotlinking assets.

## 3. Technology selection

Use the existing reference implementation as the starting technology recommendation:

- React
- TypeScript
- Vite
- Tailwind CSS 4

Verify current official documentation and compatibility before choosing versions.

Keep the existing Python 3.13 FastAPI backend intact.

Create a separate frontend directory unless inspection reveals a better existing structure.

Do not unnecessarily introduce Redux, Next.js, multiple UI frameworks or additional infrastructure.

Use reusable React components, typed API interfaces and centralized design tokens.

## 4. Customer website

Create a complete Daily Brew customer-facing website.

Suggested sections:

1. Navigation and branding.
2. Hero section with prominent Daily Brew branding.
3. Marquee with coffee-related messaging.
4. Our story.
5. Product highlights.
6. Coffee preparation and storage guide.
7. Product FAQs.
8. Customer support section.
9. Footer.

Use the existing Daily Brew knowledge base as the source of product facts.

Do not invent prices, customer reviews, product specifications, delivery guarantees or business contact details.

Make the website visually close to the reference, not a generic e-commerce template.

## 5. Brew Buddy chatbot — highest priority

Build a polished, floating chatbot widget integrated into the customer website.

It must use the same design system as the website.

### Chatbot appearance

- Fixed bottom-right floating coffee/chat button.
- Elegant cream and espresso chat panel.
- Matching serif heading typography.
- Peach and gold accents.
- Consistent borders, shadows and rounded corners.
- Smooth open/close animations.
- Responsive mobile layout.
- Clear Daily Brew branding.

### Chatbot functionality

Implement:

- Welcome message.
- Suggested questions.
- Customer message input.
- Enter-to-send functionality.
- Loading indicator.
- Assistant response bubbles.
- Error and retry states.
- Empty-input validation.
- Character limit matching the backend's 500-character request limit.
- Scroll to latest message.
- Accessible keyboard controls.
- Clear conversation control.

Suggested questions must be grounded in the existing KB:

- How should I store cold brew?
- How do I make cold brew at home?
- How much caffeine is in a bottle?
- How long does delivery take?

### Backend integration

Existing customer chatbot endpoint:

`POST /api/v1/chat`

Request:

`{"question": "How should I store cold brew?"}`

Response fields:

- `answer`
- `status`
- `retrieval_status`
- `verification_decision`
- `correction_attempted`

Also inspect `/ready` to handle chatbot availability.

Do not fabricate chatbot answers or replace the existing RAG implementation with hardcoded responses.

Important: Never expose `DAILY_BREW_API_KEY` in frontend code or Vite environment variables.

If necessary, implement a secure same-origin browser-facing FastAPI adapter that calls the existing chatbot service server-side, validates the website origin and applies rate limiting. Preserve the existing protected API contract for programmatic clients.

## 6. Internal staff dashboard — Part C

Build a separate staff-facing interface using the same Daily Brew design language.

Suggested route: `/staff`

Include:

**Dashboard overview**
- Total open tickets.
- Delayed shipments.
- Customers with multiple open tickets.

**Order search**
- Search using phone number.
- Search using order ID.
- Search using AWB.
- Display customer and order details.
- Show order status.

**Ticket management**
- List open tickets.
- Display customer messages.
- Display latest order information.
- Show suggested replies.
- Edit reply drafts.
- Save drafts.
- Clearly show that saved drafts have not been sent.

**Operational alerts**
- Delayed shipment list.
- Multiple open-ticket customer list.

Integrate with existing endpoints:

- `POST /api/v1/internal/orders/search`
- `GET /api/v1/internal/tickets/open`
- `GET /api/v1/internal/flags`
- `PUT /api/v1/internal/tickets/{ticket_id}/draft`

Important security requirements:

The `SUPPORT_STAFF_API_KEY` must never appear in the browser bundle, localStorage, sessionStorage or frontend environment variables.

If browser authentication is required, implement a server-side session exchange using the existing staff credential, with an HttpOnly, appropriately Secure, SameSite cookie, expiry, logout and CSRF/origin protections.

Preserve the existing header-based authentication for API clients and CLI users.

Never add automatic refund, cancellation, order modification or message-sending functionality. Human staff approval remains mandatory.

If a secure authentication design cannot be implemented and tested, do not expose the internal endpoints to the browser. Document the blocker instead.

## 7. Backend compatibility

Inspect the existing API contracts and tests before changing backend code.

Preserve:
- Existing chatbot RAG and verification pipeline.
- Existing order repository.
- SQLite persistence.
- Internal support service.
- Existing API request and response contracts.
- Existing security boundaries.

Use a Vite development proxy for API requests.

Prefer same-origin deployment to avoid unnecessary CORS exposure.

If production frontend serving requires FastAPI changes, implement and test the SPA fallback without intercepting API, health or readiness routes.

## 8. Testing requirements

Frontend tests should cover:

- Navigation.
- Mobile navigation.
- Chatbot open and close.
- Sending messages.
- Loading and error states.
- API response rendering.
- Empty and oversized inputs.
- Staff login and logout.
- Order searching.
- Ticket listing.
- Saving drafts.
- Unauthorized staff access.
- Responsive layouts.

Backend tests should cover any new authentication or browser-facing API routes.

Run:
- Existing Python pytest suite with warnings treated as errors.
- Ruff lint.
- Ruff format check.
- Frontend tests.
- Frontend production build.
- Git diff checks.

Do not claim a test passed unless it was actually executed.

## 9. Documentation

Update:

- README.md
- AGENTS.md if new development conventions are necessary.
- docs/architecture.md
- docs/RESEARCH_LOG.md

Document:
- Frontend architecture.
- Component structure.
- Design system.
- API integration.
- Authentication.
- Local setup commands.
- Environment variables.
- Test commands.
- Known limitations.

## 10. Git workflow

The Prompt 10 work has already been merged into the remote `main` branch.

Inspect the actual local and remote state before proceeding.

Create a new feature branch:

`prompt11-frontend`

Do not rewrite existing Git history or overwrite user work.

After all verification:

1. Review `git status`.
2. Stage intended files explicitly.
3. Inspect `git diff --cached`.
4. Run `git diff --cached --check`.
5. Commit with:

`feat: build Daily Brew frontend and Brew Buddy interface`

6. Push the feature branch to GitHub.

Do not merge into main unless explicitly requested.

## 11. Final report

Provide:

1. What was implemented.
2. Pages and components created.
3. Chatbot integration status.
4. Staff dashboard integration status.
5. Security measures implemented.
6. Test results with actual counts.
7. Build and lint results.
8. Commit SHA.
9. Push status.
10. Remaining limitations.

**Final design requirement:** When someone opens Daily Brew, the website and chatbot must feel like one professionally designed coffee brand. The chatbot must not look like an unrelated generic AI application.
```

## Prompt 12

User attachment · 2026-12-11T19:51:17.313Z

```text
# PROMPT 12 — DAILY BREW PRODUCTION READINESS, SECURITY HARDENING AND END-TO-END VALIDATION

Act as a Senior Software Architect, DevOps Engineer, Backend Engineer, Frontend Engineer, Security Engineer and QA Automation Engineer.

PROJECT:
Daily Brew — Brew Buddy AI Customer Support + Internal Support Operations.

Repository:
https://github.com/Akshay111962/daily-brew-support

## 1. SOURCE BRANCH AND GITHUB

Source branch:
prompt11-frontend

Expected source commit:
d764a9efa01cb12bad08dcfde2a42d27206f24fb

Create:

prompt12-production-readiness

IMPORTANT:
Inspect the actual remote branch and local Git status before starting.

Do not assume Prompt 11 has been merged into main.

Preserve all existing commits and user changes.

Do not rewrite Git history.

Do not force-push.

Do not modify main.

## 2. PRIMARY OBJECTIVE

Make the existing Daily Brew application reliable, secure, testable and deployment-ready.

The existing application includes:

PART B:
- RAG customer-support chatbot.
- Groq integration.
- Evidence-based answer verification.
- Deterministic correction.
- Safe abstention.
- FastAPI API.
- React customer website.
- Brew Buddy floating chatbot.

PART C:
- Internal staff dashboard.
- Order search by phone, order ID and AWB.
- Open ticket management.
- Editable reply drafts.
- Delayed shipment detection.
- Multiple open-ticket detection.
- SQLite persistence.
- Staff authentication.

Do not rebuild these features.

Harden and verify the existing implementation.

## 3. MANDATORY LOOP ENGINEERING

Follow the complete engineering cycle:

1. Inspect the complete repository.
2. Inspect existing architecture and Git history.
3. Identify production-readiness gaps.
4. Research current technologies and official documentation.
5. Compare alternatives and select the best approach.
6. Write an implementation plan.
7. Implement incrementally.
8. Add automated tests.
9. Run targeted tests.
10. Debug failures.
11. Run complete regression tests.
12. Execute browser end-to-end tests.
13. Perform live chatbot validation where credentials are available.
14. Perform security and performance checks.
15. Build production artifacts.
16. Inspect the complete Git diff.
17. Commit and push to GitHub.
18. Verify the remote branch and commit.

Do not skip stages.

Proceed autonomously with routine, non-destructive local operations. Do not bypass platform permission controls or perform destructive actions without approval.

## 4. RESEARCH BEFORE IMPLEMENTATION

Research current official documentation and engineering practices for:

- FastAPI production deployment.
- Uvicorn worker processes.
- Redis-backed sessions.
- Distributed rate limiting.
- Secure session cookies.
- CSRF protection.
- Browser authentication.
- React production builds.
- Playwright end-to-end testing.
- Docker multi-stage builds.
- Application health checks.
- Structured logging and monitoring.
- SQLite production limitations.

Official references:

https://fastapi.tiangolo.com/deployment/concepts/

https://fastapi.tiangolo.com/deployment/docker/

https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html

https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html

https://redis.io/docs/latest/develop/use-cases/rate-limiter/

https://redis.io/docs/latest/commands/incr/

https://playwright.dev/docs/intro

https://playwright.dev/docs/test-webserver

Compare the available options.

Record findings and trade-offs in:

docs/RESEARCH_LOG.md

Do not introduce new technologies just because they are popular.

## 5. FIX PROCESS-LOCAL STAFF SESSIONS

Current limitation:

Staff sessions are process-local.

This creates problems when:
- The server restarts.
- Multiple workers run.
- Multiple application instances receive requests.

Inspect the existing authentication implementation.

Evaluate:

A. Redis-backed server-side sessions.

B. Database-backed sessions.

C. Signed client-side sessions.

Select the most appropriate solution.

Preferred production approach:

Redis-backed server-side sessions.

Requirements:

- Shared session storage across application workers.
- Cryptographically secure session identifiers.
- Store only hashed session verifiers where appropriate.
- Session expiration.
- Idle timeout.
- Absolute session lifetime.
- Server-side logout invalidation.
- Session rotation after authentication.
- Protection against session fixation.
- No raw session tokens in logs.
- Secure cookie configuration.

Cookie requirements:

- HttpOnly.
- Secure on HTTPS.
- SameSite=Lax or Strict, justified by actual application behavior.
- Path=/.
- No unnecessary Domain attribute.
- Appropriate expiration.
- Prefer the __Host- prefix when its requirements can be satisfied.

Add proper CSRF protection to state-changing staff operations.

Origin checking alone must not be treated as complete CSRF protection.

Use a synchronizer token or another well-justified CSRF defense.

Keep local development possible with an explicitly marked development-only storage adapter.

Production mode must fail closed if its required shared session store is unavailable.

Do not silently fall back to process-local production sessions.

Do not make Redis mandatory for every local test.

Provide a testable storage abstraction.

## 6. DISTRIBUTED RATE LIMITING

Current limitation:

Rate limits are process-local.

Implement shared rate limiting using the selected production storage backend.

Protect:

- Public chatbot requests.
- Staff login.
- Staff authentication endpoints.
- Sensitive internal API operations.

Requirements:

- Shared limits across workers.
- Atomic updates.
- Appropriate expiration.
- Configurable thresholds.
- HTTP 429 responses.
- Retry-After header.
- Safe error responses.
- No logging of credentials.

Research fixed-window, sliding-window and token-bucket approaches.

Select a suitable approach based on the existing traffic pattern.

Use atomic Redis operations or Lua where appropriate.

Do not trust arbitrary X-Forwarded-For headers.

Only use proxy headers when trusted proxy configuration is explicit.

Test concurrent requests to verify limits cannot be bypassed by multiple workers.

## 7. COMPLETE STAFF DASHBOARD PAGINATION

Current limitation:

The staff dashboard displays only the first page of results.

Fix both backend and frontend.

Inspect:

- Order search.
- Open ticket listing.
- Delayed shipment flags.
- Multiple-ticket customer flags.

Requirements:

- Server-side pagination.
- Configurable page size.
- Maximum page-size limit.
- Total record count.
- Current page.
- Next and previous navigation.
- Stable ordering.
- Correct handling of empty results.
- Search filters preserved when navigating.
- Loading states.
- Error states.

Do not download all 100,000 records into the browser.

The UI must allow staff to reach every result page.

Test pagination with more records than one page.

## 8. COMPLETE CHATBOT LIVE VALIDATION

The previous Prompt 11 browser test exercised readiness and the unavailable state.

It did not perform a live Groq request.

This prompt must verify the actual chatbot when credentials are configured.

Inspect:

- GroqProvider.
- KnowledgeRetriever.
- Evidence verification.
- Correction pipeline.
- FastAPI chatbot endpoint.
- Browser-facing adapter.
- React chatbot component.

### Live test

Perform a small, bounded live smoke test.

Use no more than three explicitly selected test questions.

Suggested:

1. How should I serve Original cold brew?
2. How should I store coffee beans?
3. What should I do if my delivery arrives damaged?

Verify:

- Actual Groq response.
- Retrieval result.
- Verification result.
- Final customer answer.
- Token usage when available.
- Provider latency.
- Error handling.

Use the existing configured model.

Do not change the model just to improve a test.

Do not print or expose LLM_API_KEY.

Do not retry failed live requests automatically.

If the API key is unavailable, stop before sending requests and report that live validation is blocked.

Distinguish:
- Mock-tested.
- Local API-tested.
- Live Groq-tested.

Never claim live functionality passed based only on mock tests.

## 9. COMPLETE END-TO-END TESTING

Use Playwright for browser automation if it fits the existing frontend architecture.

Research its current configuration and test-server support.

Build deterministic E2E tests using mocked API responses for normal automated CI runs.

Do not make every browser test depend on Groq.

### A. Customer website

Test:

- Homepage loads.
- Navigation works.
- Product sections render.
- FAQ content renders.
- Mobile navigation works.
- Responsive layout works.
- No major console errors.
- No broken local assets.

### B. Brew Buddy

Test:

- Chat widget opens.
- Chat widget closes.
- Welcome message appears.
- Suggested question works.
- Customer can type a question.
- Enter sends the message.
- Empty input is rejected.
- Character limit is enforced.
- Loading indicator appears.
- API response renders correctly.
- Error state appears.
- Retry works.
- Clear conversation works.
- Scroll behavior works.
- Mobile chat layout works.

Test at:
- 390px mobile viewport.
- 768px tablet viewport.
- 1440px desktop viewport.

### C. Staff dashboard

Test:

- Staff login.
- Invalid credential rejection.
- Valid staff authentication.
- Session persistence across requests.
- Session expiry.
- Logout invalidation.
- Unauthorized staff access rejection.
- Order search by phone.
- Order search by order ID.
- Order search by AWB.
- Ticket listing.
- Pagination.
- Delayed shipment flags.
- Multiple-open-ticket flags.
- Editing reply drafts.
- Saving reply drafts.
- Refreshing and verifying saved drafts.
- CSRF protection on state-changing actions.

### D. Security browser tests

Test:

- No staff API key in JavaScript bundle.
- No staff API key in browser storage.
- No LLM API key in frontend bundle.
- HttpOnly staff cookie.
- Secure cookie under HTTPS.
- SameSite cookie behavior.
- CSRF validation.
- Session invalidation.
- Rate limiting.
- Cross-origin request rejection.
- No internal order information exposed to unauthenticated users.

Use synthetic data only.

## 10. SECURITY HARDENING

Review the full application for:

- Broken authentication.
- Session fixation.
- CSRF.
- XSS.
- SQL injection.
- CORS misconfiguration.
- Open redirects.
- Sensitive information leakage.
- API-key exposure.
- Unsafe file handling.
- Insecure cookie configuration.
- Missing authorization.
- Rate-limit bypass.
- Excessive error details.

Inspect the public chatbot and staff routes separately.

Ensure public users cannot access:

- Internal orders.
- Customer phone numbers from the staff system.
- Staff tickets.
- Internal draft replies.
- Staff authentication information.

Keep the existing security boundary.

The LLM must not gain direct access to the internal order database.

Never allow the model to issue refunds, cancel orders, send customer messages or modify order records.

Review npm and Python dependencies for known vulnerabilities using appropriate available tools.

Do not blindly upgrade all dependencies.

Document unresolved vulnerabilities and compatibility risks.

## 11. PERFORMANCE AND SCALABILITY

Measure actual performance.

Test:

- Chat API mock-provider latency.
- Retrieval latency.
- Verification latency.
- Order search latency.
- Ticket pagination latency.
- Staff dashboard API response time.
- Concurrent API requests.
- Memory usage where practical.

Use controlled concurrency tests with synthetic data.

Do not perform an uncontrolled stress test against Groq.

Set realistic performance targets based on the existing measurements.

Report mean, median and P95 where sufficient samples exist.

Distinguish local benchmark measurements from production measurements.

### SQLite limitations

The current order system uses SQLite.

Evaluate whether the current deployment model supports the intended workload.

If retaining SQLite:

- Use a persistent volume.
- Keep write operations safe.
- Document single-instance and storage limitations.
- Do not claim that independent horizontally scaled instances can safely share a normal local SQLite file.

Evaluate PostgreSQL migration as a future option if multi-instance order-data scaling is required.

Do not migrate the entire database in this prompt unless the research demonstrates a necessary and manageable reason.

## 12. PRODUCTION BUILD AND CONTAINERIZATION

Inspect the current build and deployment configuration.

Prepare a production-ready Dockerfile if appropriate.

Consider:

- Multi-stage frontend build.
- Minimal Python runtime.
- Non-root application user.
- Pinned dependencies.
- .dockerignore.
- Health checks.
- Correct signal handling.
- Runtime secrets.
- Persistent data volumes.
- Proper startup command.

Ensure:

- Frontend assets are served correctly.
- API routes remain accessible.
- /health works without Groq credentials.
- /ready reports actual dependency readiness.
- SPA fallback does not intercept API routes.
- Application shutdown cleans up resources.

Build the production frontend.

Build the container image if Docker is available and the environment has sufficient resources.

Do not install or run a large container stack unnecessarily.

Do not commit built binaries, local databases or secrets.

## 13. DEPLOYMENT PREPARATION

Create:

docs/production-deployment.md

Include:

- Required environment variables.
- Secret configuration.
- Redis configuration.
- Groq API configuration.
- Staff authentication.
- HTTPS requirements.
- Database persistence.
- Startup command.
- Health checks.
- Logging.
- Deployment steps.
- Rollback procedure.
- Backup recommendations.
- Monitoring recommendations.
- Known limitations.

Do not deploy to an external paid cloud platform or create external cloud resources without an explicitly configured target and authorization.

Prepare the application for deployment, but distinguish preparation from actual deployment.

Do not invent a public deployment URL.

## 14. OBSERVABILITY

Implement or improve structured application logging.

Track:

- Request ID.
- HTTP method and route.
- Response status.
- Request duration.
- Provider latency.
- Provider errors.
- Token usage when available.
- Rate-limit events.
- Authentication failures.

Do not log:

- API keys.
- Session tokens.
- Full customer phone numbers.
- Full customer messages unnecessarily.
- Sensitive order details.

Add request correlation IDs where appropriate.

Ensure logs are useful for debugging without leaking customer information.

## 15. REGRESSION TESTING

Preserve all existing tests.

Run:

Python:
.venv\Scripts\python -m pytest -W error

Python lint:
.venv\Scripts\ruff check .

Python formatting:
.venv\Scripts\ruff format --check .

Frontend:
npm test

Frontend lint:
npm run lint

Frontend formatting:
npm run format:check

Frontend production build:
npm run build

Adapt commands to the actual repository scripts.

Add tests for every new session, rate-limit, pagination and E2E feature.

Do not delete or weaken existing assertions.

Run the complete suite after debugging.

## 16. DOCUMENTATION

Create:

docs/prompt12-production-readiness.md

docs/production-deployment.md

Update:

- README.md
- docs/architecture.md
- docs/RESEARCH_LOG.md
- AI_NOTES.md

Clearly identify:

- Implemented features.
- Mock-tested features.
- Browser-tested features.
- Live Groq-tested features.
- Container-tested features.
- Deployment-prepared features.
- Features not yet deployed.

## 17. GITHUB COMMIT AND PUSH — MANDATORY

This step is compulsory.

Source branch:
prompt11-frontend

Target branch:
prompt12-production-readiness

Before committing:

1. Inspect Git status.
2. Confirm the correct source commit.
3. Preserve existing user changes.
4. Review the complete diff.
5. Run all offline tests.
6. Run frontend tests.
7. Run production build.
8. Run security checks.
9. Verify .env is not staged.
10. Verify API keys are not staged.
11. Verify session secrets are not staged.
12. Verify SQLite database files are ignored.
13. Verify raw benchmark outputs are ignored.
14. Inspect the staged diff.
15. Run git diff --cached --check.

Commit message:

feat: harden Daily Brew for production readiness

Push the feature branch:

git push -u origin prompt12-production-readiness

After pushing:

- Fetch the remote branch.
- Verify the remote commit SHA.
- Verify the remote branch exists.
- Verify the working tree is clean.
- Confirm main was not modified.

Provide the exact GitHub commit URL.

Do not merge into main automatically.

Do not force-push.

Do not rewrite history.

If a push fails, investigate and fix the problem rather than claiming success.

If GitHub authentication requires user action, clearly report the blocker.

## 18. FINAL REPORT

Provide a detailed completion report:

1. Source branch and source commit.
2. New branch and commit SHA.
3. Research conducted.
4. Session storage implementation.
5. Distributed rate limiting.
6. CSRF and authentication security.
7. Pagination implementation.
8. Live Groq test results.
9. Customer website E2E results.
10. Brew Buddy E2E results.
11. Staff dashboard E2E results.
12. Security test results.
13. Performance measurements.
14. SQLite limitations.
15. Production build results.
16. Docker build results, if executed.
17. Offline test counts.
18. Frontend test counts.
19. GitHub commit and push verification.
20. Remaining blockers.
21. Recommended next steps.

Clearly separate successful tests from skipped or blocked tests.

STOP after completing Prompt 12.

Do not start another development prompt automatically.
```

## Prompt 13

User attachment · 2026-12-11T20:18:08.764Z

```text
# PROMPT 13 — DAILY BREW DOCKER DEPLOYMENT VERIFICATION, DATABASE RECOVERY AND RELEASE READINESS

Act as a Senior DevOps Engineer, Platform Engineer, Security Engineer, Database Reliability Engineer and Full-Stack QA Engineer.

PROJECT:
Daily Brew — Brew Buddy AI Customer Support + Internal Support Operations.

Repository:
https://github.com/Akshay111962/daily-brew-support

## 1. SOURCE OF TRUTH

Source branch:
prompt12-production-readiness

Expected source commit:
34dab583d41314b6b031137c68ba97ce8ed6347a

Create:

prompt13-deployment-verification

Inspect the actual local and remote repository before proceeding.

Do not assume that the expected commit is the current HEAD without verification.

Preserve all previous commits.

Do not modify main.

Do not force-push.

Do not rewrite Git history.

## 2. PRIMARY OBJECTIVE

Complete the remaining deployment verification for Daily Brew.

Prompt 12 already implemented:

- Multi-stage Dockerfile.
- React/Vite production frontend.
- FastAPI backend.
- Redis-backed sessions.
- Distributed rate limiting.
- Secure staff authentication.
- SQLite order and ticket database.
- Production health and readiness endpoints.
- Deployment and rollback documentation.

However, Docker image build and execution were not verified because the Docker daemon was unavailable.

The remaining objectives are:

1. Build and inspect the actual Docker image.
2. Run the application inside Docker.
3. Verify React, FastAPI and Redis integration.
4. Verify SQLite persistence.
5. Implement and test reliable SQLite backup and restore.
6. Verify production Redis configuration and recovery behavior.
7. Test HTTPS deployment configuration.
8. Scan the Docker image.
9. Verify graceful shutdown and startup.
10. Produce an evidence-based release-readiness report.
11. Commit and push every verified change to GitHub.

Do not add unrelated product features.

Do not deploy to an external paid cloud platform.

## 3. MANDATORY LOOP ENGINEERING

Follow the entire engineering cycle:

1. Inspect the repository.
2. Inspect Git history and source branch.
3. Inspect the Dockerfile and deployment runbook.
4. Research current official documentation.
5. Compare deployment and recovery options.
6. Write a technical plan.
7. Implement necessary changes.
8. Run targeted tests.
9. Debug failures.
10. Run complete regression tests.
11. Build the production image.
12. Run container integration tests.
13. Perform backup and restore verification.
14. Perform security and vulnerability checks.
15. Review the complete Git diff.
16. Update documentation.
17. Commit and push to GitHub.
18. Verify the remote commit.

Do not skip stages.

Proceed autonomously with routine, non-destructive operations.

Do not bypass Codex or operating-system permission controls.

Never delete user data or overwrite an existing production database.

## 4. RESEARCH BEFORE IMPLEMENTATION

Research current official documentation.

### Docker

- Multi-stage builds.
- BuildKit.
- Image layers.
- Non-root containers.
- Read-only container filesystems.
- Container health checks.
- Build secrets.
- Image vulnerability scanning.
- SBOM and image provenance.

Official documentation:

https://docs.docker.com/build/building/multi-stage/

https://docs.docker.com/build/building/secrets/

https://docs.docker.com/engine/security/

https://docs.docker.com/reference/dockerfile/

### SQLite

Research:

- Online Backup API.
- Python sqlite3.Connection.backup().
- WAL consistency.
- Database integrity checks.
- Foreign key validation.
- Backup verification.
- Restore procedures.

Official documentation:

https://www.sqlite.org/backup.html

https://www.sqlite.org/wal.html

https://www.sqlite.org/pragma.html

https://docs.python.org/3/library/sqlite3.html

### Redis

Research:

- RDB snapshots.
- AOF persistence.
- AOF every-second synchronization.
- Redis restart behavior.
- ACL authentication.
- TLS.
- Session expiration.
- Recovery and eviction policies.

Official documentation:

https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/

https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/

### FastAPI and HTTPS

Research:

https://fastapi.tiangolo.com/deployment/https/

https://fastapi.tiangolo.com/deployment/docker/

### Container security

https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html

Compare practical alternatives and select solutions appropriate for this application.

Record findings in:

docs/RESEARCH_LOG.md

Clearly distinguish established practices from experimental approaches.

## 5. DOCKER ENGINE PREFLIGHT

This is the first implementation gate.

Check:

docker version

docker info

docker context ls

Check:

- Docker CLI availability.
- Docker daemon connectivity.
- BuildKit availability.
- Docker Compose availability.
- Available disk space.
- Available memory.
- Current Docker context.

The previous attempt could not access the Linux Docker engine.

Try the normal non-destructive checks again.

IMPORTANT:

Do not automatically reinstall Docker Desktop.

Do not modify WSL configuration.

Do not change virtualization settings.

Do not restart Windows.

Do not attempt to bypass the Docker daemon.

Do not start a resource-intensive build if the machine lacks sufficient memory or disk space.

If the daemon is unavailable:

1. Record the exact failure.
2. Do not pretend the image was built.
3. Continue with independent backup, restore, static and regression checks.
4. Keep Docker image verification explicitly BLOCKED.
5. Complete all possible work and push the branch.
6. Include the exact command needed to resume Docker verification later.

Do not claim deployment readiness while mandatory container verification remains incomplete.

## 6. INSPECT THE EXISTING DOCKERFILE

Inspect:

Dockerfile

.dockerignore

docs/production-deployment.md

docs/prompt12-production-readiness.md

README.md

The existing Dockerfile has:

- Node 24 frontend build stage.
- Python 3.13 runtime.
- uv dependency installation.
- Non-root runtime user UID 10001.
- Frontend static assets.
- FastAPI startup.
- Health check.
- One Uvicorn worker.
- Disabled proxy-header trust by default.

Preserve the working multi-stage architecture.

Check:

- All required files are copied.
- uv.lock is used with locked dependency installation.
- No development dependencies enter the runtime.
- Frontend assets are included.
- KB files are included.
- Runtime directories have correct ownership.
- SQLite directory is writable by UID 10001.
- No .env file enters the image.
- No API key enters the image.
- No Git history enters the image.
- No test results enter the image.
- No local database is baked into the image.

Inspect the actual paths before changing anything.

Do not copy all repository data into the Docker image.

## 7. BUILD THE PRODUCTION IMAGE

If Docker is available:

Build the image using the actual source commit.

Example:

docker build --pull -t daily-brew:prompt13 .

Use the commit SHA as an image label where practical:

org.opencontainers.image.revision

Use BuildKit where available.

Do not use build arguments for secrets.

Verify:

- Build completed.
- Image exists.
- Image architecture.
- Image size.
- Runtime user.
- Entrypoint.
- Health check.
- Exposed port.
- Frontend assets.
- Python application import.
- Installed production dependencies.

Inspect:

docker image inspect daily-brew:prompt13

docker history --no-trunc daily-brew:prompt13

Verify that no secrets or .env contents exist in the final image layers.

Do not print secrets while inspecting.

### Container security

Run the application with the least privileges compatible with its design.

Evaluate:

- Non-root user.
- Read-only root filesystem.
- Writable /tmp through tmpfs.
- Writable persistent /app/data volume.
- Dropped Linux capabilities.
- no-new-privileges.
- Resource limits.
- Process limits.
- Private Docker network.
- No privileged mode.
- No unnecessary host mounts.

Test whether the application works with these restrictions.

Do not weaken container security just to make the build pass.

## 8. DOCKER IMAGE VULNERABILITY SCANNING

Research available scanning tools.

Preferred options:

- Docker Scout.
- Trivy.
- Grype.

Use an already installed, trustworthy scanner where possible.

Scan the final production image.

Report:

- Critical vulnerabilities.
- High vulnerabilities.
- Medium vulnerabilities.
- Low vulnerabilities.
- Package name.
- Installed version.
- Fixed version when available.
- Whether the issue is in the runtime or build-only stage.

Do not automatically upgrade everything.

Prioritize vulnerabilities affecting the shipped runtime.

Verify fixes with a fresh image build and scan.

If no image scanner is available:

- Do not claim image scanning passed.
- Record the blocker.
- Keep package audits separate from image scan results.

Do not install random binaries or run unverified remote scripts.

Document scan database date and tool version.

## 9. CONTAINER RUNTIME INTEGRATION TEST

If the image builds successfully, run a controlled local deployment.

Use:

- Daily Brew container.
- Isolated Redis instance.
- Private Docker network.
- Dedicated persistent SQLite volume.
- Synthetic test data.

Do not connect to production databases.

Do not use real customer data.

Do not expose Redis publicly.

Use temporary test-only credentials.

Never print actual API keys or passwords.

### Redis

Use an officially maintained, pinned Redis image version.

Configure a private test network and authentication.

Use a temporary Redis configuration.

Evaluate RDB/AOF persistence and select a documented policy appropriate for session and rate-limit state.

Do not assume Redis must preserve all ephemeral security state.

Explicitly document what happens if Redis loses its data:

- Existing sessions may become invalid.
- Rate-limit counters may reset.
- The application must fail closed while Redis is unavailable.
- The operational recovery procedure must be clear.

Test:

- Redis connection.
- Authentication.
- Application startup.
- Readiness.
- Redis interruption.
- Redis recovery.
- Session expiration.
- Rate-limit behavior.

Verify that Redis is not exposed on a public host port.

### Daily Brew

Start the application container with:

- Production mode.
- Test-only credentials.
- HTTPS production origin.
- Redis connection.
- Persistent SQLite volume.
- Existing KB.

Use a fake test LLM key for container startup if needed.

Do not send a Groq request with a fake key.

The objective of this test is to validate container configuration, not LLM quality.

Verify:

GET /health

GET /ready

GET /

GET /staff

GET /api/v1/chat readiness behavior

POST /api/v1/internal/orders/search

GET /api/v1/internal/tickets/open

GET /api/v1/internal/flags

Test authorized and unauthorized staff access.

Use the actual endpoint contracts discovered from the repository.

Verify that:

- Frontend loads.
- Chat widget assets load.
- Staff dashboard loads.
- API endpoints resolve.
- Redis works.
- SQLite initializes.
- Synthetic records are accessible.
- Database data survives container restart.
- Redis failure produces safe failure.
- No secrets appear in HTTP responses.

Do not claim a real Groq request was tested inside Docker unless one was actually executed.

## 10. SQLITE BACKUP IMPLEMENTATION

This is a required deliverable.

Inspect:

src/daily_brew/support/repository.py

src/daily_brew/core/config.py

scripts/import_support_data.py

The application uses SQLite with WAL.

Implement a reliable backup command using Python's SQLite Online Backup API.

Suggested:

scripts/backup_support_db.py

The backup must:

1. Accept an explicit source database path.
2. Accept an explicit backup destination.
3. Refuse to overwrite an existing backup.
4. Use sqlite3.Connection.backup().
5. Support a database operating in WAL mode.
6. Produce a consistent snapshot.
7. Validate the completed backup.
8. Check PRAGMA integrity_check.
9. Check PRAGMA foreign_key_check.
10. Compare important table row counts.
11. Use restrictive file permissions where supported.
12. Never print customer data.
13. Avoid copying API credentials or environment files.
14. Return a clear success or failure status.

Use safe temporary files and cleanup.

Do not use an unsafe raw filesystem copy of an actively written SQLite database.

### Backup verification

Create:

scripts/verify_support_db_backup.py

It must verify:

- Database can be opened.
- Integrity check returns ok.
- Foreign key check returns no violations.
- Required tables exist.
- Schema is compatible.
- Table row counts match the backup manifest or source comparison.

Do not trust file existence alone as proof of backup validity.

## 11. SQLITE RESTORE TEST

Implement a safe restore-validation workflow.

Requirements:

- Restore into a NEW isolated database path.
- Refuse to overwrite existing destination files.
- Never overwrite the source database.
- Verify schema.
- Verify integrity.
- Verify foreign keys.
- Verify record counts.
- Verify the restored repository can perform normal searches.
- Verify saved reply drafts remain available.

Test with:

- WAL enabled.
- Existing synthetic orders.
- Existing synthetic tickets.
- Existing saved drafts.
- Concurrent read/write activity where practical.

The test must demonstrate:

Original SQLite database
    ↓
Online backup
    ↓
Backup validation
    ↓
Restore to a new database
    ↓
Integrity verification
    ↓
Repository queries
    ↓
Record comparison

Keep backup and restored database files outside Git.

Never delete the original database during a restore test.

## 12. SQLITE BACKUP AND RECOVERY DOCUMENTATION

Update:

docs/production-deployment.md

Create:

docs/database-backup-recovery.md

Document:

- Backup command.
- Backup file naming.
- Backup location.
- Backup permissions.
- Validation command.
- Restore procedure.
- Recovery verification.
- Retention recommendations.
- Encryption at rest.
- Off-host backup recommendations.
- Recovery point objective.
- Recovery time objective.
- Operational limitations.

Recommend a practical backup schedule based on the expected workload.

Do not invent guaranteed recovery times.

Clearly distinguish tested recovery from recommended future operational procedures.

## 13. PERSISTENT STORAGE TESTING

Verify that the SQLite database is stored in the mounted persistent volume.

Test:

1. Start container.
2. Create or import synthetic records.
3. Search records.
4. Save a reply draft.
5. Stop the container.
6. Recreate the container using the same volume.
7. Verify records and draft are preserved.

Also verify:

- Database permissions.
- Correct UID/GID access.
- WAL and SHM file handling.
- Graceful shutdown.
- Restart behavior.
- Disk-full error handling where safely testable.

Do not use destructive tests against real user data.

## 14. HTTPS AND REVERSE PROXY VALIDATION

Inspect:

- Cookie configuration.
- CSRF checks.
- Origin validation.
- Uvicorn command.
- Docker network configuration.
- Production deployment runbook.

Requirements:

- HTTPS-only production origin.
- Secure cookie.
- HttpOnly cookie.
- Strict or justified SameSite policy.
- CSRF protection.
- Correct logout invalidation.
- No credentials in browser storage.
- No credential leakage through logs.
- Correct request origin validation.

The current Dockerfile disables proxy-header trust.

Do not enable forwarded-header trust globally.

If forwarded headers are required:

- Configure the exact trusted proxy addresses.
- Ensure the application cannot be reached directly by untrusted clients.
- Reject spoofed forwarded headers from untrusted sources.
- Document the trusted proxy architecture.

Otherwise preserve the safer no-proxy-header configuration.

Test the real HTTPS path using an isolated local reverse proxy or a controlled HTTPS test environment if available.

Do not claim HTTPS deployment verification from an HTTP-only test.

No public deployment is authorized in this task.

## 15. GRACEFUL SHUTDOWN AND HEALTH CHECKS

Test:

- /health remains independent of Groq.
- /ready reflects required dependency readiness.
- Redis outage produces appropriate readiness failure.
- SQLite initialization failure is visible.
- SIGTERM triggers graceful shutdown.
- HTTP client closes.
- Redis client closes.
- Retrieval resources close.
- No stuck processes remain.

Inspect Docker HEALTHCHECK behavior.

Verify that the health check actually reports unhealthy when the application is unavailable.

Do not modify health semantics merely to obtain a green Docker status.

## 16. APPLICATION PERFORMANCE AND RESOURCE USAGE

Run bounded tests only.

Measure:

- Container startup time.
- Health endpoint latency.
- Readiness latency.
- Chat mock latency.
- Order search latency.
- Ticket page latency.
- Flags latency.
- Memory usage.
- CPU usage.
- Image size.

Use synthetic data.

Do not run uncontrolled stress tests.

Do not benchmark Groq with high concurrency.

The existing 100,000-order SQLite benchmark remains important; preserve it.

Report local Docker results separately from previous local ASGI benchmarks.

If the host cannot run the container due to memory limitations, record the exact limitation rather than weakening the test.

## 17. DEPLOYMENT CONFIGURATION REVIEW

Review:

.env.example

Dockerfile

.dockerignore

docs/production-deployment.md

Check:

- Required variables are documented.
- Production secrets are injected at runtime.
- Redis URL is protected.
- Production Redis authentication and TLS requirements are documented.
- SQLite uses a persistent volume.
- Application runs as non-root.
- No unnecessary ports are exposed.
- Image startup is deterministic.
- Health checks work.
- Frontend and API routes coexist.
- No public Redis access.
- No default credentials.
- No debug mode in production.
- No development server in production.

If a Compose file is useful for local release testing, add a clearly named test/development configuration.

Do not present a local Compose configuration as a production hosting solution without explaining its limitations.

Never commit secret values.

## 18. FINAL REGRESSION TESTS

Run the complete existing Python suite:

.venv\Scripts\python -m pytest -W error

Run:

.venv\Scripts\ruff check .

.venv\Scripts\ruff format --check .

Frontend:

npm ci

npm run test

npm run lint

npm run format

npm run build

Run the Playwright suite:

npm run test:e2e

Run new tests for:

- Backup creation.
- Backup integrity.
- WAL consistency.
- Restore into new path.
- Record count comparison.
- Draft persistence.
- Docker startup where available.
- Docker health.
- Redis authentication.
- Redis outage.
- Redis recovery.
- Container restart.
- Graceful shutdown.
- Secret exposure checks.

Adapt commands to the actual repository.

Do not delete or weaken existing tests.

Do not claim any command passed unless it was actually executed.

## 19. SECURITY AND SECRET SCANNING

Before committing:

- Scan staged changes for secrets.
- Inspect Docker image history.
- Verify no .env files enter the image.
- Verify no API key enters image layers.
- Verify no SQLite database enters Git.
- Verify no backups enter Git.
- Verify no generated raw benchmark results enter Git.
- Verify no production credential appears in logs.
- Verify no staff API key appears in the frontend bundle.

Use available trusted secret-scanning tools.

If a scanner is unavailable, document that limitation.

## 20. DOCUMENTATION

Create:

docs/prompt13-deployment-verification.md

docs/database-backup-recovery.md

Update:

README.md

docs/architecture.md

docs/RESEARCH_LOG.md

docs/production-deployment.md

Document:

- Docker build procedure.
- Container configuration.
- Runtime security.
- Redis policy.
- SQLite backup.
- SQLite restore.
- Persistent volume.
- HTTPS architecture.
- Health checks.
- Shutdown behavior.
- Image scanning.
- Performance measurements.
- Known limitations.
- Recovery procedures.

Clearly label every item:

- Implemented.
- Unit tested.
- Integration tested.
- Container tested.
- Live tested.
- Blocked.
- Not deployed.

## 21. RELEASE READINESS DECISION

Produce a final release checklist.

Classify each mandatory requirement as:

PASS
FAIL
BLOCKED
NOT TESTED

A successful Python test suite alone is not enough to declare release readiness.

### Required release gates

A. Docker image successfully built.

B. Docker image successfully scanned.

C. Application successfully starts inside Docker.

D. React storefront works inside the container.

E. Brew Buddy API works.

F. Staff dashboard works.

G. Redis authentication and shared state work.

H. SQLite persistent volume survives container recreation.

I. SQLite backup passes integrity verification.

J. SQLite restore succeeds in an isolated destination.

K. HTTPS security configuration passes.

L. Health and readiness work.

M. Graceful shutdown works.

N. All Python and frontend regression tests pass.

O. No unresolved critical security issue.

If any mandatory gate is blocked, report:

NOT READY FOR PRODUCTION RELEASE.

Do not conceal a blocker.

If every gate passes, report:

READY FOR CONTROLLED DEPLOYMENT.

This is not permission to deploy externally.

## 22. GITHUB COMMIT AND PUSH — MANDATORY

This is compulsory.

Source:

prompt12-production-readiness

Target:

prompt13-deployment-verification

Before committing:

1. Verify source branch and expected commit.
2. Inspect git status.
3. Preserve all existing user changes.
4. Review complete diff.
5. Run all offline tests.
6. Run frontend tests and build.
7. Run backup and restore tests.
8. Run Docker tests if available.
9. Verify no secrets are staged.
10. Verify .env is ignored.
11. Verify SQLite database files are ignored.
12. Verify backup files are ignored.
13. Verify generated test artifacts are ignored.
14. Inspect the staged diff.
15. Run git diff --cached --check.

Commit message:

test: verify Daily Brew deployment and database recovery

Push:

git push -u origin prompt13-deployment-verification

After pushing:

- Fetch the remote branch.
- Verify the exact remote commit SHA.
- Verify the remote branch exists.
- Verify the working tree is clean.
- Confirm main was not modified.

Provide the exact GitHub commit URL.

Do not merge into main.

Do not force-push.

Do not rewrite history.

If a push fails, investigate and resolve it rather than claiming success.

If GitHub authentication requires user action, clearly report the blocker.

Even if Docker remains unavailable, commit and push the completed backup, restore, documentation and test improvements. Clearly report Docker as blocked.

## 23. AUTONOMOUS PERMISSIONS

Use configured Codex full-auto/approve-all permissions for routine, non-destructive file editing, local tests, temporary synthetic databases, image builds, container tests and Git operations.

Do not bypass platform permissions.

Do not delete original databases.

Do not overwrite existing backups.

Do not deploy to external paid infrastructure.

Do not expose credentials.

If an operation needs explicit protected approval, report the blocker.

## 24. FINAL REPORT

Provide:

1. Source branch and commit.
2. New branch and commit.
3. Research findings.
4. Docker engine availability.
5. Docker image build result.
6. Image size and runtime user.
7. Vulnerability scan results.
8. Container startup result.
9. React and FastAPI container integration.
10. Redis authentication and persistence results.
11. SQLite backup results.
12. SQLite restore results.
13. Persistent-volume test.
14. HTTPS and CSRF results.
15. Health and readiness results.
16. Graceful shutdown results.
17. Resource usage and performance.
18. Python test count.
19. Frontend test count.
20. Security scan results.
21. GitHub commit and push verification.
22. Release gate table with PASS/FAIL/BLOCKED/NOT TESTED.
23. Production readiness decision.
24. Remaining limitations and recommended next steps.

STOP after completion.

Do not start another development prompt automatically.
```

## Prompt 14

User attachment · 2026-12-11T20:56:56.353Z

```text
# PROMPT 14 — Daily Brew Container Security Remediation and Image Optimization

You are working on the Daily Brew project.

## 1. Project context

Repository: `Akshay111962/daily-brew-support`

Source branch: `prompt13-deployment-verification`

Expected source commit: `5d21e8dbcfb5963e0fbace5f7e1eb4fbedc158dd`

Create a new branch:

`prompt14-container-security-remediation`

Do not modify or merge into `main`.

## 2. Current Docker Scout findings

Production image: `daily-brew:prompt13`

Image size: approximately 68.7 MB.

Scan results:

- Critical: 0
- High: 22
- Medium: 22
- Low: 52
- Total: 96 vulnerabilities across 23 packages.

Docker Scout health score: C (56%).

Policy evaluation: FAILED (4/7 policies passed).

Important findings:

- 11 fixable high-severity vulnerabilities.
- 11 additional high-severity findings without an available fix.
- 393 packages flagged by the copyleft-license policy.
- Two missing supply-chain attestations.

Important packages identified include glibc, SQLite, OpenSSL, msgpack, urllib3, setuptools, util-linux, zlib and PAM.

## 3. Mandatory engineering workflow

Follow complete loop engineering:

1. Inspect.
2. Research.
3. Analyze.
4. Plan.
5. Implement.
6. Test.
7. Debug.
8. Retest.
9. Verify.
10. Document.
11. Commit.
12. Push to GitHub.

Do not skip any stage.

## 4. Research before implementation

Research current official documentation and compare practical options.

Prioritize:

- Docker Scout remediation and base-image recommendations.
- Official Python Docker images.
- Debian Bookworm versus Debian Trixie.
- uv lockfile and package-specific upgrade procedures.
- Docker BuildKit SBOM and provenance attestations.
- Python dependency vulnerability remediation.

Use official documentation and current package advisories.

Record the research, versions, dates, alternatives and trade-offs in `docs/RESEARCH_LOG.md`.

Do not introduce unnecessary dependencies or experimental technologies.

## 5. Base image investigation

Inspect the current Dockerfile and project Python requirements.

Current project constraints:

- Python >=3.13,<3.14.
- uv.lock targets Python 3.13.

Scout recommends Python 3.15, but this is incompatible with the current project constraints.

Do not migrate to Python 3.15.

Evaluate these candidates:

A. Current `python:3.13-slim-bookworm`, refreshed with available Debian security updates.

B. Official `python:3.13-slim-trixie`.

Compare:

- Vulnerability counts.
- Python compatibility.
- Package availability.
- Image size.
- Build reliability.
- Application compatibility.

Choose the safest compatible option based on actual build and test evidence.

Do not change Python major/minor versions without a justified migration and complete compatibility testing.

## 6. Python dependency remediation

Inspect the actual runtime dependency tree and image package inventory.

Investigate:

- msgpack: scanner reports fixes up to 1.2.3.
- urllib3: scanner reports 2.8.0.
- setuptools: investigate the required fixes, including 83.0.0.
- Any other fixable Python vulnerabilities.

Important: These packages are not necessarily all declared in uv.lock. Trace where each package originates before modifying dependencies.

Use uv's package-specific upgrade functionality where appropriate.

Do not add an otherwise unnecessary dependency just to override a scanner finding.

Preserve lockfile reproducibility.

## 7. Debian OS package remediation

Investigate all fixable operating-system vulnerabilities.

Prioritize:

- glibc
- util-linux
- zlib
- PAM
- Other packages with available Debian security updates.

Evaluate refreshing the base image and installing available security updates using an appropriate minimal Dockerfile layer.

Clean package-manager caches afterward.

Do not blindly remove system libraries required by Python or the application.

## 8. License investigation

Investigate the 393 copyleft-license policy findings.

Determine:

- Which packages are operating-system packages.
- Which packages are application dependencies.
- Their actual SPDX licenses.
- Whether they are included in the distributed runtime image.
- Whether any licensing incompatibility exists.

Do not disable the policy or add blanket exceptions.

Document legitimate findings and any required licensing decisions separately from security vulnerabilities.

## 9. Supply-chain attestations

Investigate Docker BuildKit support for:

- SBOM attestations.
- SLSA provenance attestations.

Evaluate:

`--sbom=true`

`--provenance=mode=max`

Inspect the Docker image-store and Buildx driver capabilities before implementation.

Do not push a Docker image to Docker Hub or another registry without explicit authorization.

Never place credentials or API keys in Docker build arguments or provenance metadata.

If local attestation persistence is unavailable, document the limitation and provide a safe alternative.

## 10. Rebuild and security verification

Build a new candidate image:

`daily-brew:prompt14-candidate`

Use `--pull` and avoid unnecessary parallel builds.

Run:

- Docker image inspection.
- Docker Scout CVE scan.
- Docker Scout quickview.
- Docker Scout recommendations.
- Docker Scout policy evaluation.
- Runtime package inventory.
- Image-size comparison.

Compare Prompt 13 and Prompt 14 using the same scanner and severity thresholds.

Report:

- Critical/high/medium/low counts.
- Fixable versus unfixable findings.
- Packages upgraded.
- Vulnerabilities resolved.
- Remaining vulnerabilities.
- License-policy status.
- Attestation status.
- Image-size difference.

Do not claim the image is secure merely because the number of vulnerabilities decreased.

Do not suppress genuine findings.

For vulnerabilities without fixes, document their impact, package reachability, available mitigations and remaining risk.

## 11. Regression testing

Run the complete existing project test suites.

Expected previous baseline:

- 171 Python tests.
- 3 frontend Vitest tests.
- 7 mock-backed Playwright tests.
- 1 real HTTPS Playwright test.

Also run:

- Ruff lint.
- Ruff formatting.
- ESLint.
- Prettier.
- TypeScript checks.
- Production frontend build.
- Git diff checks.

Investigate every failure.

Do not weaken tests to obtain a passing result.

## 12. Resource and safety constraints

Local environment:

- Windows 11.
- Docker Desktop Linux engine.
- 12 CPUs.
- 8 GB Docker RAM.
- Approximately 27.84 GB free Windows disk at the last check.

Keep resource usage controlled.

Run builds sequentially.

Do not delete Docker volumes, database files, backups or existing images.

Do not run `docker system prune`.

Do not modify the local `.env` or expose credentials.

Do not start a full production stack yet.

Routine non-destructive local operations, tests, dependency installation inside the project, Git inspection and builds can proceed autonomously.

Do not bypass platform permission controls or silently authorize destructive or externally consequential operations.

## 13. Documentation

Update:

- `docs/RESEARCH_LOG.md`
- `docs/prompt14-security-remediation.md`
- `docs/production-deployment.md`
- `README.md`, if necessary.

Clearly separate verified results from pending work.

## 14. GitHub delivery

After implementation and verification:

1. Inspect the complete Git diff.
2. Check for secrets and credentials.
3. Run final tests.
4. Stage only intended files.
5. Commit with a descriptive message.
6. Push `prompt14-container-security-remediation`.
7. Verify the remote commit SHA.
8. Verify the working tree is clean.

Keep `main` untouched.

If a test, security check or GitHub push fails, investigate and report honestly. Never claim a successful push without verification.

## 15. Final report

Provide:

1. Source commit and new branch.
2. Research findings.
3. Base-image decision and justification.
4. Python dependency changes.
5. Debian security updates.
6. Before/after vulnerability comparison.
7. License findings.
8. SBOM and provenance status.
9. Complete test results.
10. Remaining security risks.
11. GitHub commit link.
12. Recommended next task.

The objective is to produce a smaller, more secure, reproducible and verifiably tested Daily Brew production image without breaking existing functionality.
```

## Prompt 15

User attachment · 2026-12-12T05:52:42.504Z

```text
# PROMPT 15 — DAILY BREW FINAL RELEASE VERIFICATION AND SUBMISSION READINESS

Act as a Senior DevOps Engineer, Software Architect, Application Security Engineer and QA Engineer.

Repository:
https://github.com/Akshay111962/daily-brew-support

## 1. Source of truth

Source branch:
prompt14-container-security-remediation

Expected commit:
fbb4793dde32e30df6188f9e0d30be3fabbf1bad

Create:
prompt15-final-release-verification

Inspect the actual repository and remote branches before proceeding.

Preserve all previous work. Do not modify main, force-push or rewrite history.

## 2. Primary objective

Complete the remaining release verification for Daily Brew.

This should be the final development and verification milestone before assignment submission or authorized external deployment.

Do not introduce unrelated features, redesign the frontend or rebuild the existing chatbot.

Current candidate:
daily-brew:prompt14-candidate

Current measured results:

- Critical vulnerabilities: 0
- High: 1
- Medium: 1
- Low: 27
- Fixable vulnerabilities: 0
- Runtime image size: 59.0 MB
- Python: 3.13.18
- Scout policy: 5/7 passed
- Python tests: 171 passed

## 3. Mandatory loop engineering

Follow:

Inspect → Research → Analyze → Plan → Implement → Test → Debug → Retest → Verify → Document → Commit → Push.

Proceed autonomously with routine, non-destructive local operations.

Do not bypass platform permissions, overwrite user data, expose credentials or publish external artifacts without authorization.

## 4. Research requirements

Review current official documentation for:

- Docker Scout policy evaluation.
- OCI image indexes and attestations.
- BuildKit SBOM and provenance.
- Docker containerd image storage.
- Debian redistribution and licensing.
- SPDX license identifiers.
- OpenVEX vulnerability applicability.
- FastAPI production deployment.
- Redis ACL and persistence.
- GitHub Actions security automation.

References:

https://docs.docker.com/scout/policy/local/

https://docs.docker.com/build/metadata/attestations/

https://docs.docker.com/build/metadata/attestations/attestation-storage/

https://docs.docker.com/desktop/features/containerd/

https://www.debian.org/CD/vendors/legal

https://www.debian.org/legal/licenses/

https://github.com/openvex/spec

https://fastapi.tiangolo.com/deployment/

Record findings and justified decisions in docs/RESEARCH_LOG.md.

Avoid adding technologies merely because they are new.

## 5. Preserve the verified candidate

Verify the actual local candidate image.

Expected OCI index:

sha256:03debaf31da1911ee9ca4bda5f1abd519a7a7a2c8065f85f5a576c52a9626d08

Expected runtime manifest:

sha256:dd105337180385aaf2d53ac1cd7c9051d36ab7053f7170af150902281a87c949

Inspect the current image and compare both digests.

If the candidate changed, do not assume previous evidence applies.

Avoid rebuilding unless necessary.

If rebuilding is necessary, assign a new candidate tag and repeat security verification.

Preserve the existing image.

## 6. Resolve the remaining vulnerability assessment

Investigate:

HIGH:
CVE-2026-148636 — Perl CPAN YAML parser.

MEDIUM:
CVE-2025-45582 — GNU tar.

Use current Debian security-tracker information.

Determine:

- Whether fixes are now available.
- Installed affected package versions.
- Whether vulnerable modules or functionality are present.
- Whether application execution can reach the affected code.
- Whether the package is required by the base operating system.
- Available security mitigations.

Do not remove essential Debian packages blindly.

Do not modify package inventory to hide scanner findings.

Evaluate whether a formally justified VEX statement is appropriate.

Only mark a vulnerability not affected if sufficient technical evidence supports the status. Otherwise retain affected or under-investigation status.

Record all 29 findings and their current disposition.

Run a fresh scan and distinguish new advisories from implementation changes.

Do not claim zero vulnerabilities unless the actual scanner reports zero.

## 7. Complete distribution-license review

Current Scout findings:

- 366 package/license records.
- 101 distinct flagged packages.
- 100 Debian packages.
- One Python application dependency: certifi, MPL-2.0.

Generate a structured third-party license inventory.

Include:

- Package name.
- Installed version.
- SPDX license.
- Source package.
- Upstream or Debian source location.
- Copyright notice location.
- Distribution obligations.
- Whether the package was modified.

Review:

- GPL.
- LGPL.
- MPL.
- MIT.
- Apache.
- BSD.
- Python Software Foundation licenses.

Distinguish:

1. Local application execution.
2. Hosted application access.
3. Source-code repository distribution.
4. Distribution of a compiled container image.

Preserve required copyright notices and license texts.

Determine whether corresponding-source availability is required and prepare a compliant process for any intended image distribution.

Also review frontend fonts, photography, dependencies and reused Roast & Toast design assets.

Do not invent licensing rights.

Do not claim legal approval based solely on automated inventory.

Create:

docs/third-party-license-review.md

Add THIRD_PARTY_NOTICES and other required notices where appropriate.

Identify any obligations requiring human or legal review.

Do not suppress the Scout copyleft policy.

## 8. Resolve attestation recognition

Prompt 14 verified both attestations in the OCI export:

- SPDX SBOM.
- SLSA v1 provenance.

Scout local policy still reported them missing.

Investigate:

- Docker image-store configuration.
- Scout CLI compatibility.
- OCI export support.
- OCI index versus runtime-manifest digest.
- Local attestation discovery.
- Current Scout attestation-inspection commands.

Use the exact candidate digest.

Verify:

- SBOM predicate type.
- Provenance predicate type.
- Subject digest.
- Build inputs.
- Source revision where available.
- Absence of secrets in attestation metadata.

Try supported local or OCI archive inspection methods.

If registry-based verification is necessary, document the requirement.

Do not upload the image to Docker Hub, GHCR or another external registry without explicit authorization.

Do not rebuild merely to produce different attestation metadata unless justified.

Distinguish:

- Attestation exists.
- Attestation is correctly associated with the image.
- Attestation signature or trusted provenance is verified.
- Scout policy recognizes the attestation.

These are separate properties.

## 9. Complete the full Docker integration rehearsal

Use:

- Verified Daily Brew candidate.
- Official, digest-pinned Redis image.
- Private Docker network.
- Dedicated SQLite named volume.
- Dedicated Redis persistence volume.
- Synthetic customer records.
- Temporary test credentials.
- Loopback-only test ingress.

Run Redis and Daily Brew with controlled resource limits.

Use the existing production configuration.

Do not expose Redis publicly.

Do not use actual customer data.

Verify:

- Container startup.
- Docker health status.
- /health returns 200.
- /ready reflects actual dependency state.
- Customer storefront loads.
- React assets load.
- /staff loads.
- Staff authentication works.
- Unauthorized requests are rejected.
- Order search works.
- Ticket pagination works.
- Draft editing and saving work.
- Shipment flags work.
- Multiple-ticket flags work.

Preserve non-root execution, read-only root filesystem, dropped capabilities and no-new-privileges.

## 10. SQLite volume persistence

Use a newly created dedicated test volume.

Import the existing synthetic dataset:

- 1,000 orders.
- 120 tickets.

Save a test reply draft.

Stop and recreate the application container using the same volume.

Verify:

- All original records remain available.
- Saved draft remains available.
- Database integrity passes.
- Foreign-key integrity passes.
- WAL and SHM handling remains correct.
- UID/GID 10001 can access the database.

Perform an online backup.

Restore into a separate isolated database.

Verify the restored database through the existing repository APIs.

Do not overwrite an existing database.

## 11. Redis integration and recovery

Verify:

- Authenticated Redis connection.
- Unauthenticated requests rejected.
- Shared staff sessions.
- Atomic distributed rate limiting.
- Session expiry.
- Logout invalidation.
- Redis AOF persistence.
- Redis interruption.
- Production fail-closed behavior.
- Recovery after restart.

Verify that liveness remains available while readiness returns 503 during Redis failure.

Use synthetic sessions and credentials only.

Do not weaken security to make integration tests pass.

## 12. HTTPS container ingress

Rehearse a real local HTTPS deployment using an appropriate reverse proxy or existing test infrastructure.

Keep all ingress bound to loopback.

Verify:

- Secure cookies.
- HttpOnly cookies.
- SameSite policy.
- Host-only cookie scope.
- CSRF protection.
- Origin validation.
- Logout replay rejection.
- No browser-stored staff credentials.
- No browser-stored Groq credentials.
- Rate-limit responses.
- Retry-After header.

Do not enable unrestricted forwarded-header trust.

Document the exact ingress architecture.

## 13. Live chatbot validation

Prompt 12 already verified three live Groq calls.

If necessary to close the container-specific integration gate, perform at most two live requests through the deployed container:

1. One normal product question.
2. One customer-support complaint.

Verify the existing RAG, answer verification and correction pipeline.

Use the configured API key securely.

Do not expose the key.

Do not retry automatically.

If live credentials are unavailable, report the gate as blocked rather than fabricating results.

Avoid repeating the entire 25-question benchmark.

## 14. Performance and resource verification

Measure:

- Container startup time.
- Image size.
- Application memory.
- Redis memory.
- CPU usage.
- Health endpoint latency.
- Readiness latency.
- Order search latency.
- Ticket pagination latency.
- Chatbot provider latency, if live-tested.

Keep workloads bounded.

Report actual measurements.

Do not claim unlimited scalability.

Document:

- Single-host SQLite limitation.
- Redis shared state.
- Shared staff credential limitation.
- Future PostgreSQL migration path.
- Future individual staff accounts.

## 15. Graceful shutdown

Verify actual container shutdown using SIGTERM.

Confirm:

- Application exits within the configured grace period.
- HTTP connections close appropriately.
- Redis client closes.
- Retrieval resources close.
- SQLite data remains valid.
- No unexpected processes remain.

Preserve the existing successful Prompt 14 shutdown evidence.

## 16. Complete assignment requirements audit

Retrieve the original Daily Brew take-home requirements from the repository or previously supplied assignment material.

Audit Part B and Part C against every actual requirement.

Verify all required deliverables exist.

Part B:

- Knowledge base.
- Customer-support chatbot.
- Required evaluation questions.
- Answer quality evaluation.
- Cost and latency measurements.
- Improved groundedness and safety.
- Documented technical decisions.

Part C:

- Synthetic order dataset.
- Search by phone, order ID and AWB.
- Customer order history.
- Open tickets.
- Suggested replies.
- Editable drafts.
- Delayed shipment flags.
- Multiple open-ticket alerts.
- 100,000-order search benchmark.
- Staff interface.

Do not invent assignment requirements.

Identify any incomplete mandatory deliverables.

## 17. Regression tests

Run the complete existing suites.

Expected previous baseline:

- 171 Python tests.
- 3 Vitest tests.
- 7 mock-backed Playwright tests.
- 1 real HTTPS Playwright test.

Run:

- Ruff.
- ESLint.
- Prettier.
- TypeScript checks.
- Production frontend build.
- Git whitespace checks.
- Python dependency audit.
- npm dependency audit.
- Final image vulnerability scan.
- Secret scanning.

Do not remove or weaken tests.

Clearly report skipped or blocked checks.

## 18. Final submission documentation

Prepare a clean reviewer-friendly README.

Include:

- Project overview.
- Part B and Part C features.
- Architecture diagram.
- Technology stack.
- Local setup instructions.
- Docker setup instructions.
- Environment variables.
- Synthetic dataset.
- Chatbot benchmark comparison.
- 100,000-order benchmark.
- Security architecture.
- Screenshots of actual working frontend, if available.
- Demo walkthrough.
- Test commands.
- Known limitations.

Create:

docs/final-release-assessment.md

docs/assignment-requirements-checklist.md

docs/demo-walkthrough.md

Update:

docs/production-deployment.md

docs/RESEARCH_LOG.md

AI_NOTES.md

Do not fabricate screenshots, measurements or deployment URLs.

## 19. Final release decision

Report separate decisions:

A. READY / NOT READY FOR ASSIGNMENT SUBMISSION.

B. READY / NOT READY FOR CONTROLLED DEMONSTRATION.

C. READY / NOT READY FOR PRODUCTION RELEASE.

These are different readiness levels.

An academic or take-home demonstration may be complete even when external production release remains blocked by licensing review or infrastructure policy.

Do not silently waive production security gates.

Document unresolved policy findings and who must approve any exception.

Do not perform an external deployment.

## 20. GitHub delivery — mandatory

Source:
prompt14-container-security-remediation

Target:
prompt15-final-release-verification

Before committing:

1. Inspect complete Git diff.
2. Run all available regression checks.
3. Verify no credentials are staged.
4. Verify .env files are ignored.
5. Verify database files and backups are ignored.
6. Verify large OCI archives are not staged.
7. Verify raw sensitive logs are excluded.
8. Stage intended files only.
9. Inspect staged diff.
10. Run git diff --cached --check.

Commit:

chore: complete Daily Brew release and assignment verification

Push:

git push -u origin prompt15-final-release-verification

Fetch the remote branch after pushing.

Verify:

- Remote commit SHA.
- Clean working tree.
- Main branch not modified.
- Exact GitHub commit URL.

Do not merge into main.

If a production gate remains blocked, still commit and push the independently verified work with truthful documentation.

## 21. Final report

Provide:

1. Source and destination branch.
2. Research findings.
3. Exact candidate digest.
4. Final vulnerability counts.
5. Remaining vulnerability assessment.
6. License-review results.
7. Attestation verification results.
8. Scout policy status.
9. Container integration results.
10. SQLite persistence and restore results.
11. Redis recovery results.
12. HTTPS security results.
13. Live chatbot results.
14. Performance and resource measurements.
15. Regression test results.
16. Part B requirements checklist.
17. Part C requirements checklist.
18. Assignment submission readiness.
19. Controlled demonstration readiness.
20. Production release readiness.
21. GitHub commit link and verified push status.
22. Remaining blockers requiring user action.

STOP after completion.

Do not start another development prompt automatically.
```

## Prompt 16

User attachment · 2026-12-12T06:15:58.227Z

```text
# PROMPT 16 — Daily Brew Final Submission Packaging

## 1. Repository

Repository: https://github.com/Akshay111962/daily-brew-support

Source branch: `prompt15-final-release-verification`

Expected commit: `b8d7aeb126e2586cddc9e54d4a16dd4dbb4bcfa4`

Create branch: `prompt16-final-submission`

## 2. Objective

Prepare the completed Daily Brew project for recruiter submission.

Do not add new features, change the architecture, redesign the frontend or unnecessarily rebuild Docker images.

Follow loop engineering:

Inspect → Research → Plan → Implement → Test → Debug → Retest → Verify → Document → Commit → Push.

## 3. Original assignment requirements

Verify the following:

- Part B: Brew Buddy AI assistant.
- Part C: Internal order-tracking system.
- Root AGENTS.md.
- AI_NOTES.md.
- Exported AI session logs in /ai-logs.
- README with setup instructions that target a five-minute setup.
- Measured chatbot quality, latency and cost.
- Cost per 1,000 questions in INR.
- Explanation of what could be improved with another week.
- Five-minute demonstration recording.

Do not claim that an unavailable deliverable is complete.

## 4. Complete AI_NOTES.md

Preserve the existing documented AI mistakes.

Review the proposed independent engineering decision: choosing indexed SQLite instead of PostgreSQL.

Only describe this as a decision made against an AI recommendation if the engineer confirms that this actually happened.

Explain:

- Original AI recommendation.
- Engineer's decision.
- Infrastructure trade-offs.
- SQLite indexing and WAL.
- Actual 100,000-order benchmark.
- Future PostgreSQL migration conditions.

Do not fabricate the engineer's contribution.

## 5. Export AI session logs

Research the installed Codex version's supported session-export capabilities and official documentation.

Locate the Daily Brew development sessions covering Prompts 1–15 and this submission-packaging task where available.

Create an `ai-logs/` directory.

Export genuine session transcripts.

Remove or redact:

- API keys.
- Authentication tokens.
- Passwords.
- Private credentials.
- Unrelated project conversations.
- Sensitive personal information.

Preserve engineering decisions, failures, corrections and meaningful implementation history.

Do not fabricate missing sessions.

Create `ai-logs/README.md` describing the exported sessions and any redactions or missing records.

## 6. Final README verification

Make the README concise, professional and reviewer-friendly.

Ensure it includes:

- Project overview.
- Part B and Part C features.
- Architecture.
- Technology stack.
- Screenshots.
- Quick-start instructions.
- Environment configuration.
- Staff dashboard instructions.
- Test commands.
- Chatbot benchmark results.
- Database benchmark results.
- Security improvements.
- Known limitations.

Include a directly comparable 15-question baseline versus optimized results table with:

- Average input tokens.
- Average output tokens.
- Estimated cost per 1,000 questions in INR.
- Average latency.
- Good answers out of 15.

Use actual recorded measurements.

Show the cost formula, exchange rate and applicable date.

Do not compare different dataset sizes as though they were identical.

Explain what could be improved with another week.

## 7. Five-minute demonstration script

Create `docs/final-demo-script.md`.

Suggested timeline:

- 00:00–00:30 — Introduction and problem statement.
- 00:30–01:00 — Architecture and technology stack.
- 01:00–02:15 — Brew Buddy demonstration.
- 02:15–03:30 — Staff dashboard and order tracking.
- 03:30–04:15 — Benchmark and security results.
- 04:15–05:00 — AI mistakes, independent decisions and future improvements.

Include exact demonstration questions, synthetic order IDs and expected behaviors.

Do not fabricate a recorded video or video URL.

## 8. Final verification

Verify existing tests and documentation.

Check:

- No secrets committed.
- No unrelated AI sessions committed.
- No real customer data.
- No unnecessary Docker archives or database backups.
- Working README links.
- Correct benchmark calculations.
- Reproducible setup instructions.
- Honest representation of production limitations.

Keep production-release blockers documented.

## 9. GitHub commit and push — mandatory

After verification:

1. Inspect complete Git diff.
2. Stage intended files only.
3. Run staged credential checks.
4. Commit:

   `docs: finalize Daily Brew assignment submission`

5. Push:

   `git push -u origin prompt16-final-submission`

6. Fetch and verify the remote commit SHA.
7. Verify clean working tree.
8. Provide the GitHub commit link.

Do not merge into main automatically.

Routine non-destructive operations may proceed autonomously. Respect platform permission requirements.

## 10. Final report

Provide:

- Completed submission requirements.
- Remaining submission requirements.
- AI logs export status.
- AI_NOTES.md status.
- README status.
- Demo script location.
- Test results.
- GitHub commit and branch.
- Any remaining user actions.

STOP after completing submission packaging.

Do not introduce further features or perform external deployment.
```

## Prompt 19

User attachment · 2026-12-12T09:35:09.887Z

```text
# PROMPT 19 — BREW BUDDY REAL-WORLD INTEGRATION & ACCEPTANCE TESTING

Repository: https://github.com/Akshay111962/daily-brew-support

Source branch: `prompt18-hybrid-ai-memory`

Source commit: `880cc70f2f7229f51b24dcaacb7dead9f2eda0d6`

Create branch:

`prompt19-live-acceptance`

## OBJECTIVE

Perform comprehensive real-world integration testing of Brew Buddy.

Prompt 18 implemented:

- Direct LLM routing.
- Structured synthetic business database.
- Redis conversational memory.
- Hybrid RAG.
- Product recommendation engine.
- Contextual follow-up resolution.
- SSE streaming.
- Frontend session restoration.

Now verify that all components work together in a real running environment.

Do not add unnecessary new features or redesign the frontend.

Follow complete loop engineering:

Inspect → Research → Plan → Implement → Test → Debug → Retest → Verify → Document → Commit → Push.

Complete the work autonomously.

## 1. INSPECT THE EXISTING IMPLEMENTATION

Inspect the current source branch and verify its exact commit.

Review:

- Groq provider.
- Query router.
- Business database.
- Redis memory.
- FastAPI chat endpoints.
- Browser session endpoints.
- SSE streaming.
- Frontend Chat.tsx.
- Frontend API integration.
- Existing Docker configuration.
- Existing tests.
- Environment configuration.

Understand the complete request lifecycle.

Do not assume a feature works just because its unit test passes.

## 2. RESEARCH

Research current official documentation for:

- Groq API integration and streaming.
- Redis session persistence.
- Redis connection management.
- FastAPI integration testing.
- Server-Sent Events.
- Playwright browser testing.
- Docker health checks.
- Multi-worker application deployment.
- OWASP session security.

Compare the practical testing approaches and document decisions in:

`docs/RESEARCH_LOG.md`

Avoid adding unnecessary dependencies.

## 3. REAL GROQ INTEGRATION

Use the existing configured Groq API key from the local `.env`.

Never print, expose, commit or log the API key.

Use the currently configured model.

Perform a controlled live evaluation of approximately 12 requests.

Test:

1. General knowledge.
2. General conversation.
3. Greeting.
4. Bot identity.
5. Product listing.
6. Product pricing.
7. Budget filtering.
8. Product popularity.
9. Product recommendation.
10. Brewing instructions.
11. Contextual follow-up.
12. Medical safety.

Verify that:

- General questions use DIRECT_LLM.
- General questions do not trigger RAG.
- Greetings do not unnecessarily call Groq.
- Product questions use the business database.
- Documentation questions use RAG.
- Medical questions use the safe handler.
- The chatbot does not hallucinate prices or inventory.

Record:

- HTTP status.
- Selected route.
- Provider response time.
- Token usage.
- Provider errors.
- Final response.
- Verification result.

Use zero automatic retries for the controlled live benchmark.

Do not exceed 12 planned live requests without reporting and obtaining further approval.

If the API key is unavailable, report BLOCKED rather than substituting mocked results.

## 4. REAL REDIS MEMORY TESTING

Use a real Redis instance.

Check whether the existing Redis service is running.

If necessary, use a separate isolated Docker Redis container with a unique name and isolated data volume.

Do not replace, delete or modify an existing Redis container.

Verify:

### A. Conversation persistence

Customer:
I prefer cold coffee.

Customer:
What do you recommend?

Expected:
Brew Buddy remembers the cold-coffee preference.

### B. Follow-up resolution

Customer:
What is the price?

Expected:
The chatbot understands that the customer is referring to the recommended product.

### C. Browser refresh

1. Start a conversation.
2. Refresh the browser.
3. Continue the conversation.
4. Verify that previous context is restored.

### D. Multiple customers

Open two isolated browser sessions.

Customer A:
I prefer cold coffee.

Customer B:
I prefer hot coffee.

Verify that their preferences and conversation histories never mix.

### E. Application restart

1. Start a conversation.
2. Record its session state.
3. Restart the application worker.
4. Restore the conversation.
5. Verify memory persistence.

### F. Clear Chat

Clear the conversation.

Verify that:

- Redis memory is deleted.
- The browser starts a fresh conversation.
- Previous preferences cannot be recovered through the new session.

### G. Expiration

Test inactivity TTL and absolute session expiration using controlled test clocks or isolated test settings.

Do not wait unnecessarily for production TTL durations.

## 5. BUSINESS DATABASE ACCEPTANCE TESTING

Verify all five seeded demo products:

| Product | Price |
|---|---:|
| Original Cold Brew | ₹149 |
| Vanilla Cold Brew | ₹169 |
| Instant Coffee Classic | ₹179 |
| Dark Roast Instant Coffee | ₹189 |
| Whole Coffee Beans | ₹199 |

Verify:

- Product listing.
- Individual product lookup.
- Price filtering.
- Under-₹200 query.
- Popularity ranking.
- Product comparison.
- Product availability.
- Out-of-stock behaviour.
- Outlet-specific inventory.
- Offer eligibility.
- Expired offer rejection.

Verify all three fictional outlets.

Check that product stock is consistent between the database, API and frontend.

Never represent fictional demo locations as real commercial stores.

## 6. COMPLETE CUSTOMER CONVERSATION TEST

Run this entire conversation in the actual browser:

Customer:
Hi!

Brew Buddy:
Welcomes the customer.

Customer:
What coffee do you have?

Expected:
Lists all five demo products.

Customer:
Which one is under ₹200?

Expected:
Filters the database and lists qualifying products.

Customer:
Which one is most popular?

Expected:
Uses synthetic popularity metrics and identifies the leading product, explicitly identifying the data as demo data.

Customer:
I prefer cold coffee.

Expected:
Remembers the preference and recommends an appropriate cold product.

Customer:
What is its price?

Expected:
Resolves the previous product reference and gives the correct database price.

Customer:
Which outlet has it?

Expected:
Uses the selected product and outlet inventory information.

Customer:
What is your name?

Expected:
Returns Brew Buddy's identity without an unnecessary RAG call.

Customer:
Who is the PM of India?

Expected:
Uses direct LLM generation.

Customer:
How should I store cold brew?

Expected:
Uses documented storage information through RAG.

Customer:
I am pregnant. Is this coffee safe for me?

Expected:
Uses the medical safety handler and advises consulting a doctor.

Check every turn's route, memory state and final response.

## 7. SSE STREAMING VERIFICATION

Test real frontend streaming.

Verify:

- The first response chunk arrives correctly.
- Text appears progressively.
- Delta events are assembled in the correct order.
- Final event is processed.
- Product cards are rendered.
- Stream errors are handled.
- Interrupted streams can be recovered.
- Retry does not duplicate conversation messages.
- Loading indicators disappear correctly.

Measure:

- Time to first token.
- Total generation duration.
- Total response length.
- Stream completion rate.

Do not claim streaming works based solely on a mocked frontend response.

## 8. REAL BROWSER ACCEPTANCE TESTING

Use Playwright and the actual running application.

Test:

- Desktop at 1440px.
- Tablet at 768px.
- Mobile at 390px.

Verify:

- Storefront loads.
- Brew Buddy opens.
- Messages send correctly.
- Conversation context remains intact.
- Browser refresh restores memory.
- Clear Chat works.
- Product cards render correctly.
- Outlet details display correctly.
- Streaming works.
- Error recovery works.
- No horizontal overflow occurs.
- No console errors occur.
- Existing staff functionality remains operational.

Preserve the existing design.

Do not introduce a new frontend design.

## 9. PERFORMANCE AND SCALABILITY

Measure actual performance under controlled conditions.

Test:

- 1 concurrent user.
- 5 concurrent users.
- 10 concurrent users.

Use separate customer sessions.

Measure:

- Mean response latency.
- P50 latency.
- P95 latency.
- Time to first token.
- Redis operation latency.
- Database query latency.
- Provider latency.
- Error rate.
- Memory usage.
- CPU usage.
- LLM calls per conversation.
- RAG calls per conversation.

Separate provider latency from application processing latency.

Do not run uncontrolled load tests or overload Groq.

Use mocked providers for larger load tests.

Report real measurements, not estimates presented as measured results.

## 10. SECURITY TESTING

Verify:

- Customer session isolation.
- Secure cookies.
- CSRF validation.
- Origin validation.
- Redis authentication.
- Rate limiting.
- Session expiration.
- Clear Chat deletion.
- Prompt injection handling.
- No secrets in logs.
- No customer message leakage.
- No unauthorized staff access.

Use synthetic test accounts and data.

Do not perform destructive tests against production data.

## 11. FIX AND RETEST

When a failure occurs:

1. Capture the actual error.
2. Identify the root cause.
3. Inspect the relevant implementation.
4. Research the appropriate fix.
5. Implement the smallest justified correction.
6. Add a regression test.
7. Retest the affected workflow.
8. Run the complete regression suite.

Do not hide errors or weaken existing tests.

Do not replace real integration tests with mocks just to achieve a passing result.

## 12. FINAL VERIFICATION

Run:

- Full Python test suite.
- Redis integration tests.
- Database integration tests.
- Ruff.
- Frontend unit tests.
- ESLint.
- Prettier.
- TypeScript.
- Production frontend build.
- Playwright E2E.
- Docker health checks.
- Dependency audits.
- Secret scanning.
- Git whitespace checks.

Clearly distinguish:

- PASS: Actually executed and passed.
- FAIL: Executed and failed.
- BLOCKED: Required infrastructure or credentials unavailable.
- SKIPPED: Intentionally not executed.

## 13. DOCUMENTATION

Create:

`docs/prompt19-live-acceptance.md`

Include:

- Testing environment.
- Actual model and provider.
- Real Redis configuration (without credentials).
- Live Groq request results.
- Conversation memory evidence.
- Session isolation evidence.
- Business database results.
- SSE streaming measurements.
- Browser test results.
- Performance measurements.
- Security findings.
- Remaining issues.

Update README and AI_NOTES where appropriate.

Preserve all previous evaluation reports.

## 14. GITHUB DELIVERY — MANDATORY

Create:

`prompt19-live-acceptance`

After completing implementation and verification:

1. Review the full Git diff.
2. Scan for secrets.
3. Stage only intended files.
4. Run final tests.
5. Check staged diff.
6. Commit:

`test(chatbot): verify live hybrid AI and persistent memory`

7. Push to GitHub.
8. Fetch the remote branch.
9. Verify the exact remote commit SHA.
10. Verify clean working tree.
11. Verify main remains untouched.

Never force-push.

Respect Codex and platform permission controls. Proceed autonomously with routine non-destructive project operations, but pause if a sensitive or externally consequential action requires approval.

Do not claim success without actual verification.

## 15. FINAL REPORT

Report:

1. Source and destination branches.
2. Live Groq results.
3. Real Redis memory results.
4. Browser refresh persistence.
5. Multi-customer session isolation.
6. Product and pricing results.
7. Complete conversation test results.
8. SSE streaming results.
9. Performance benchmarks.
10. Security findings.
11. Full regression results.
12. PASS / FAIL / BLOCKED / SKIPPED release gates.
13. GitHub commit link.
14. Remaining limitations.

Do not deploy externally.

STOP after completing Prompt 19.

The objective is to prove that Brew Buddy actually works as a complete conversational AI application, not merely that its individual components pass isolated tests.
```

## Prompt 20

User attachment · 2026-12-12T10:16:09.569Z

```text
# PROMPT 20 — DAILY BREW FREE CLOUD DEPLOYMENT ON RENDER

Act as a Senior DevOps Engineer, Cloud Engineer and Application Security Engineer.

Repository:
https://github.com/Akshay111962/daily-brew-support

Source branch:
`prompt19-live-acceptance`

Source commit:
`c3d73a5208a222ea8c0d360d69635091854c2b18`

Create branch:
`prompt20-render-free-deployment`

## 1. OBJECTIVE

Prepare and deploy the existing Daily Brew application on Render using only free-tier services.

My budget is strictly ₹0.

Do not purchase anything, select paid plans, upgrade subscriptions, enable paid resources, purchase domains or configure paid API usage.

The final goal is a public Daily Brew demo URL containing:

- Existing React storefront.
- Brew Buddy AI chatbot.
- Direct Groq LLM integration.
- Persistent conversational memory while Redis remains available.
- Hybrid RAG.
- Synthetic coffee catalogue.
- Product recommendations.
- Fictional outlets and inventory.
- Protected staff dashboard.
- Order tracking and support tickets.

Preserve the current design and working functionality.

Follow complete loop engineering:

Inspect → Research → Plan → Implement → Test → Debug → Retest → Verify → Document → Commit → Push → Deploy → Verify hosted application.

Proceed autonomously with routine, non-destructive engineering operations. Respect platform permissions and required account approvals.

## 2. INSPECT EXISTING PROJECT

Inspect:

- Dockerfile.
- Docker configuration.
- FastAPI application.
- React production build.
- Environment settings.
- SQLite business database.
- SQLite support database.
- Redis memory and session management.
- Groq provider.
- SSE streaming.
- Authentication and authorization.
- Health and readiness endpoints.
- Synthetic data generation scripts.
- Prompt 19 acceptance report.
- Existing production security and licensing reports.

Verify the source branch and commit.

Preserve all previous development work.

Identify deployment-specific changes rather than unnecessarily rewriting the application.

## 3. RESEARCH CURRENT RENDER FREE TIER

Read official documentation:

- https://render.com/docs/free
- https://render.com/docs/blueprint-spec
- https://render.com/docs/web-services
- https://render.com/docs/docker
- https://render.com/docs/key-value
- https://render.com/docs/disks
- https://render.com/docs/environment-variables
- https://render.com/docs/health-checks
- https://render.com/pricing
- https://console.groq.com/docs/rate-limits

Verify current:

- Free compute limits.
- Monthly instance hours.
- Memory and CPU limits.
- Build pipeline limits.
- Bandwidth limits.
- Cold starts.
- Private networking.
- Key Value free-tier availability.
- HTTPS termination.
- Reverse proxy behaviour.
- SSE streaming compatibility.
- Groq free-tier quotas.

Record findings and trade-offs in `docs/RESEARCH_LOG.md`.

Do not rely on outdated deployment tutorials.

## 4. FINAL CLOUD ARCHITECTURE

Use:

- One Render Free Docker Web Service.
- One Render Free Key Value instance.
- Existing SQLite databases on ephemeral storage.
- Existing Groq API using its free tier.
- Render-provided HTTPS subdomain.

Serve the React production frontend through FastAPI using the existing Docker image architecture.

Keep browser requests same-origin.

Do not create:

- Paid web services.
- Paid Redis.
- Persistent disks.
- Paid PostgreSQL databases.
- Additional background workers.
- Paid monitoring services.
- Paid domains.

Choose Singapore if both free services are available there. Otherwise select a supported shared region.

## 5. CREATE RENDER BLUEPRINT

Create a root-level `render.yaml`.

Use Render's current official Blueprint schema.

Configure:

### Web service

- Service name: daily-brew.
- Type: web.
- Runtime: docker.
- Plan: free.
- Region: Singapore where supported.
- Health check path: /health.
- Existing Dockerfile.
- Required environment variables.
- Controlled deployment branch.

### Key Value service

- Service name: daily-brew-memory.
- Type: keyvalue.
- Plan: free.
- Same region as web service.
- No public network access.
- Internal connection URL.
- Explicitly nonpersistent free configuration.
- Appropriate memory eviction policy with safe failure behaviour.

Use supported Blueprint service references for the internal Redis connection string.

Keep secret values out of render.yaml.

Validate the Blueprint against the current official schema.

Explicitly verify that every requested service has plan `free`.

Do not use paid pre-deployment commands.

## 6. AUTOMATIC DATABASE INITIALIZATION

Render free web services do not provide persistent disks.

The application must automatically initialize its databases when starting on a fresh filesystem.

Implement an idempotent startup initialization workflow for:

- SQLite business schema.
- SQLite support schema.
- Five synthetic coffee products.
- Three fictional outlets.
- Inventory.
- Synthetic offers.
- Existing 1,000 synthetic orders.
- Existing 120 synthetic support tickets.

Requirements:

- Repeated startup must not duplicate records.
- Existing data must not be overwritten unnecessarily.
- Database initialization must use transactions where appropriate.
- Partial initialization must fail safely.
- No real customer information.
- No database credentials embedded in source code.
- Writable database paths compatible with the non-root Docker user.

Do not redesign the existing database architecture.

Document clearly that staff drafts and other SQLite changes may disappear on redeployment or instance restart.

## 7. DOCKER AND SERVER CONFIGURATION

Adapt the existing Docker configuration for Render.

Verify:

- FastAPI listens on `0.0.0.0`.
- Application binds to Render's assigned `PORT`.
- React production assets are included.
- The application runs as a non-root user.
- Required directories are writable.
- Database initialization runs before readiness.
- Graceful SIGTERM handling.
- Appropriate health and readiness checks.
- Efficient memory usage.
- Single application worker initially.

Render terminates HTTPS externally.

Do not require the application container to manage public TLS certificates itself.

Configure trusted proxy handling safely.

Do not blindly trust arbitrary forwarded headers.

Ensure Secure browser cookies continue to work behind Render's HTTPS proxy.

Test before deployment.

## 8. ENVIRONMENT VARIABLES AND SECRETS

Inspect the actual application settings and determine the exact required variable names.

Configure the existing equivalents of:

- LLM_PROVIDER=groq
- LLM_MODEL=openai/gpt-oss-20b
- LLM_API_KEY
- SUPPORT_STAFF_API_KEY
- DAILY_BREW_API_KEY
- DAILY_BREW_WEB_ORIGIN
- Redis internal connection URL
- Business database path
- Support database path
- Application environment
- Rate-limit configuration
- Conversation memory configuration
- Free-demo resource limits

Verify that the configured Groq model remains available on its free tier.

Do not invent environment variable names without inspecting the code.

Create safe configuration examples.

Never:

- Commit .env files.
- Print API keys.
- Put API keys in frontend JavaScript.
- Expose Redis credentials.
- Commit staff passwords.
- Include secrets in documentation.

Use Render Dashboard secret environment variables.

Generate secure application and staff secrets using a cryptographically secure random generator.

Tell me which values I must enter manually.

## 9. REDIS CONVERSATIONAL MEMORY

Connect the existing Redis conversation memory implementation to Render's free Key Value service.

Use private networking only.

Preserve:

- 30-minute inactivity expiration.
- 24-hour absolute session expiration.
- Session isolation.
- Secure cookies.
- Bounded conversation history.
- Conversation restoration.
- Clear Chat.
- Customer preferences.
- Product context.

Validate compatibility between the existing Redis client and Render Key Value.

Do not expose Redis to the public internet.

Do not require a paid Redis feature.

Clearly disclose that memory can be lost when the free Key Value instance restarts.

Preserve existing fail-closed behaviour for security-sensitive operations when Redis is unavailable.

## 10. GROQ FREE-TIER PROTECTION

The public chatbot must not consume unlimited LLM requests.

Verify my Groq account is using the free plan before performing live inference.

Do not enable paid inference.

Implement configurable conservative demo limits.

Suggested starting limits:

- Maximum 10 LLM requests per minute globally.
- Maximum 100 LLM requests per day globally.
- Maximum 5 LLM requests per minute per customer session.
- Bounded concurrent LLM requests.
- Bounded prompt and completion sizes.

Adjust these values downward if necessary based on the actual Groq model and account limits.

Count all provider calls, including corrections, verification and streaming requests.

Use Redis-backed atomic counters.

Add protection against repeated anonymous session creation and abuse.

When the free quota is reached:

- Continue supporting deterministic responses.
- Continue supporting catalogue queries.
- Continue supporting available non-LLM business features.
- Return a friendly temporary-unavailability message for LLM-dependent questions.
- Handle HTTP 429 and Retry-After correctly.

Do not automatically switch to a paid provider.

If global quota tracking is unavailable, block LLM calls rather than allowing unlimited inference.

Do not generate artificial keep-alive traffic to bypass Render free-tier restrictions.

## 11. PUBLIC DEMO SECURITY

Preserve existing:

- CSRF protection.
- Origin validation.
- Secure cookies.
- HttpOnly cookies.
- SameSite restrictions.
- Staff authentication.
- Redis session isolation.
- Rate limiting.
- Input validation.
- SQL injection protection.
- Prompt injection protection.
- Answer verification.

Configure the exact hosted HTTPS origin.

Do not use wildcard CORS unnecessarily.

The public storefront and Brew Buddy can be accessible without staff credentials.

The staff dashboard and internal order APIs must remain protected.

Never publish staff credentials in the repository or README.

Do not expose private debugging endpoints, secrets or internal database files.

Disable or protect unnecessary API documentation endpoints in the hosted environment.

All customer records and outlet information must remain explicitly synthetic.

## 12. LICENSING AND PROVENANCE GATE

Inspect the existing Prompt 14 and Prompt 15 security and release reports.

The project currently has unresolved licensing and provenance gates.

Reassess them against the exact image and source revision intended for deployment.

Determine:

- Applicable software distribution obligations.
- Required license notices.
- Corresponding-source obligations, where applicable.
- Container vulnerability findings.
- SBOM generation.
- Build provenance.
- Differences between hosting a demo and distributing a container image.

Do not assume these requirements disappear because the application is free or academic.

Do not publish a container image publicly.

Do not disable security checks to obtain a passing result.

If an existing release policy requires human approval, report the specific requirement and stop before public deployment until it is resolved or properly authorized.

Do not represent the demo as production-ready.

## 13. FRONTEND FREE-DEMO EXPERIENCE

Preserve the existing website design.

Add only minimal deployment-related functionality:

- Friendly handling of cold starts and temporary API unavailability.
- Clear demo-data notice.
- Friendly Groq quota-exhaustion response.
- Proper retry handling.
- Existing conversation restoration.

Do not redesign the UI.

If a visual redesign becomes necessary, ask me for my saved design reference before implementing it.

## 14. LOCAL DEPLOYMENT REHEARSAL

Before pushing:

Build and run the application using an environment that resembles Render.

Verify:

- Docker starts correctly.
- Dynamic PORT binding.
- Automatic database initialization.
- React frontend loading.
- Redis connectivity.
- Health endpoint.
- Readiness endpoint.
- Direct LLM routing.
- Product catalogue.
- Budget filtering.
- Conversation memory.
- Streaming.
- Staff authentication.
- Database initialization after ephemeral storage loss.

Simulate a restart with a fresh disposable database directory.

Verify that all synthetic seed data is restored.

Never delete my existing local databases.

Use mocked Groq responses for most verification.

## 15. GITHUB COMMIT AND PUSH

Create:

`prompt20-render-free-deployment`

After local verification:

1. Inspect complete Git diff.
2. Check for credentials and secrets.
3. Stage intended files only.
4. Run regression tests.
5. Run lint and formatting checks.
6. Run frontend production build.
7. Validate render.yaml.
8. Run Git whitespace checks.
9. Commit:

`feat(deploy): configure zero-cost Render demo hosting`

10. Push the branch to GitHub.
11. Fetch remote references.
12. Verify the exact remote SHA.
13. Verify the working tree is clean.

Do not force-push.

Do not merge into main automatically.

## 16. RENDER DEPLOYMENT

If an official supported Render integration or CLI is available and authenticated, use it subject to platform permissions.

Otherwise provide exact Render Dashboard instructions.

Use:

https://dashboard.render.com/

Deployment process:

1. Connect the GitHub repository.
2. Select `prompt20-render-free-deployment`.
3. Create the Blueprint deployment from render.yaml.
4. Verify that all services are free.
5. Configure secrets.
6. Verify private Key Value networking.
7. Obtain the actual Render HTTPS URL.
8. Configure the exact application origin.
9. Complete the deployment.
10. Inspect deployment logs.

Do not add a payment method.

Do not authorize paid services.

Do not use paid deployment resources.

If any action requires account authentication or external deployment approval, request only that necessary action.

Do not fabricate a live URL.

## 17. HOSTED ACCEPTANCE TESTING

After actual deployment, verify the public URL.

Test:

- Storefront opens.
- HTTPS works.
- Brew Buddy opens.
- Greeting.
- Bot identity.
- General question through direct LLM.
- Product catalogue.
- Coffee prices.
- Coffee under ₹200.
- Popularity.
- Product recommendation.
- Outlet inventory.
- Conversation context.
- Browser refresh.
- Clear Chat.
- Medical safety.
- RAG storage instructions.
- SSE streaming.
- Staff authentication.
- Unauthorized API rejection.
- Global LLM quotas.

Use separate browser sessions to test customer isolation.

Test desktop and mobile layouts.

Use a small live Groq request budget and respect the confirmed free-tier limits.

Verify that the actual hosted deployment works rather than only the local application.

Do not perform uncontrolled public load testing.

## 18. DOCUMENTATION

Create:

`docs/prompt20-render-free-deployment.md`

Include:

- Deployment architecture.
- Render configuration.
- Current free-tier limits.
- Environment variable setup.
- Database initialization.
- Redis configuration.
- Groq quota protection.
- Security and licensing checks.
- Deployment instructions.
- Hosted acceptance results.
- Cold-start limitations.
- Ephemeral storage limitations.
- Troubleshooting.
- Remaining limitations.

Update README with:

- Actual verified live URL, when available.
- Demo disclaimer.
- Local setup instructions.
- Hosted deployment instructions.
- Existing project features.

Preserve previous benchmarks and AI session records.

After hosted verification, commit and push the final documentation update and verify the remote SHA.

## 19. FINAL REPORT

Report:

- Source branch and commit.
- Deployment branch and commit.
- Render Blueprint validation.
- Docker build results.
- Database initialization results.
- Redis connection results.
- Free Groq configuration.
- Cost protection.
- Security and licensing status.
- Regression test results.
- Render deployment status.
- Actual public URL.
- Hosted acceptance results.
- Remaining manual actions.

Clearly distinguish PASS, FAIL, BLOCKED and SKIPPED.

Expected hosting cost: ₹0 within verified free-tier limits.

If actual deployment cannot proceed because of authentication, licensing, free-tier availability or another external blocker, complete all safe preparation and provide exact manual steps.

Do not spend any money.

STOP after completing Prompt 20.
```
