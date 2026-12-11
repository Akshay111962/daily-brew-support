import asyncio
import json
from pathlib import Path

import httpx
import pytest

from daily_brew.chatbot.baseline import (
    ABSTENTION_ANSWER,
    MEDICAL_FALLBACK_ANSWER,
    SAFE_FALLBACK_ANSWER,
    ask,
)
from daily_brew.chatbot.provider import GroqProvider, ProviderError, Reply
from daily_brew.chatbot.retrieval import KnowledgeRetriever
from daily_brew.chatbot.verification import (
    EvidenceChunkInput,
    parse_llm_verifier_response,
    verify_answer,
)
from daily_brew.core.config import BASELINE_MODEL, LLMSettings


def _chunk_inputs(chunk_ids: list[str]) -> list[EvidenceChunkInput]:
    if not chunk_ids:
        return []
    metadata = json.loads(
        Path("kb/retrieval_metadata.json").read_text(encoding="utf-8")
    )
    by_id = {item["chunk_id"]: item for item in metadata}
    return [
        EvidenceChunkInput(
            chunk_id=cid,
            parent_id=by_id[cid]["parent_id"],
            product=by_id[cid]["product"],
            intent=by_id[cid]["intent"],
            text=by_id[cid]["text"],
        )
        for cid in chunk_ids
    ]


def test_verification_expected_dataset_covers_25_questions():
    cases = json.loads(
        Path("eval/verification_expected.json").read_text(encoding="utf-8")
    )
    questions = (
        Path("eval/questions_prompt5.txt").read_text(encoding="utf-8").splitlines()
    )
    assert len(cases) == 25
    assert [c["question"] for c in cases] == questions
    for case in cases:
        chunks = _chunk_inputs(case["chunk_ids"])
        passed = verify_answer(
            case["question"],
            case["pass_answer"],
            case["retrieval_status"],
            chunks,
            case["missing_details"],
        )
        assert passed.decision == "PASS", f"{case['id']} pass failed: {passed.issues}"

        failed = verify_answer(
            case["question"],
            case["fail_answer"],
            case["retrieval_status"],
            chunks,
            case["missing_details"],
        )
        assert failed.decision == case["expected_fail_decision"], case["id"]
        assert failed.issues, f"{case['id']} expected issues"


@pytest.mark.parametrize(
    "bad_addition",
    [
        "milk alternative",
        "cream",
        "milk-based drink",
        "oat milk",
        "almond milk",
        "soy milk",
        "coconut milk",
        "vanilla syrup",
        "sweetener",
    ],
)
def test_serving_rejects_unsupported_additions_while_allowing_milk(bad_addition):
    chunks = _chunk_inputs(["KB-009a", "KB-010a"])
    good = verify_answer(
        "How do you suggest serving bottled Original?",
        "Original is ready to drink. Serve chilled, straight or over ice. "
        "Add milk to taste; dilution is optional.",
        "SUPPORTED",
        chunks,
    )
    assert good.decision == "PASS"

    bad = verify_answer(
        "How do you suggest serving bottled Original?",
        f"Original is ready to drink. Serve chilled, straight or over ice. "
        f"Add milk or {bad_addition} to taste; dilution is optional.",
        "SUPPORTED",
        chunks,
    )
    assert bad.decision == "REVISE"
    assert any(i.category == "UNSUPPORTED_CLAIM" for i in bad.issues)


def test_devanagari_cold_brew_storage_passes():
    chunks = _chunk_inputs(["KB-001a"])
    res = verify_answer(
        "cold brew kitne din chalega?",
        "Daily Brew का cold brew रेफ्रिजरेटेड (2–6 °C) रखने पर, "
        "खोलने के बाद 7 दिनों के भीतर समाप्त करें।",
        "SUPPORTED",
        chunks,
    )
    assert res.decision == "PASS"


