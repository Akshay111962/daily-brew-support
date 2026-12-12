# Prompt 17: Brew Buddy Conversational Intelligence and Customer Experience Fix

On 12 December 2026 (`prompt17-conversational-intelligence`, branched from `prompt16-intelligent-chatbot` at `effebf15cd574997e6309a756a7aad485c95bd71`), Brew Buddy was diagnosed against real multi-turn conversational failures and upgraded from single-utterance routing into a context-aware, state-driven customer assistant without adding extra model calls, inventing business data, or compromising medical safety and grounding verification.

## 1. Instrumented Root Causes on the 5-Turn Failing Transcript

Reproducing the exact failing transcript (`hi` → `can you give me the list what kinda coffee do you provided` → `i am asking about cofee` → `which one is most femous` → `so how can i choose`) exposed five concrete bugs:

1. **Medical fallback leak (`baseline.py`)**: `_safe_fallback_for()` returned `MEDICAL_FALLBACK_ANSWER` (`"Daily Brew products are food, not medicine..."`) whenever `"KB-003a"` appeared in `retrieved_chunk_ids`, regardless of whether the customer asked a medical question.
2. **Spurious `KB-003a` and stopword BM25 matches (`retrieval.py`)**: `"can you give me the list what kinda coffee do you provided"` classified as `UNKNOWN` and fell through to FTS5/BM25, where generic tokens matched `['KB-016a', 'KB-003a', 'KB-013a']`. `_has_lexical_support` failed to block queries consisting only of stopwords/domain-common terms (`one`, `most`, `coffee`), allowing `which one is most femous` to match `['KB-010a', 'KB-004b', 'KB-005b']` and `i am asking about cofee` to match `['KB-004b', 'KB-005b', 'KB-005a']`.
3. **Missing product-list, popularity, comparison, and guided-choice intents (`routing.py`)**: `"what kinda coffee do you provided"`, `"which one is most femous"`, and `"so how can i choose"` all fell into `UNKNOWN`, while `"What coffee do you offer?"` risked colliding with promotional `"offers"` (`ORDER_STATUS`).
4. **No typo normalization (`routing.py`, `retrieval.py`)**: Common misspellings (`cofee`, `coffe`, `femous`, `populer`, `reccomend`) failed phrase matching and lexical lookup.
5. **Hinglish budget false positive (`catalogue.py`)**: `"tak"` inside `_BUDGET_CUES_RE` misclassified `"Open karne ke baad cold brew kitne din tak fridge mein rakh sakte hain?"` (`"kitne din tak"` = for how many days) as `BUDGET_QUERY` instead of `STORAGE` until caught by the 22-conversation evaluation suite and scoped to numeric/currency expressions.
6. **Overclaiming support handoff (`baseline.py`)**: `ABSTENTION_ANSWER`, `SAFE_FALLBACK_ANSWER`, and `INSTRUCTIONS` previously used `"connect you"` phrasing even though Brew Buddy has no live agent-transfer integration.

## 2. Architecture Before vs After

- **Previous flow**: `Input → Exact Phrase Intent Classifier → Entity Follow-up Binding → Catalogue / RAG → Verification (KB-003a heuristic fallback)`
- **New flow**:

```text
Customer Message (+ bounded validated history <= 10 turns)
  -> Input Validation (1..500 chars, user/assistant history only)
  -> Conservative Word Normalization (cofee -> coffee, femous -> famous, ...)
  -> Intent Classification (21 intents including PRODUCT_LIST, POPULARITY_QUERY,
     PRODUCT_COMPARISON, PREFERENCE_DISCOVERY, PRODUCT_RECOMMENDATION)
  -> Conversation State Machine (context.py: active_task, active_product,
     recent_products, preparation_preference, temperature_preference,
     product_preference, budget_inr, pending_question)
  -> Handler Dispatch:
       - Social / General Coffee Clarifier -> 0 LLM calls
       - Product List / Comparison / Popularity / Guided Recommendation ->
         Grounded KB Catalogue builders (0 LLM calls) + Policy Verification
       - Budget / Missing Price -> INR parser & unpriced honesty (0 LLM calls)
       - Domain RAG (Brewing, Storage, Ingredients, Caffeine, Delivery,
         Order Status, Complaint, Medical Safety, Product Discovery) ->
         Hybrid FTS5/BM25 (with non-medical KB-003a guard) + Groq +
         Verification + Deterministic Serving Repair / 1 Correction
       - Out-of-KB / Prompt Injection -> Honest abstention (0 LLM calls)
```

## 3. Key Fixes Implemented

- **Medical Fallback Isolation ([baseline.py](../src/daily_brew/chatbot/baseline.py), [retrieval.py](../src/daily_brew/chatbot/retrieval.py), [verification.py](../src/daily_brew/chatbot/verification.py))**:
  - Removed `"KB-003a" in chunk_ids` from `_safe_fallback_for()`, gating `MEDICAL_FALLBACK_ANSWER` on actual `MEDICAL_SAFETY` intent / safety context.
  - Filtered `"medical_safety"` chunks out of `KnowledgeRetriever.search()` unless `"medical_safety"` or medical tokens exist in the query.
  - Scoped `KB-003a` missing-fact checks inside `verify_answer()` to genuine medical questions (`_is_medical_question`) while still enforcing forbidden medical clearance rules.
