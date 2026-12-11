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
from daily_brew.chatbot.provider import GroqProvider, Reply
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
                    "Original is ready to drink. Serve chilled, straight or over ice. "
                    "Add milk (or a milk alternative); dilution is optional.",
                    None,
                )
            return Reply(
                "Original bottled cold brew is ready to drink. Serve chilled, straight "
                "or over ice. Add milk to taste; dilution is optional.",
                None,
            )

    retriever = KnowledgeRetriever()
    try:
        result = asyncio.run(
            ask(
                "How do you suggest serving bottled Original?",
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
    assert result.correction_attempted is True
    assert result.initial_verification_decision == "REVISE"
    assert result.final_verification_decision == "PASS"
    assert result.fallback_used is False
    assert "milk alternative" not in (result.answer or "")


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