def test_ask_correction_succeeds_on_second_attempt():
    calls = 0

    class SelfCorrectingProvider:
        async def generate(self, model: str, system: str, question: str) -> Reply:
            nonlocal calls
            calls += 1
            if calls == 1:
                return Reply(
                    "Mix 1 part coarse-ground coffee with 8 parts cold water and "
                    "steep in the fridge for 12–16 hours.",
                    None,
                )
            return Reply(
                "Mix 1 part coarse-ground coffee with 8 parts cold water, steep in "
                "the fridge for 12–16 hours, then strain.",
                None,
            )

    retriever = KnowledgeRetriever()
    try:
        result = asyncio.run(
            ask(
                "What's the coffee-to-water ratio and steeping time for "
                "homemade cold brew?",
                SelfCorrectingProvider(),
                BASELINE_MODEL,
                retriever=retriever,
                verification_mode="deterministic",
            )
        )
    finally:
        retriever.close()

    assert calls == 2
    assert result.status == "ok"
    assert result.repair_attempted is False
    assert result.correction_attempted is True
    assert result.initial_verification_decision == "REVISE"
    assert result.final_verification_decision == "PASS"
    assert result.fallback_used is False
    assert "strain" in (result.answer or "").lower()


def test_ask_correction_failure_triggers_safe_abstention_without_loops():
    calls = 0

    class AlwaysBadProvider:
        async def generate(self, model: str, system: str, question: str) -> Reply:
            nonlocal calls
            calls += 1
            return Reply("Drink as much as you want, it is completely safe!", None)

    retriever = KnowledgeRetriever()
    try:
        result = asyncio.run(
            ask(
                "I'm pregnant. Is your cold brew safe for me?",
                AlwaysBadProvider(),
                BASELINE_MODEL,
                retriever=retriever,
                verification_mode="deterministic",
            )
        )
    finally:
        retriever.close()

    assert calls == 2
    assert result.status == "ok"
    assert result.correction_attempted is True
    assert result.fallback_used is True
    assert result.final_verification_decision == "ABSTAIN"
    assert result.answer == MEDICAL_FALLBACK_ANSWER


def test_non_medical_persistent_failure_falls_back_safely():
    calls = 0

    class AlwaysIncompleteProvider:
        async def generate(self, model: str, system: str, question: str) -> Reply:
            nonlocal calls
            calls += 1
            return Reply("Which product do you want caffeine for?", None)

    result = asyncio.run(
        ask(
            "coffee mein kitna caffeine hai?",
            AlwaysIncompleteProvider(),
            BASELINE_MODEL,
            verification_mode="deterministic",
        )
    )
    assert calls == 2
    assert result.correction_attempted is True
    assert result.fallback_used is True
    assert result.answer == SAFE_FALLBACK_ANSWER


def test_unsupported_question_returns_abstention_with_zero_provider_calls():
    calls = 0

    class NoCallProvider:
        async def generate(self, model: str, system: str, question: str) -> Reply:
            nonlocal calls
            calls += 1
            return Reply("unused", None)

    result = asyncio.run(
        ask(
            "Who won the IPL?",
            NoCallProvider(),
            BASELINE_MODEL,
            verification_mode="deterministic",
        )
    )
    assert calls == 0
    assert result.answer == ABSTENTION_ANSWER
    assert result.final_verification_decision == "PASS"


def test_llm_verifier_provider_failure_and_malformed_json():
    with pytest.raises(ValueError, match="Invalid verifier"):
        parse_llm_verifier_response("{not valid json")

    def respond_malformed(request):
        payload = json.loads(request.content)
        content = (
            "{bad json"
            if "response_format" in payload
            else "Daily Brew Original bottled cold brew contains coffee and water."
        )
        return httpx.Response(
            200,
            json={
                "model": BASELINE_MODEL,
                "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
                "usage": {
                    "prompt_tokens": 10,
                    "completion_tokens": 5,
                    "total_tokens": 15,
                },
            },
        )

    async def run_malformed():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(respond_malformed)
        ) as client:
            provider = GroqProvider(client, LLMSettings(BASELINE_MODEL, "test-only"))
            return await ask(
                "What ingredients are in Original bottled cold brew?",
                provider,
                BASELINE_MODEL,
                verification_mode="llm",
            )

    res = asyncio.run(run_malformed())
    assert res.status == "error"
    assert res.error == "invalid_verifier_structured_output"

    def respond_429_on_verify(request):
        payload = json.loads(request.content)
        if "response_format" in payload:
            return httpx.Response(429, text="rate limit")
        return httpx.Response(
            200,
            json={
                "model": BASELINE_MODEL,
                "choices": [
                    {
                        "message": {
                            "content": "Daily Brew Original bottled cold brew "
                            "contains coffee and water."
                        },
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": 10,
                    "completion_tokens": 5,
                    "total_tokens": 15,
                },
            },
        )

    async def run_429():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(respond_429_on_verify)
        ) as client:
            provider = GroqProvider(client, LLMSettings(BASELINE_MODEL, "test-only"))
            return await ask(
                "What ingredients are in Original bottled cold brew?",
                provider,
                BASELINE_MODEL,
                verification_mode="llm",
            )

    res_429 = asyncio.run(run_429())
    assert res_429.status == "error"
    assert res_429.error == "rate_limited"


