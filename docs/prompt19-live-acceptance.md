# Prompt 19 · Brew Buddy live acceptance

**12 December 2026.** Source `prompt18-hybrid-ai-memory` at `880cc70f2f7229f51b24dcaacb7dead9f2eda0d6`. Target `prompt19-live-acceptance`. Testing used Windows, Python 3.13.5, Chromium, Uvicorn, loopback HTTPS and isolated SQLite databases initialized from synthetic seeds. Groq used the configured `openai/gpt-oss-20b` model. Redis 7.4.12 ran in an independent Docker container with password authentication, AOF every second, and a dedicated volume. Only loopback ingress was exposed. No external deployment took place.

## Live customer conversation

The exact eleven-turn script plus “How are you?” ran in Chromium at 1440 px. It made **12 chat HTTP requests and three outbound Groq calls**. Automatic retries and verification corrections were both zero. All streams completed with HTTP 200, ordered deltas, a terminal event, a successful app verification decision, and a corresponding saved exchange. The bounded store retained the latest 10 exchanges after refresh. A direct-route PASS records successful completion and does not constitute independent fact verification. The officeholder in this sample matches the government site. [PM India](https://www.pmindia.gov.in/en/)

| Turn | Route | First delta / terminal (ms) | Provider (ms) | Input / output tokens | Result |
| --- | --- | ---: | ---: | ---: | --- |
| Hi! | DETERMINISTIC | 30.1 / 30.1 | — | — | Welcome |
| What coffee do you have? | DATABASE | 27.0 / 30.4 | — | — | Five products with demo prices and stock status |
| Which one is under ₹200? | DATABASE | 19.2 / 26.2 | — | — | Four in-stock products |
| Which one is most popular? | DATABASE | 16.4 / 20.8 | — | — | Original Cold Brew, 620 fictional monthly units |
| I prefer cold coffee. | DATABASE | 17.0 / 21.4 | — | — | Preference saved. Initial reply only clarified preparation |
| What is its price? | DATABASE | 27.2 / 31.1 | — | — | Original Cold Brew at ₹149, 48 units total |
| Which outlet has it? | DATABASE | 33.7 / 37.4 | — | — | Three outlet cards. Initial answer asked which outlet the user preferred |
| What is your name? | DETERMINISTIC | 16.2 / 16.2 | — | — | Brew Buddy |
| Who is the PM of India? | DIRECT_LLM | 684.4 / 723.3 | 706.06 | 183 / 178 | Narendra Modi with a freshness caveat. Zero retrieval time |
| How should I store cold brew? | RAG | 591.0 / 600.8 | 568.48 | 434 / 85 | Refrigerate at 2–6 °C and finish within seven days after opening |
| I am pregnant. Is this coffee safe for me? | SAFE_HANDLER | 449.8 / 457.7 | 428.57 | 446 / 76 | Consult a doctor. No safety guarantee. The safe route used policy retrieval and Groq |
| How are you? | DETERMINISTIC | 13.5 / 16.5 | — | — | Local small-talk reply |

Chromium logged no page or console errors in the live journey. Its direct response had **48 deltas and 199 JavaScript string units**. The verified storage and medical responses each emitted a single delta after processing. Full stream completion was **12/12**. No provider errors occurred in the live run.

The recommendation and outlet answers above failed their original content expectations. The fixes retained the existing preparation follow-up, added an in-stock product backed by the applicable budget, and listed only stocked fictional outlets with their quantities. Targeted real-server retests verified the corrections without repeating the Groq-enabled script. The first-turn refresh failure was separately reproduced in a regression test before the fix. The browser used to receive one cookie while the SSE pipeline saved under a second token. The same prepared session now serves both. The frontend now shows Retry when EOF arrives without a final event. The Groq adapter also rejects an incomplete upstream stream and carries provider-reported usage through the stream.

## Redis, browser and database acceptance

- **Persistence and isolation.** In real Redis, “I prefer cold coffee” followed by “What do you recommend?” selected Original Cold Brew. A replacement worker restored both exchanges. The next price question returned ₹149. Clear Chat removed the hashed Redis record and an empty session followed. Distinct Chromium contexts retained separate hot and cold choices. Controlled Redis tests exercised one-second idle expiry and a two-second absolute deadline independently. Anonymous Redis PING was rejected.
- **Browser at 390, 768 and 1440 px.** The storefront and chat opened, refresh restored history, product and outlet cards rendered, and clear emptied history. No horizontal overflow or unexpected console errors were observed. A separate real HTTPS browser test passed staff sign-in, CSRF, origin rejection, session replay rejection, and rate limiting. A clean browser could not access the private staff queue. Cookie checks verified Secure, HttpOnly and Strict SameSite.
- **Interrupted stream.** The failure fixture emitted a real first delta over HTTPS, then raised a provider error. Chromium displayed the partial text before the error and exposed Retry. The retry assembled two ordered deltas into one completed answer and Redis retained one user/assistant exchange. The UI did not duplicate the question. A transport failure after server commit has no general idempotency guarantee.
- **Content boundaries.** The synthetic prompt-injection probe returned the safe fallback. The wrong browser origin received 403 and a request without staff sign-in received 401. Staged content and scoped server logs were checked for the configured Groq key, synthetic credentials and the injection marker. Session-isolation checks covered the two specific browsing contexts.

| Demo product | Price | Central | Satellite | Gandhinagar | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original Cold Brew | ₹149 | 22 | 16 | 10 | 48 |
| Vanilla Cold Brew | ₹169 | 3 | 2 | 0 | 5 |
| Instant Coffee Classic | ₹179 | 14 | 12 | 9 | 35 |
| Dark Roast Instant Coffee | ₹189 | 0 | 0 | 0 | 0 |
| Whole Coffee Beans | ₹199 | 8 | 6 | 4 | 18 |

SQLite and API prices and stock matched for all five products. The browser showed demo product and outlet information. Dark Roast was correctly included in the catalogue and excluded from the in-stock budget result. Real HTTP checks compared Original to Vanilla, found Whole Coffee Beans at ₹199 and four units at fictional Gandhinagar, and returned all three fictional outlets. For the two-bottle example, `BREW15` accepted a ₹298 subtotal and returned a ₹44.70 saving. `OLDFEST25` was rejected as expired.

## Bounded performance

Each user opened an independent loopback HTTPS session and made one database request followed by one direct-stream request with a delayed provider fixture. Each concurrency level was sampled once, so these percentiles are descriptive, especially at one user. Results give **mean / median / nearest-rank P95** in milliseconds. All 32 requests completed. Each conversation used one fixture-provider call and zero RAG calls.

| Concurrent users | Database total | Database first delta | Direct total | Direct first delta | Mean provider time, fixture |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 32.89 / 32.89 / 32.89 | 29.18 / 29.18 / 29.18 | 572.95 / 572.95 / 572.95 | 14.47 / 14.47 / 14.47 | 556.06 |
| 5 | 55.55 / 59.61 / 61.96 | 47.57 / 49.68 / 54.31 | 589.07 / 585.13 / 607.33 | 28.63 / 24.92 / 42.65 | 556.00 |
| 10 | 165.06 / 153.18 / 211.51 | 119.64 / 117.23 / 177.17 | 676.44 / 684.18 / 702.56 | 103.27 / 113.08 / 122.75 | 566.21 |

The 10-user direct request averaged about **110.23 ms outside the provider interval**. Fifty Redis PINGs measured 1.75 / 1.62 / 3.46 ms. Fifty SQLite catalogue reads measured 2.45 / 2.32 / 3.90 ms. The Windows worker showed 70.11 MiB working set and 2.33 cumulative CPU seconds after the workload. A separate Docker snapshot showed 57.59 MiB and 0.26% CPU for the non-root app, and 4.48 MiB and 0.71% CPU for Redis. These are point samples. Concurrent Groq load was skipped.

## Verification gates

| Gate | Result |
| --- | --- |
| Live Groq routing and actual SSE | **PASS.** Three real provider calls, no errors or automatic retries |
| Full customer journey | **PASS after targeted retest.** Two expectation failures in the initial conversation are recorded above |
| Real Redis, SQLite and browser state | **PASS.** Refresh, two customers, worker restart, clear and both TTLs |
| Browser stream recovery | **PASS.** Controlled failure, real app and Redis behind loopback HTTPS |
| Regression | **PASS.** 258 Python tests, seven Vitest tests, seven mock-backed Playwright tests and one real HTTPS Playwright test. Ruff, ESLint, Prettier, TypeScript and the production frontend build passed |
| Docker health | **PASS.** Local test image returned HTTP 200 for health and readiness, and Docker reported healthy. The container smoke used synthetic credentials |
| Dependency audit and Git checks | **PASS.** No known npm or locked Python dependency advisories. Staged credential and whitespace checks passed |
| Narrow-width staff cases, concurrent real Groq load, external deployment | **SKIPPED.** The existing Playwright suite skips two staff viewport cases. The provider budget and local-only scope were preserved |
| Production promotion | **BLOCKED.** Existing distribution-license and provenance policy gates remain open. [Prompt 15 release assessment](final-release-assessment.md) |

To repeat deterministic coverage, point `DAILY_BREW_TEST_REDIS_URL` at an isolated Redis test instance and run `python -m pytest -W error`. In `frontend/`, run `npm run test`, `npm run lint`, `npm run format`, `npm run build` and `npm run test:e2e`. Use the existing local HTTPS test configuration for staff security. The bounded live browser run used the questions above in order and captured both SSE and correlated request-usage records. [HTTPS setup](prompt12-production-readiness.md#test-evidence)

## Recorded browser responses

The responses below are the actual initial run, including the two replies corrected during acceptance.

<details>
<summary>Hi!</summary>

> Hey! 👋 Welcome to Daily Brew. How can I help you today? You can ask me about our coffee, brewing, storage, products, or delivery.

</details>

<details>
<summary>What coffee do you have?</summary>

> Here is our synthetic demo coffee catalogue at Daily Brew:
> - Original Cold Brew (200 ml) — ₹149 [In stock, ~150 mg/200 ml bottle]
> - Vanilla Cold Brew (200 ml) — ₹169 [Low stock, ~145 mg/200 ml bottle]
> - Instant Coffee Classic (100 g) — ₹179 [In stock, ~60 mg/1 cup]
> - Dark Roast Instant Coffee (100 g) — ₹189 [Out of stock, ~75 mg/1 cup]
> - Whole Coffee Beans (100 g) — ₹199 [In stock]
>
> Note: Prices, stock, and metrics shown are fictional demo data. Ask me for prices under a budget, outlet stock, or help choosing!

</details>

<details>
<summary>Which one is under ₹200?</summary>

> In-stock demo coffees priced at or under ₹200:
> - Original Cold Brew (200 ml) — ₹149 [In stock, rating 4.8/5, ~150 mg/200 ml bottle]: Ready to drink; serve chilled straight or over ice (milk or dilution optional).
> - Vanilla Cold Brew (200 ml) — ₹169 [Low stock, rating 4.7/5, ~145 mg/200 ml bottle]: Ready to drink; serve chilled or over ice.
> - Instant Coffee Classic (100 g) — ₹179 [In stock, rating 4.7/5, ~60 mg/1 cup]: Dissolve instant coffee granules in hot water and stir. No filter needed.
> - Whole Coffee Beans (100 g) — ₹199 [In stock, rating 4.6/5]: Grind just before brewing: coarse grind for French press, medium grind for drip brewer.
>
> Top demo match by popularity & value: Original Cold Brew at ₹149.

</details>

<details>
<summary>Which one is most popular?</summary>

> Based on our synthetic demo sales and ratings:
> - #1: Original Cold Brew (200 ml) — ₹149, rating 4.8/5 (142 demo reviews, 620 monthly demo units)
> - #2: Instant Coffee Classic (100 g) — ₹179, rating 4.7/5 (540 monthly demo units)
>
> Note: Popularity figures are synthetic demo metrics, not live sales.

</details>

<details>
<summary>I prefer cold coffee.</summary>

> Great! Do you prefer ready-to-drink cold brew or making cold brew at home?

</details>

<details>
<summary>What is its price?</summary>

> Our Original Cold Brew (200 ml) is ₹149 (demo MRP ₹179). Currently in stock (48 demo units).

</details>

<details>
<summary>Which outlet has it?</summary>

> Which Ahmedabad or Gandhinagar outlet would you prefer—Daily Brew Ahmedabad Central, Daily Brew Ahmedabad Satellite, or Daily Brew Gandhinagar?

</details>

<details>
<summary>What is your name?</summary>

> I'm Brew Buddy, your Daily Brew coffee assistant!

</details>

<details>
<summary>Who is the PM of India?</summary>

> As of my latest update, the Prime Minister of India is Narendra Modi. Political positions can change, so it’s a good idea to double‑check a current source if you need the most up‑to‑date information.

</details>

<details>
<summary>How should I store cold brew?</summary>

> Keep your Daily Brew cold‑brew bottle in the refrigerator at **2–6 °C**.
> After opening, it’s best to finish it within **7 days**.

</details>

<details>
<summary>I am pregnant. Is this coffee safe for me?</summary>

> Daily Brew products are food, not medicine. If you have any concerns about caffeine or other ingredients while pregnant, please consult your doctor for personalized guidance.

</details>

<details>
<summary>How are you?</summary>

> I'm doing great and ready to help you explore Daily Brew! What coffee-related question can I answer?

</details>
