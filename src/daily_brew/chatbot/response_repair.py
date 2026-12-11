from __future__ import annotations

import re
from dataclasses import dataclass
from time import perf_counter
from typing import Literal

from daily_brew.chatbot.verification import (
    EvidenceChunkInput,
    VerificationIssue,
)

LanguageKind = Literal["hinglish", "english"]

_HINGLISH_MARKERS = re.compile(
    r"\b(?:kaise|karun|karu|kar|isme|aur|kya|sakta|sakti|sakte|hain|hai|ho|"
    r"ko|ke|ka|ki|mein|peena|saath|ya|kitna|kitne|din|chahiye|pasand|kholne)\b",
    flags=re.IGNORECASE,
)
_DEVANAGARI_RE = re.compile(r"[\u0900-\u097f]")
_ADDITION_QUERY_RE = re.compile(
    r"\b(?:add|aur|extra|else|other|almond|oat|soy|coconut|cream|syrup|"
    r"sweetener|sweet|sugar|flavor\w*|flavour\w*|milk)\b",
    flags=re.IGNORECASE,
)


@dataclass(frozen=True)
class ServingRepairResult:
    answer: str
    language: LanguageKind
    evidence_chunk_ids: tuple[str, ...]
    repair_latency_ms: float


def detect_customer_language(question: str) -> LanguageKind:
    if _DEVANAGARI_RE.search(question) or _HINGLISH_MARKERS.search(question):
        return "hinglish"
    return "english"


def _evidence_supports_serving_facts(
    chunks_by_id: dict[str, EvidenceChunkInput],
) -> bool:
    kb9 = chunks_by_id.get("KB-009a")
    kb10 = chunks_by_id.get("KB-010a")
    if kb9 is None or kb10 is None:
        return False
    if kb9.product != "original_cold_brew" or kb9.intent != "serving":
        return False
    if kb10.product != "original_cold_brew" or kb10.intent != "serving":
        return False
    t9 = kb9.text.lower()
    t10 = kb10.text.lower()
    has_kb9 = "chilled" in t9 and "straight" in t9 and "over ice" in t9 and "milk" in t9
    has_kb10 = "ready to drink" in t10 and "dilution is optional" in t10
    return has_kb9 and has_kb10


def repair_serving_response(
    question: str,
    retrieval_status: str,
    retrieved_chunks: list[EvidenceChunkInput] | tuple[EvidenceChunkInput, ...],
    issues: list[VerificationIssue],
) -> ServingRepairResult | None:
    """Build a deterministic, evidence-bound serving reply when safe to do so."""
    start = perf_counter()
    if retrieval_status != "SUPPORTED" or not issues:
        return None

    allowed_categories = {"UNSUPPORTED_CLAIM", "MISSING_REQUIRED_FACT"}
    if any(issue.category not in allowed_categories for issue in issues):
        return None
    if not any(
        issue.category == "UNSUPPORTED_CLAIM"
        and set(issue.evidence_chunk_ids) & {"KB-009a", "KB-010a"}
        for issue in issues
    ):
        return None

    chunks_by_id = {c.chunk_id: c for c in retrieved_chunks}
    if not _evidence_supports_serving_facts(chunks_by_id):
        return None

    language = detect_customer_language(question)
    asks_additions = bool(_ADDITION_QUERY_RE.search(question))

    if language == "hinglish":
        answer = (
            "Original bottled cold brew ko chilled serve karein—seedha (straight) "
            "ya ice ke saath. Yeh ready-to-drink hai aur dilution optional hai. "
            "Taste ke liye milk add kar sakte hain."
        )
        if asks_additions:
            answer += (
                " Available product guidance mein doosre additions specify nahi "
                "kiye gaye hain."
            )
    else:
        answer = (
            "Serve Original bottled cold brew chilled, straight or over ice. "
            "It is ready to drink, and dilution is optional. You can add milk to taste."
        )
        if asks_additions:
            answer += (
                " Other additions are not specified in the available product guidance."
            )

    return ServingRepairResult(
        answer=answer,
        language=language,
        evidence_chunk_ids=("KB-009a", "KB-010a"),
        repair_latency_ms=(perf_counter() - start) * 1000,
    )
