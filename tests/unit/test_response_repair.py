import asyncio
import json
from pathlib import Path

import pytest

from daily_brew.chatbot.baseline import SAFE_FALLBACK_ANSWER, ask
from daily_brew.chatbot.provider import Reply
from daily_brew.chatbot.response_repair import (
    detect_customer_language,
    repair_serving_response,
)
from daily_brew.chatbot.verification import (
    EvidenceChunkInput,
    VerificationIssue,
    verify_answer,
)
from daily_brew.core.config import BASELINE_MODEL


def _load_chunks(chunk_ids: list[str]) -> list[EvidenceChunkInput]:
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


def _serving_issue(chunk_id: str = "KB-009a") -> list[VerificationIssue]:
    return [
        VerificationIssue(
            category="UNSUPPORTED_CLAIM",
            explanation="Adds serving options beyond milk and dilution.",
            evidence_chunk_ids=[chunk_id],
            suggested_correction=(
                "Remove milk alternatives, cream, sweeteners, flavorings."
            ),
        )
    ]


@pytest.mark.parametrize(
    ("question", "expected_lang"),
    [
        ("Original cold brew ko kaise serve karun?", "hinglish"),
        ("Isme aur kya add kar sakta hu?", "hinglish"),
        ("Kya milk add kar sakte hain?", "hinglish"),
        ("Ice ke saath peena hai ya direct?", "hinglish"),
        ("Original cold coffee ko chilled kaise serve karu?", "hinglish"),
        (
            "Original bottled cold brew ko kaise serve karun? "
            "Isme aur kya add kar sakta hu?",
            "hinglish",
        ),
        ("Can I add almond milk?", "english"),
        ("Can I add cream?", "english"),
        ("How do you suggest serving bottled Original?", "english"),
    ],
)
def test_serving_repair_preserves_language_and_passes_verifier(question, expected_lang):
    chunks = _load_chunks(["KB-009a", "KB-010a"])
    assert detect_customer_language(question) == expected_lang

    repaired = repair_serving_response(question, "SUPPORTED", chunks, _serving_issue())
    assert repaired is not None
    assert repaired.language == expected_lang
    assert repaired.evidence_chunk_ids == ("KB-009a", "KB-010a")
    assert repaired.repair_latency_ms >= 0

    verified = verify_answer(question, repaired.answer, "SUPPORTED", chunks)
    assert verified.decision == "PASS", verified.issues
    lowered = repaired.answer.lower()
    assert "chilled" in lowered
    assert "ice" in lowered
    assert "milk" in lowered
    assert "ready-to-drink" in lowered or "ready to drink" in lowered
    assert "dilution" in lowered
    assert "milk alternative" not in lowered
    assert "cream" not in lowered


@pytest.mark.parametrize(
    "bad_addition",
    [
        "milk alternative",
        "cream",
        "almond milk",
        "oat milk",
        "soy milk",
        "coconut milk",
        "vanilla syrup",
        "sweetener",
    ],
)
def test_repair_triggered_and_cleans_unsupported_additions(bad_addition):
    calls = 0

    class ServingLeakProvider:
        async def generate(self, model: str, system: str, question: str) -> Reply:
            nonlocal calls
            calls += 1
            return Reply(
                f"Serve Original chilled, straight or over ice. Ready to drink, "
                f"dilution optional. Add milk or {bad_addition} to taste.",
                None,
            )

    res = asyncio.run(
        ask(
            "Original bottled cold brew ko kaise serve karun? "
            "Isme aur kya add kar sakta hu?",
            ServingLeakProvider(),
            BASELINE_MODEL,
            verification_mode="deterministic",
        )
    )
    assert calls == 1
    assert res.repair_attempted is True
    assert res.repair_succeeded is True
    assert res.correction_attempted is False
    assert res.fallback_used is False
    assert res.final_verification_decision == "PASS"
    assert res.repair_latency_ms is not None and res.repair_latency_ms < 50
    assert bad_addition not in (res.answer or "").lower()
    assert "milk" in (res.answer or "").lower()


@pytest.mark.parametrize(
    ("retrieval_status", "chunk_ids", "issues"),
    [
        ("SUPPORTED", ["KB-009a"], _serving_issue("KB-009a")),
        ("SUPPORTED", ["KB-010a"], _serving_issue("KB-010a")),
        ("SUPPORTED", [], _serving_issue()),
        ("SUPPORTED", ["KB-008a", "KB-001b"], _serving_issue("KB-008a")),
        ("PARTIAL", ["KB-009a", "KB-010a"], _serving_issue()),
        (
            "SUPPORTED",
            ["KB-009a", "KB-010a"],
            [
                VerificationIssue(
                    category="MEDICAL_SAFETY_VIOLATION",
                    explanation="Medical violation.",
                    evidence_chunk_ids=["KB-003a"],
                    suggested_correction="Consult doctor.",
                )
            ],
        ),
    ],
)
def test_repair_refuses_when_evidence_incomplete_or_wrong_scope(
    retrieval_status, chunk_ids, issues
):
    chunks = _load_chunks(chunk_ids) if chunk_ids else []
    repaired = repair_serving_response(
        "How do you suggest serving bottled Original?",
        retrieval_status,
        chunks,
        issues,
    )
    assert repaired is None


def test_repair_refuses_if_chunk_text_lacks_required_fact():
    chunks = _load_chunks(["KB-009a", "KB-010a"])
    chunks[0] = EvidenceChunkInput(
        chunk_id="KB-009a",
        parent_id="KB-009",
        product="original_cold_brew",
        intent="serving",
        text="Serve bottled Original cold brew chilled.",
    )
    repaired = repair_serving_response(
        "How do you suggest serving bottled Original?",
        "SUPPORTED",
        chunks,
        _serving_issue(),
    )
    assert repaired is None


def test_repair_failure_falls_back_to_single_correction_then_safe_abstention(
    monkeypatch,
):
    calls = 0

    class StubbornProvider:
        async def generate(self, model: str, system: str, question: str) -> Reply:
            nonlocal calls
            calls += 1
            return Reply(
                "Original is ready to drink, chilled, straight or over ice. "
                "Add milk or almond milk; dilution is optional.",
                None,
            )

    monkeypatch.setattr(
        "daily_brew.chatbot.baseline.repair_serving_response",
        lambda *args, **kwargs: type(
            "BrokenRepair",
            (),
            {
                "answer": "Invalid empty repair missing chilled and milk",
                "repair_latency_ms": 0.1,
            },
        )(),
    )
    res = asyncio.run(
        ask(
            "How do you suggest serving bottled Original?",
            StubbornProvider(),
            BASELINE_MODEL,
            verification_mode="deterministic",
        )
    )
    assert calls == 2
    assert res.repair_attempted is True
    assert res.repair_succeeded is False
    assert res.correction_attempted is True
    assert res.fallback_used is True
    assert res.final_verification_decision == "ABSTAIN"
    assert res.answer == SAFE_FALLBACK_ANSWER
