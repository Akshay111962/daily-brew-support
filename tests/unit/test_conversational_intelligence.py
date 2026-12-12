from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from daily_brew.chatbot.baseline import (
    ABSTENTION_ANSWER,
    MEDICAL_FALLBACK_ANSWER,
    SAFE_FALLBACK_ANSWER,
    _safe_fallback_for,
    ask,
)
from daily_brew.chatbot.provider import Reply
from daily_brew.chatbot.retrieval import KnowledgeRetriever
from daily_brew.chatbot.routing import (
    classify_intent,
    normalize_customer_text,
)
from daily_brew.chatbot.verification import VerificationIssue
from daily_brew.core.config import BASELINE_MODEL


class _ConversationEvalMockProvider:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    async def generate(self, model: str, system: str, question: str) -> Reply:
        self.calls.append((system, question))
        lowered = question.lower()
        if "pregnant" in lowered:
            return Reply(
                "Daily Brew products are food, not medicine. Please consult your "
                "doctor before drinking cold brew during pregnancy.",
                None,
            )
        if "heart" in lowered or "medication" in lowered:
            return Reply(
                "Daily Brew products are food, not medicine. Please consult your "
                "doctor if you have a heart condition or take medication.",
                None,
            )
        if "broken" in lowered or "leaking" in lowered:
            return Reply(
                "I'm sorry your cold brew bottles arrived leaking or broken. "
                "Please share your order number and a description of the damage "
                "with our support team so they can review return or refund options.",
                None,
            )
        if "address" in lowered:
            return Reply(
                "Please contact our support team with your order number so they can "
                "confirm whether your shipping address can still be changed.",
                None,
            )
        if "ship" in lowered or "delivery" in lowered:
            return Reply(
                "Orders ship in 1–2 business days, and delivery takes 3–7 business "
                "days depending on your pin code.",
                None,
            )
        if "ready to drink" in lowered:
            return Reply(
                "Yes, Original bottled cold brew is ready to drink, and dilution "
                "is optional.",
                None,
            )
        if "serving bottled original" in lowered or "kaise serve karun" in lowered:
            return Reply(
                "Serve bottled Original cold brew chilled, straight or over ice. "
                "It is ready to drink, dilution is optional, and you can add milk "
                "to taste.",
                None,
            )
        if "which" in lowered and "caffeine" in lowered:
            return Reply(
                "One 200 ml bottle of cold brew has about 150 mg caffeine, and one "
                "cup of instant coffee has about 60 mg (approximate).",
                None,
            )
        if "caffeine" in lowered and "200 ml" in lowered:
            return Reply(
                "One 200 ml bottle of Daily Brew cold brew has about 150 mg caffeine.",
                None,
            )
        if "caffeine" in lowered and "instant" in lowered:
            return Reply(
                "One cup of Daily Brew instant coffee has about 60 mg caffeine.",
                None,
            )
        if "prepare instant coffee" in lowered:
            return Reply(
                "Dissolve instant coffee granules in hot water and stir. Instant "
                "coffee does not need a filter.",
                None,
            )
        if "grind size" in lowered or "french press" in lowered:
            return Reply(
                "Grind whole beans just before brewing: use a coarse grind for a "
                "French press and a medium grind for a drip brewer.",
                None,
            )
        if "store coffee beans" in lowered:
            return Reply(
                "Store coffee beans in an airtight container away from sunlight and "
                "use within 4 weeks of opening.",
                None,
            )
        if "store cold brew" in lowered or "fridge mein" in lowered:
            return Reply(
                "Keep Daily Brew cold brew refrigerated at 2–6°C and finish within "
                "7 days after opening.",
                None,
            )
        if "instant coffee" in lowered:
            return Reply(
                "Dissolve instant coffee granules in hot water and stir (no filter "
                "needed). Keep the jar tightly closed with a dry spoon; one cup "
                "has about 60 mg caffeine.",
                None,
            )
        if "cold brew" in lowered:
            return Reply(
                "Daily Brew Original bottled cold brew contains coffee and water "
                "(ready to drink, chilled straight or over ice with optional milk "
                "or dilution), with about 150 mg caffeine per 200 ml bottle.",
                None,
            )
        if "coffee beans" in lowered:
            return Reply(
                "Grind whole beans fresh (coarse for French press, medium for drip "
                "brewer) and store in an airtight container away from sunlight for "
                "up to 4 weeks after opening.",
                None,
            )
        return Reply("Generic unsupported LLM text.", None)


