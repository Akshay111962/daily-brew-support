import asyncio
import json
from pathlib import Path

import httpx
import pytest

from daily_brew.chatbot.__main__ import _resolve_dataset, _resolve_output
from daily_brew.chatbot.baseline import INSTRUCTIONS, ask
from daily_brew.chatbot.knowledge import load_knowledge
from daily_brew.chatbot.provider import GroqProvider, Reply
from daily_brew.core.config import BASELINE_MODEL, LLMSettings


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
                "Which farm?", provider, BASELINE_MODEL, Path("kb/entries.json")
            )

    row = asyncio.run(exercise())
    assert row.status == "error" and row.error == code
    assert row.answer is None and row.total_tokens is None
    assert len(calls) == 1


def test_ask_sends_grounded_instructions_and_full_kb():
    captured = {}

    class CapturingProvider:
        async def generate(self, model: str, system: str, question: str) -> Reply:
            captured["model"] = model
            captured["system"] = system
            captured["question"] = question
            return Reply("I am not sure. I can connect you to our support team.", None)

    result = asyncio.run(
        ask(
            "Which farm grew the beans?",
            CapturingProvider(),
            BASELINE_MODEL,
            Path("kb/entries.json"),
        )
    )
    assert result.status == "ok"
    assert "not sure" in (result.answer or "")
    assert captured["model"] == BASELINE_MODEL
    assert captured["question"] == "Which farm grew the beans?"
    rules, kb = captured["system"].split("\n\nKnowledge base\n")
    normalized = " ".join(rules.split())
    assert len(kb.splitlines()) == 16
    assert len(INSTRUCTIONS) < 1250
    assert "only relevant facts explicitly stated" in normalized
    assert "never add unstated serving suggestions or flavorings" in normalized
    assert "order number and damage description" in normalized
    assert "KB-003" in normalized and "food, not medicine" in normalized
    assert "consulting their doctor" in normalized
    assert "say you are not sure" in normalized
    assert "Hinglish" in normalized
    assert "never claim to have completed an action" in normalized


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
