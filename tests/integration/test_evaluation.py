import asyncio
import json
import shutil
import sys
from pathlib import Path
from unittest.mock import AsyncMock, call

import httpx
import pytest

from daily_brew.chatbot.__main__ import evaluate, main
from daily_brew.chatbot.provider import GroqProvider, MockProvider
from daily_brew.core.config import BASELINE_MODEL, LLMSettings


def test_dataset_and_wire_contract(tmp_path, monkeypatch):
    for folder in ("eval", "kb"):
        shutil.copytree(folder, tmp_path / folder)
    monkeypatch.chdir(tmp_path)
    questions = Path("eval/questions.txt").read_text(encoding="utf-8").splitlines()
    rubric = Path("eval/expected.md").read_text(encoding="utf-8")
    entries = json.loads(Path("kb/entries.json").read_text(encoding="utf-8"))
    assert 15 <= len(entries) <= 20
    assert questions[12:14] == [
        "cold brew kitne din chalega?",
        "coffee mein kitna caffeine hai?",
    ]
    for i, question in enumerate(questions, 1):
        assert f"## Q{i:02} — {question}" in rubric
    seen = []
    sleep = AsyncMock()
    monkeypatch.setattr(asyncio, "sleep", sleep)

    def respond(request):
        payload = json.loads(request.content)
        assert payload["model"] == BASELINE_MODEL
        assert payload["include_reasoning"] is False
        assert "reasoning_format" not in payload
        system, user = payload["messages"]
        assert system["role"] == "system"
        rules, kb = system["content"].split("\n\nKnowledge base\n")
        assert [json.loads(line) for line in kb.splitlines()] == entries
        assert "only source of business and product facts" in rules
        assert "only relevant facts explicitly stated" in rules
        assert "KB-003" in rules and "food, not medicine" in rules
        assert "consult their doctor" in rules
        assert "Never give medical advice" in rules
        assert "say you are not sure" in rules and "support team" in rules
        assert "never promise refunds, replacements" in rules
        assert "never claim to have performed an action" in rules
        assert "Hinglish" in rules
        assert user == {"role": "user", "content": questions[len(seen)]}
        seen.append(user["content"])
        if len(seen) == 8:
            return httpx.Response(429, text="sensitive diagnostic")
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "length" if len(seen) == 9 else "stop",
                        "message": {"content": "fixture output"},
                    }
                ],
                "model": BASELINE_MODEL,
                "usage": {
                    "prompt_tokens": 21,
                    "completion_tokens": 5,
                    "total_tokens": 26,
                    "prompt_tokens_details": {
                        "cached_tokens": 0 if len(seen) == 1 else 10
                    },
                },
            },
        )

    async def exercise():
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            provider = GroqProvider(client, LLMSettings(BASELINE_MODEL, "test-only"))
            assert not await evaluate(provider, BASELINE_MODEL, mock=False)
        assert await evaluate(MockProvider(), BASELINE_MODEL, mock=True)

    asyncio.run(exercise())
    assert seen == questions
    assert sleep.await_args_list == [call(10)] * 14
    live = json.loads(Path("results/results_baseline.json").read_text())
    mock = json.loads(Path("results/results_mock.json").read_text())
    assert live["mode"] == "live" and mock["mode"] == "mock"
    assert len(mock["records"]) == len(live["records"]) == 15
    assert all(row["total_tokens"] is None for row in mock["records"])
    failed = live["records"][7]
    assert failed["error"] == "rate_limited" and failed["total_tokens"] is None
    truncated = live["records"][8]
    assert truncated["error"] == "incomplete_answer" and truncated["answer"] is None
    assert truncated["total_tokens"] == 26
    assert truncated["cached_input_tokens"] == 10
    assert live["records"][0]["cached_input_tokens"] == 0
    assert failed["cached_input_tokens"] is None
    assert "sensitive diagnostic" not in str(live)
    for row in live["records"]:
        if row["status"] == "ok":
            assert row["answer"] == "fixture output"
            assert (row["input_tokens"], row["output_tokens"], row["total_tokens"]) == (
                21,
                5,
                26,
            )
            assert row["latency_ms"] >= 0


@pytest.mark.parametrize("content", ["one question", "\n".join(["duplicate"] * 15)])
def test_invalid_dataset_fails_before_results(tmp_path, monkeypatch, content):
    monkeypatch.chdir(tmp_path)
    Path("eval").mkdir()
    Path("eval/questions.txt").write_text(content)
    with pytest.raises(ValueError, match="15 distinct"):
        asyncio.run(evaluate(MockProvider(), BASELINE_MODEL, mock=True))
    assert not Path("results").exists()


def test_custom_cli_output_preserves_baseline(tmp_path, monkeypatch):
    for folder in ("eval", "kb"):
        shutil.copytree(folder, tmp_path / folder)
    monkeypatch.chdir(tmp_path)
    Path("results").mkdir()
    baseline = Path("results/results_baseline.json")
    baseline.write_bytes(b"frozen evidence")
    candidate = Path("results/results_prompt4.json")
    monkeypatch.setattr(
        sys, "argv", ["chatbot", "--evaluate", "--mock", "--output", str(candidate)]
    )
    with pytest.raises(SystemExit) as stopped:
        main()
    assert stopped.value.code == 0
    report = json.loads(candidate.read_text(encoding="utf-8"))
    assert report["mode"] == "mock" and len(report["records"]) == 15
    assert baseline.read_bytes() == b"frozen evidence"


def test_default_mock_cli_output_preserves_baseline(tmp_path, monkeypatch):
    for folder in ("eval", "kb"):
        shutil.copytree(folder, tmp_path / folder)
    monkeypatch.chdir(tmp_path)
    Path("results").mkdir()
    baseline = Path("results/results_baseline.json")
    baseline.write_bytes(b"frozen evidence")
    monkeypatch.setattr(sys, "argv", ["chatbot", "--evaluate", "--mock"])
    with pytest.raises(SystemExit) as stopped:
        main()
    assert stopped.value.code == 0
    report = json.loads(Path("results/results_mock.json").read_text(encoding="utf-8"))
    assert report["mode"] == "mock" and len(report["records"]) == 15
    assert baseline.read_bytes() == b"frozen evidence"


@pytest.mark.parametrize(
    ("mock", "output"),
    [
        (True, "results/results_baseline.json"),
        (False, "results/results_mock.json"),
        (True, "other.json"),
        (True, "results/report.txt"),
    ],
)
def test_evaluate_rejects_unsafe_output(mock, output):
    with pytest.raises(ValueError, match="--output"):
        asyncio.run(evaluate(MockProvider(), BASELINE_MODEL, mock, Path(output)))


def test_output_requires_evaluate(monkeypatch):
    monkeypatch.setattr(
        sys,
        "argv",
        ["chatbot", "--question", "How?", "--mock", "--output", "results/x.json"],
    )
    with pytest.raises(SystemExit) as stopped:
        main()
    assert stopped.value.code == 2