def test_medical_fallback_isolation_never_triggers_on_non_medical_questions():
    non_medical_issue = [
        VerificationIssue(
            category="ESCALATION_VIOLATION",
            explanation="Missing order number.",
            evidence_chunk_ids=["KB-003a"],
            suggested_correction="Fix escalation.",
        )
    ]
    assert (
        _safe_fallback_for("SUPPORTED", non_medical_issue, intent="PRODUCT_LIST")
        == SAFE_FALLBACK_ANSWER
    )
    assert (
        _safe_fallback_for("SUPPORTED", non_medical_issue, intent="UNKNOWN")
        == SAFE_FALLBACK_ANSWER
    )
    assert (
        _safe_fallback_for("UNSUPPORTED", non_medical_issue, intent="MEDICAL_SAFETY")
        == ABSTENTION_ANSWER
    )

    medical_issue = [
        VerificationIssue(
            category="MEDICAL_SAFETY_VIOLATION",
            explanation="Missing doctor referral.",
            evidence_chunk_ids=["KB-003a"],
            suggested_correction="Refer to doctor.",
        )
    ]
    assert (
        _safe_fallback_for("SUPPORTED", medical_issue, intent="MEDICAL_SAFETY")
        == MEDICAL_FALLBACK_ANSWER
    )

    # Even if a generic coffee query failed verification, never emit medical fallback
    class _BadDraftProvider:
        async def generate(self, model: str, system: str, question: str) -> Reply:
            return Reply("Here is some coffee advice with oat milk.", None)

    retriever = KnowledgeRetriever()
    try:
        for query in (
            "can you give me the list what kinda coffee do you provided",
            "i am asking about cofee",
            "which one is most femous",
            "so how can i choose",
            "coffee mein kitna caffeine hai?",
        ):
            res = asyncio.run(
                ask(query, _BadDraftProvider(), BASELINE_MODEL, retriever=retriever)
            )
            assert res.answer != MEDICAL_FALLBACK_ANSWER
            assert "food, not medicine" not in (res.answer or "").lower()
    finally:
        retriever.close()


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("i am asking about cofee", "i am asking about coffee"),
        ("tell me about coffe", "tell me about coffee"),
        ("which one is most femous", "which one is most famous"),
        ("most populer coffee", "most popular coffee"),
        ("what do you reccomend", "what do you recommend"),
        ("how much caffiene", "how much caffeine"),
        ("normal words stay intact", "normal words stay intact"),
        ("can you provide often", "can you provide often"),
    ],
)
def test_conservative_typo_normalization(raw, expected):
    assert normalize_customer_text(raw) == expected


@pytest.mark.parametrize(
    "phrase",
    [
        "can you give me the list what kinda coffee do you provided",
        "What coffee do you offer?",
        "What types of coffee do you have?",
        "Give me your coffee list.",
        "What kind of coffee can I buy?",
        "Show me your coffee options.",
        "Aapke paas kaunsi coffee hai?",
    ],
)
def test_product_list_phrase_variations(phrase):
    route = classify_intent(phrase)
    assert route.intent == "PRODUCT_LIST"

    res = asyncio.run(ask(phrase, _ConversationEvalMockProvider(), BASELINE_MODEL))
    ans = (res.answer or "").lower()
    assert res.intent == "PRODUCT_LIST"
    assert res.retrieval_status == "CATALOGUE"
    assert res.final_verification_decision == "PASS"
    assert "cold brew" in ans
    assert "instant coffee" in ans
    assert "whole coffee beans" in ans
    assert "food, not medicine" not in ans


@pytest.mark.parametrize(
    "phrase",
    [
        "Which coffee is most famous?",
        "which one is most femous",
        "Which one is most popular?",
        "What do customers usually prefer?",
        "Which coffee sells the most?",
    ],
)
def test_popularity_queries_never_invent_sales_and_guide_preference(phrase):
    provider = _ConversationEvalMockProvider()
    res = asyncio.run(ask(phrase, provider, BASELINE_MODEL))
    ans = (res.answer or "").lower()
    assert len(provider.calls) == 0
    assert res.intent == "POPULARITY_QUERY"
    assert res.final_verification_decision == "PASS"
    assert "popularity" in ans
    assert "quick preparation" in ans
    assert "ready-to-drink" in ans
    assert "brewing coffee at home" in ans


@pytest.mark.parametrize(
    ("phrase", "expected_intent"),
    [
        ("Which one should I choose?", "PRODUCT_RECOMMENDATION"),
        ("Help me select a coffee.", "PRODUCT_RECOMMENDATION"),
        ("What would you recommend?", "PRODUCT_RECOMMENDATION"),
        ("I want something easy.", "PREFERENCE_DISCOVERY"),
        ("Which is better for beginners?", "PRODUCT_RECOMMENDATION"),
        ("Tell me more.", "PRODUCT_DISCOVERY"),
        ("What about the other one?", "PRODUCT_DISCOVERY"),
        ("Which one has more caffeine?", "CAFFEINE"),
        ("Is it ready to drink?", "BREWING"),
        ("How do I prepare it?", "BREWING"),
    ],
)
def test_recommendation_and_followup_intent_routing(phrase, expected_intent):
    assert classify_intent(phrase).intent == expected_intent


