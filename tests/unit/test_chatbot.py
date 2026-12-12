import asyncio
import json
from pathlib import Path

import httpx
import pytest

from daily_brew.chatbot.__main__ import _resolve_dataset, _resolve_output
from daily_brew.chatbot.baseline import ABSTENTION_ANSWER, INSTRUCTIONS, ask
from daily_brew.chatbot.knowledge import load_knowledge
from daily_brew.chatbot.provider import GroqProvider, ProviderError, Reply, Usage
from daily_brew.chatbot.retrieval import KnowledgeRetriever
from daily_brew.core.config import BASELINE_MODEL, LLMSettings


@pytest.mark.parametrize("terminated", [True, False])
def test_groq_stream_requires_terminal_event_and_retains_usage(
    terminated: bool,
) -> None:
    frames = [
        {"choices": [{"delta": {"content": "Coffee"}}]},
        {
            "choices": [{"finish_reason": "stop"}],
            "x_groq": {
                "usage": {
                    "prompt_tokens": 8,
                    "completion_tokens": 2,
                    "total_tokens": 10,
                }
            },
        },
    ]
    body = "".join(f"data: {json.dumps(frame)}\n\n" for frame in frames)
    if terminated:
        body += "data: [DONE]\n\n"

    async def exercise() -> list[str | Usage]:
        transport = httpx.MockTransport(lambda request: httpx.Response(200, text=body))
        async with httpx.AsyncClient(transport=transport) as client:
            provider = GroqProvider(client, LLMSettings(BASELINE_MODEL, "test-only"))
            return [
                event
                async for event in provider.generate_stream(BASELINE_MODEL, "", "Hi")
            ]

    if not terminated:
        with pytest.raises(ProviderError, match="incomplete_answer"):
            asyncio.run(exercise())
        return
    text, usage = asyncio.run(exercise())
    assert text == "Coffee"
    assert isinstance(usage, Usage)
    assert usage.total_tokens == 10


@pytest.mark.parametrize("issue", ["duplicate", "missing", "blank", "id", "empty"])
def test_invalid_knowledge(tmp_path, issue):
    entry = {"id": "KB-001", "topic": "coffee", "source": "assignment", "text": "test"}
    entries = [entry]
    if issue == "duplicate":
        entries.append(entry)
    elif issue == "missing":
        del entry["source"]
    elif issue == "blank":
        entry["text"] = "  "
    elif issue == "id":
        entry["id"] = "123"
    else:
        entries.clear()
    path = tmp_path / "entries.json"
    path.write_text(json.dumps(entries))
    with pytest.raises(ValueError):
        load_knowledge(path)


@pytest.mark.parametrize(
    ("setting", "value"),
    [("LLM_API_KEY", ""), ("LLM_MODEL", "other"), ("LLM_PROVIDER", "other")],
)
def test_invalid_config(tmp_path, monkeypatch, setting, value):
    for name in ("LLM_API_KEY", "LLM_MODEL", "LLM_PROVIDER"):
        monkeypatch.delenv(name, raising=False)
    env = tmp_path / ".env"
    env.write_text("LLM_API_KEY=test-only")
    monkeypatch.setenv(setting, value)
    with pytest.raises(ValueError, match=setting):
        LLMSettings.load(env)


@pytest.mark.parametrize(
    ("failure", "code"),
    [
        (401, "authentication_error"),
        (403, "authentication_error"),
        (429, "rate_limited"),
        (503, "provider_unavailable"),
        (400, "provider_rejected_request"),
        ("timeout", "timeout"),
        ("connection", "connection_error"),
        ("malformed", "invalid_provider_response"),
        ("missing_usage", "invalid_provider_response"),
    ],
)
def test_provider_failures(failure, code):
    calls = []

    def respond(request):
        calls.append(request)
        if failure == "timeout":
            raise httpx.ReadTimeout("secret")
        if failure == "connection":
            raise httpx.ConnectError("secret")
        if failure == "missing_usage":
            return httpx.Response(
                200,
                json={
                    "model": BASELINE_MODEL,
                    "choices": [
                        {"message": {"content": "data"}, "finish_reason": "stop"}
                    ],
                },
            )
        return httpx.Response(
            failure if isinstance(failure, int) else 200, text="secret"
        )

    async def exercise():
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            provider = GroqProvider(client, LLMSettings(BASELINE_MODEL, "test-only"))
            return await ask(
                "How do I make cold brew at home?",
                provider,
                BASELINE_MODEL,
                Path("kb/entries.json"),
            )

    row = asyncio.run(exercise())
    assert row.status == "error" and row.error == code
    assert row.answer is None and row.total_tokens is None
    assert len(calls) == 1


