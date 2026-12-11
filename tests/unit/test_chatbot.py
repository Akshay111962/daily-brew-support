import asyncio
import json
from pathlib import Path

import httpx
import pytest

from daily_brew.chatbot.baseline import ask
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
    assert len(kb.splitlines()) == 16
    assert "KB-003" in rules
    assert "never claim to have performed an action" in rules