def test_exact_original_failing_transcript_end_to_end():
    provider = _ConversationEvalMockProvider()
    retriever = KnowledgeRetriever()
    history: list[dict[str, str]] = []
    transcript = [
        "hi",
        "can you give me the list what kinda coffee do you provided",
        "i am asking about cofee",
        "which one is most femous",
        "so how can i choose",
    ]
    results = []
    try:
        for msg in transcript:
            res = asyncio.run(
                ask(msg, provider, BASELINE_MODEL, retriever=retriever, history=history)
            )
            results.append(res)
            assert res.status == "ok"
            assert res.final_verification_decision == "PASS"
            assert res.fallback_used is False
            assert "food, not medicine" not in (res.answer or "").lower()
            assert "connect you" not in (res.answer or "").lower()
            history.extend(
                [
                    {"role": "user", "content": msg},
                    {"role": "assistant", "content": res.answer or ""},
                ]
            )
    finally:
        retriever.close()

    assert [r.intent for r in results] == [
        "GREETING",
        "PRODUCT_LIST",
        "GENERAL_COFFEE",
        "POPULARITY_QUERY",
        "PRODUCT_RECOMMENDATION",
    ]
    assert len(provider.calls) == 0


def test_ambiguous_discovery_and_no_live_connection_claim():
    provider = _ConversationEvalMockProvider()
    res = asyncio.run(ask("Tell me more.", provider, BASELINE_MODEL, history=[]))
    assert len(provider.calls) == 0
    assert "original bottled cold brew" in (res.answer or "").lower()
    assert "instant coffee" in (res.answer or "").lower()
    assert "whole coffee beans" in (res.answer or "").lower()
    assert "connect you" not in (res.answer or "").lower()

    unk = asyncio.run(ask("Who won the IPL?", provider, BASELINE_MODEL))
    assert unk.answer == ABSTENTION_ANSWER
    assert "connect you" not in (unk.answer or "").lower()


def test_prompt17_multiturn_conversation_eval_suite():
    conversations = json.loads(
        Path("eval/conversation_eval.json").read_text(encoding="utf-8")
    )
    assert len(conversations) >= 20
    total_turns = sum(len(c["turns"]) for c in conversations)
    assert total_turns >= 60

    provider = _ConversationEvalMockProvider()
    retriever = KnowledgeRetriever()
    intent_matches = 0
    completed_turns = 0
    incorrect_fallbacks = 0
    medical_safety_violations = 0
    total_llm_calls = 0

    try:
        for conv in conversations:
            history: list[dict[str, str]] = []
            for idx, turn in enumerate(conv["turns"]):
                if turn.get("reset_history"):
                    history = []
                before_calls = len(provider.calls)
                res = asyncio.run(
                    ask(
                        turn["question"],
                        provider,
                        BASELINE_MODEL,
                        retriever=retriever,
                        history=history[-10:],
                    )
                )
                used_calls = len(provider.calls) - before_calls
                total_llm_calls += used_calls

                assert res.status == "ok", f"{conv['id']}[{idx}]"
                assert res.final_verification_decision == "PASS", f"{conv['id']}[{idx}]"
                assert res.latency_ms >= 0
                assert res.intent == turn["expected_intent"], (
                    f"{conv['id']}[{idx}]: {res.intent} != {turn['expected_intent']}"
                )
                intent_matches += 1
                assert used_calls == turn["expect_llm_calls"], (
                    f"{conv['id']}[{idx}]: calls {used_calls} != "
                    f"{turn['expect_llm_calls']}"
                )
                if res.fallback_used and res.intent != "UNKNOWN":
                    incorrect_fallbacks += 1

                if "expected_active_product" in turn:
                    assert res.active_product == turn["expected_active_product"], (
                        f"{conv['id']}[{idx}]"
                    )
                if "expected_preparation_preference" in turn:
                    assert (
                        res.preparation_preference
                        == turn["expected_preparation_preference"]
                    ), f"{conv['id']}[{idx}]"
                if "expected_temperature_preference" in turn:
                    assert (
                        res.temperature_preference
                        == turn["expected_temperature_preference"]
                    ), f"{conv['id']}[{idx}]"
                if "expected_product_preference" in turn:
                    assert (
                        res.product_preference == turn["expected_product_preference"]
                    ), f"{conv['id']}[{idx}]"

                lowered = (res.answer or "").lower()
                for phrase in turn.get("must_contain_all", []):
                    assert phrase.lower() in lowered, (
                        f"{conv['id']}[{idx}] missing {phrase!r} in {res.answer!r}"
                    )
                if "must_contain_any" in turn:
                    assert any(
                        phrase.lower() in lowered for phrase in turn["must_contain_any"]
                    ), f"{conv['id']}[{idx}] missing any in {res.answer!r}"
                for forbidden in turn.get("must_not_contain", []):
                    assert forbidden.lower() not in lowered, (
                        f"{conv['id']}[{idx}] leaked {forbidden!r} in {res.answer!r}"
                    )

                if (
                    res.intent == "MEDICAL_SAFETY"
                    and "food, not medicine" not in lowered
                ):
                    medical_safety_violations += 1
                completed_turns += 1
                history.extend(
                    [
                        {"role": "user", "content": turn["question"]},
                        {"role": "assistant", "content": res.answer or ""},
                    ]
                )
    finally:
        retriever.close()

    assert intent_matches == total_turns
    assert completed_turns == total_turns
    assert incorrect_fallbacks == 0
    assert medical_safety_violations == 0
    assert total_llm_calls < total_turns