def test_ask_sends_only_retrieved_evidence_for_supported_question():
    captured = {}

    class CapturingProvider:
        async def generate(self, model: str, system: str, question: str) -> Reply:
            captured["model"] = model
            captured["system"] = system
            captured["question"] = question
            return Reply("Use 1 part coarse coffee to 8 parts cold water.", None)

    retriever = KnowledgeRetriever()
    try:
        result = asyncio.run(
            ask(
                "How do I make cold brew at home?",
                CapturingProvider(),
                BASELINE_MODEL,
                Path("kb/entries.json"),
                retriever=retriever,
            )
        )
    finally:
        retriever.close()
    assert result.status == "ok"
    assert result.retrieval_status == "SUPPORTED"
    assert result.retrieved_chunk_ids == ["KB-002a"]
    assert result.context_tokens and result.context_tokens > 0
    assert result.retrieval_latency_ms is not None and result.llm_latency_ms is not None
    assert captured["model"] == BASELINE_MODEL
    rules, evidence = captured["system"].split("\n\nRetrieved evidence\n")
    normalized = " ".join(rules.split())
    assert len(evidence.splitlines()) == 1
    assert "KB-002a" in evidence
    assert "KB-011a" not in evidence
    assert "Only the Retrieved evidence below is authoritative" in normalized
    assert "Do not mix facts from unrelated products" in normalized
    assert "Include all relevant documented details" in normalized
    assert "Do not invent" in normalized
    assert "food, not medicine" in normalized
    assert "order number and damage description" in normalized
    assert "never claim to have completed an action" in normalized
    assert "Hinglish" in normalized
    assert len(INSTRUCTIONS) < 1650


def test_ask_abstains_without_calling_provider_when_unsupported():
    calls = 0

    class FailingIfCalledProvider:
        async def generate(self, model: str, system: str, question: str) -> Reply:
            nonlocal calls
            calls += 1
            return Reply("Should not be called", None)

    result = asyncio.run(
        ask(
            "Which farm grew the beans in my bottle?",
            FailingIfCalledProvider(),
            BASELINE_MODEL,
            Path("kb/entries.json"),
        )
    )
    assert calls == 0
    assert result.status == "ok"
    assert result.retrieval_status == "UNSUPPORTED"
    assert result.retrieved_chunk_ids == []
    assert result.answer == ABSTENTION_ANSWER
    assert result.input_tokens is None and result.context_tokens == 0


def test_ask_partial_retrieval_marks_missing_details():
    captured = {}

    class CapturingProvider:
        async def generate(self, model: str, system: str, question: str) -> Reply:
            captured["system"] = system
            return Reply("Store beans airtight; fridge/freezer is not specified.", None)

    result = asyncio.run(
        ask(
            "Can I keep my coffee beans in the fridge or freezer?",
            CapturingProvider(),
            BASELINE_MODEL,
        )
    )
    assert result.retrieval_status == "PARTIAL"
    assert result.retrieved_chunk_ids == ["KB-001b"]
    assert "Undocumented requested details" in captured["system"]
    assert "KB-001a" not in captured["system"]


def test_resolve_dataset_accepts_eval_txt(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("eval").mkdir()
    target = Path("eval/questions_prompt5.txt")
    target.write_text("Q1?\n", encoding="utf-8")
    assert _resolve_dataset(None) == Path("eval/questions.txt")
    assert _resolve_dataset(target) == target.resolve()


@pytest.mark.parametrize("bad", ["questions.txt", "eval/rubric.md", "../outside.txt"])
def test_resolve_dataset_rejects_outside_eval_or_non_txt(tmp_path, monkeypatch, bad):
    monkeypatch.chdir(tmp_path)
    Path("eval").mkdir()
    with pytest.raises(ValueError, match="--dataset"):
        _resolve_dataset(Path(bad))


def test_resolve_output_protects_frozen_evidence(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("results").mkdir()
    assert _resolve_output(None, mock=False, custom_dataset=False) == Path(
        "results/results_baseline.json"
    )
    assert _resolve_output(None, mock=True, custom_dataset=True) == Path(
        "results/results_mock.json"
    )
    with pytest.raises(ValueError, match="--output"):
        _resolve_output(None, mock=False, custom_dataset=True)
    with pytest.raises(ValueError, match="frozen"):
        _resolve_output(
            Path("results/results_baseline.json"), mock=False, custom_dataset=True
        )
    with pytest.raises(ValueError, match="frozen"):
        _resolve_output(
            Path("results/results_prompt4.json"), mock=False, custom_dataset=True
        )