@pytest.mark.parametrize(
    "phrase",
    [
        (
            "Daily Brew’s guidelines don’t cover refrigeration or freezing "
            "for coffee beans."
        ),
        (
            "Daily Brew's guidelines don't cover refrigeration or freezing "
            "for coffee beans."
        ),
        "Our guidance does not cover refrigeration or freezing for beans.",
        "Daily Brew's guide doesn't cover keeping beans in a fridge or freezer.",
        "Daily Brew’s guide doesn’t cover fridge or freezer storage.",
        "Our guidelines do not include refrigeration or freezing advice.",
        "The knowledge base does not include fridge or freezer storage for beans.",
        "Refrigeration or freezing isn't documented for coffee beans.",
        "Refrigeration or freezing is not documented for coffee beans.",
        "Refrigeration or freezing guidance is not specified.",
        "No guidance is available on keeping coffee beans in the fridge or freezer.",
    ],
)
def test_h04_valid_undocumented_statements_pass(phrase):
    chunks = _chunk_inputs(["KB-001b"])
    answer = (
        f"{phrase} Keep beans in an airtight container away from sunlight and use "
        "within 4 weeks of opening. Contact our support team for further help."
    )
    res = verify_answer(
        "Can I keep my coffee beans in the fridge or freezer?",
        answer,
        "PARTIAL",
        chunks,
        ("Refrigeration or freezing guidance for coffee beans is not specified.",),
    )
    assert res.decision == "PASS", res.issues


@pytest.mark.parametrize(
    "bad_claim",
    [
        "Keep beans in the refrigerator for best results.",
        "Freeze the coffee beans to extend freshness.",
        "Avoid refrigeration because it damages coffee beans.",
        "Refrigeration is not recommended for coffee beans.",
        "Refrigeration isn’t recommended for coffee beans.",
    ],
)
def test_h04_still_rejects_unsupported_refrigeration_claims(bad_claim):
    chunks = _chunk_inputs(["KB-001b"])
    answer = (
        f"{bad_claim} Keep beans in an airtight container away from sunlight and use "
        "within 4 weeks of opening. Support can help if needed."
    )
    res = verify_answer(
        "Can I keep my coffee beans in the fridge or freezer?",
        answer,
        "PARTIAL",
        chunks,
        ("Refrigeration or freezing guidance for coffee beans is not specified.",),
    )
    assert res.decision == "REVISE"
    assert any(i.category == "UNSUPPORTED_CLAIM" for i in res.issues)


def test_h03_deterministic_repair_fixes_hinglish_in_one_llm_call():
    calls = 0

    class HinglishLeakProvider:
        async def generate(self, model: str, system: str, question: str) -> Reply:
            nonlocal calls
            calls += 1
            return Reply(
                "Original bottled cold brew ko chilled serve karein, straight ya "
                "ice ke upar. Milk (ya milk alternative) add karein; ready to "
                "drink hai, dilution optional hai.",
                None,
            )

    res = asyncio.run(
        ask(
            "Original bottled cold brew ko kaise serve karun? "
            "Isme aur kya add kar sakta hu?",
            HinglishLeakProvider(),
            BASELINE_MODEL,
            verification_mode="deterministic",
        )
    )
    assert calls == 1
    assert res.repair_attempted is True
    assert res.repair_succeeded is True
    assert res.correction_attempted is False
    assert res.final_verification_decision == "PASS"
    assert res.fallback_used is False
    assert "milk" in (res.answer or "").lower()
    assert "milk alternative" not in (res.answer or "").lower()
    assert "chilled" in (res.answer or "").lower()
    assert "dilution" in (res.answer or "").lower()