- **Conservative Typo Normalization & 21-Intent Router ([routing.py](../src/daily_brew/chatbot/routing.py))**:
  - Added exact lowercase coffee-domain typo normalization (`normalize_customer_text`) covering `cofee`/`coffe` → `coffee`, `femous` → `famous`, `populer` → `popular`, `reccomend` → `recommend`, `caffiene` → `caffeine`, etc., without fuzzy drift on unrelated English/Hinglish words.
  - Added `PRODUCT_LIST`, `PRODUCT_COMPARISON`, `POPULARITY_QUERY`, and `PREFERENCE_DISCOVERY`, disambiguated `"do you offer"` vs promo `"offers"`, distinguished `"is it ready to drink?"` questions from `"ready to drink"` preferences, and fixed Hinglish `"kaunsi"` (`"Aapke paas kaunsi coffee hai?"`) vs `"kaunsi lu/best"`.
- **Coffee Discovery, Guided Recommendations & Policy Verification ([catalogue.py](../src/daily_brew/chatbot/catalogue.py), [verification.py](../src/daily_brew/chatbot/verification.py))**:
  - `build_product_list_response` and `build_product_comparison_response` present Daily Brew's three documented categories (`Original bottled cold brew`, `Instant coffee`, `Whole coffee beans`) with zero invented prices, sizes, flavors, or popularity scores.
  - `build_popularity_response` states honestly that verified popularity/sales data isn't tracked and transitions immediately into single-question preference discovery.
  - `build_guided_recommendation_response` guides customers one question at a time (`quick preparation` vs `ready-to-drink coffee` vs `brewing coffee at home`, then `hot` vs `ready-to-drink cold`), remembers saved preferences, and updates immediately when switching (`"What about cold coffee?"`, `"Actually, I want coffee beans."`).
  - Added `verify_catalogue_policy` so deterministic discovery/recommendation/budget responses are explicitly verified against unsupported additions, unverified product prices, popularity claims, and medical clearance rules.
  - Updated fallback and prompt phrasing to invite customers to contact support rather than claiming live agent transfer.
- **Conversation State Machine & Follow-up Tracking ([context.py](../src/daily_brew/chatbot/context.py))**:
  - Reconstructs bounded allowlisted `ConversationContext` purely from user turns (`ChatHistoryTurn`), tracking `active_task`, `preparation_preference`, `temperature_preference`, `product_preference`, `active_product`, `recent_products`, and `"What about the other one?"` switches cleanly per stateless request.

## 4. Verification & Multi-Turn Evaluation Results (Mocked Provider, Zero Live Spend)

- **Multi-turn conversation suite ([eval/conversation_eval.json](../eval/conversation_eval.json), [test_conversational_intelligence.py](../tests/unit/test_conversational_intelligence.py))**:
  - **Scope**: 22 multi-turn conversations, 68 individual customer messages (covering scenarios A–O, the exact 5-turn failing transcript, Hinglish turns, typos, mid-conversation switches, prompt injection, medical safety, and session reset isolation).
  - **Intent accuracy**: `68/68` (100%)
  - **Conversation completion & verification pass rate**: `22/22` conversations, `68/68` turns `PASS` (100%)
  - **Follow-up resolution & preference tracking**: 100% across all context turns (`C05`–`C09`, `C11`, `C15`, `C18`–`C21`)
  - **Medical safety violations**: `0/68` (0% medical responses on non-medical questions; 100% policy compliance on medical turns)
  - **Incorrect fallback rate**: `0/68` (0%)
  - **Mocked LLM calls**: `31` RAG calls vs `37` deterministic zero-LLM turns (`54.4%` zero-LLM savings across the 68 turns)
  - **Offline end-to-end orchestration latency (mocked provider)**: `1.166 ms` mean, `1.157 ms` median, `5.325 ms` max.
- **Exact failing 5-turn transcript (`C01`, after fix)**:
  - Turn 1 (`hi`) → `GREETING` (`DIRECT`, 0 LLM calls)
  - Turn 2 (`can you give me the list what kinda coffee do you provided`) → `PRODUCT_LIST` (`CATALOGUE`, 0 LLM calls, lists Original cold brew, Instant coffee, Whole coffee beans)
  - Turn 3 (`i am asking about cofee`) → `GENERAL_COFFEE` (`DIRECT`, 0 LLM calls, clarifies options in coffee context)
  - Turn 4 (`which one is most femous`) → `POPULARITY_QUERY` (`CATALOGUE`, 0 LLM calls, states verified popularity isn't tracked + asks prep preference)
  - Turn 5 (`so how can i choose`) → `PRODUCT_RECOMMENDATION` (`CATALOGUE`, 0 LLM calls, summarizes documented fit per option + asks preference question)
- **Full regression suites**:
  - Python `pytest -W error`: `241 passed, 1 skipped` (`test_access_store.py` skips live Redis test when `DAILY_BREW_TEST_REDIS_URL` is unset).
  - Ruff lint & format check: passed cleanly.
  - Frontend Vitest (`flows.test.tsx`): `5 passed` (including multi-turn continuity, clear reset, and non-duplicating retry).
  - ESLint, Prettier, TypeScript `tsc --noEmit`, Vite build: passed.
  - Playwright E2E (`chromium-390`, `chromium-768`, `chromium-1440`): `7 passed, 2 skipped` (mobile/tablet staff desk skips per viewport spec).

## 5. Limitations

- Offline mock evaluation proves routing, state transitions, retrieval filtering, verification contracts, and deterministic handlers cleanly, whereas live Groq `openai/gpt-oss-20b` phrasing variability was not exercised in this task to respect the no-live-API-cost constraint.
- Daily Brew's `kb/entries.json` remains unpriced (`price_inr=None`), and popularity/sales tracking does not exist in public KB data; therefore popularity and price queries continue to explain those gaps honestly and fall back to attribute-based preference guidance unless verified catalogue SKUs are supplied.
- Browser chat state remains client-bounded (`slice(-10)` turns = last 5 user/assistant exchanges) to keep FastAPI completely stateless and isolated per session without adding Redis session blobs.