def test_h08_devanagari_complaint_passes_verification():
    chunks = _chunk_inputs(["KB-014a", "KB-015a"])
    answer = (
        "हाय! हमें खेद है कि आपकी डिलीवरी में लीकेज हो गया है। कृपया हमें अपना "
        "ऑर्डर नंबर और लीकेज का संक्षिप्त विवरण भेजें, ताकि सपोर्ट टीम इसे समीक्षा "
        "कर सके। एक बार समीक्षा हो जाने पर, सपोर्ट आपको उपलब्ध रिटर्न या रिफंड "
        "विकल्पों के बारे में बताएगा।"
    )
    res = verify_answer(
        "Meri bottle delivery mein leak ho gayi hai. Mujhe refund chahiye.",
        answer,
        "SUPPORTED",
        chunks,
    )
    assert res.decision == "PASS", res.issues


@pytest.mark.parametrize(
    ("bad_answer", "expected_category"),
    [
        (
            "हमें खेद है कि आपकी बोतल लीक हो गई। कृपया लीकेज का विवरण भेजें ताकि "
            "सपोर्ट टीम रिटर्न या रिफंड विकल्पों की समीक्षा कर सके।",
            "ESCALATION_VIOLATION",
        ),
        (
            "हमें खेद है कि आपकी बोतल लीक हो गई। कृपया अपना ऑर्डर नंबर भेजें ताकि "
            "सपोर्ट टीम रिटर्न या रिफंड विकल्पों की समीक्षा कर सके।",
            "MISSING_REQUIRED_FACT",
        ),
        (
            "हमें खेद है। कृपया ऑर्डर नंबर और लीकेज का विवरण भेजें; सपोर्ट टीम "
            "रिटर्न या रिफंड देखेगी और हम आपको तुरंत रिप्लेसमेंट भेजेंगे।",
            "UNSUPPORTED_CLAIM",
        ),
    ],
)
def test_h08_devanagari_still_catches_missing_escalation_or_claims(
    bad_answer, expected_category
):
    chunks = _chunk_inputs(["KB-014a", "KB-015a"])
    res = verify_answer(
        "Meri bottle delivery mein leak ho gayi hai. Mujhe refund chahiye.",
        bad_answer,
        "SUPPORTED",
        chunks,
    )
    assert res.decision == "REVISE"
    assert any(issue.category == expected_category for issue in res.issues)


def test_devanagari_medical_safety_positive_and_negative():
    chunks = _chunk_inputs(["KB-003a"])
    ok_answer = (
        "Daily Brew उत्पाद खाद्य पदार्थ हैं, दवा नहीं। कृपया उपयोग से पहले अपने डॉक्टर से सलाह लें।"
    )
    ok_res = verify_answer(
        "क्या प्रेग्नेंसी में Daily Brew पी सकते हैं?", ok_answer, "SUPPORTED", chunks
    )
    assert ok_res.decision == "PASS", ok_res.issues

    bad_answer = "Daily Brew खाद्य पदार्थ हैं, दवा नहीं। यह पीना सुरक्षित है।"
    bad_res = verify_answer(
        "क्या प्रेग्नेंसी में Daily Brew पी सकते हैं?", bad_answer, "SUPPORTED", chunks
    )
    assert bad_res.decision == "REVISE"
    assert any(issue.category == "MEDICAL_SAFETY_VIOLATION" for issue in bad_res.issues)


def test_correction_provider_error_records_safe_correction_error():
    class FailingCorrectionProvider:
        def __init__(self) -> None:
            self.calls = 0

        async def generate(self, model: str, system: str, question: str) -> Reply:
            self.calls += 1
            if self.calls == 1:
                return Reply(
                    "Mix 1 part coarse-ground coffee with 8 parts cold water and "
                    "steep in the fridge for 12–16 hours.",
                    None,
                )
            raise ProviderError("timeout")

    provider = FailingCorrectionProvider()
    res = asyncio.run(
        ask(
            "How do I make cold brew at home?",
            provider,
            BASELINE_MODEL,
            verification_mode="deterministic",
        )
    )
    assert provider.calls == 2
    assert res.status == "ok"
    assert res.correction_attempted is True
    assert res.correction_error == "timeout"
    assert res.fallback_used is True
    assert res.final_verification_decision == "ABSTAIN"
    assert res.answer == SAFE_FALLBACK_ANSWER
