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
    expected_llm_questions = [
        q
        for q in questions
        if q not in {"Who won the IPL?", "Which farm grew the beans in my bottle?"}
    ]

    def respond(request):
        payload = json.loads(request.content)
        assert payload["model"] == BASELINE_MODEL
        assert payload["include_reasoning"] is False
        assert "reasoning_format" not in payload
        system, user = payload["messages"]
        assert system["role"] == "system"
        rules, evidence = system["content"].split("\n\nRetrieved evidence\n")
        normalized = " ".join(rules.split())
        assert 1 <= len(evidence.splitlines()) <= 3
        assert len(evidence.splitlines()) < len(entries)
        assert "Only the Retrieved evidence below is authoritative" in normalized
        assert "Do not mix facts from unrelated products" in normalized
        assert "food, not medicine" in normalized
        assert "consulting their doctor" in normalized
        assert "Never give medical advice" in normalized
        assert "order number and damage description" in normalized
        assert "return or refund" in normalized
        assert "never promise refunds, replacements" in normalized
        assert "never claim to have completed an action" in normalized
        assert "Hinglish" in normalized
        assert user == {"role": "user", "content": expected_llm_questions[len(seen)]}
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
            assert not await evaluate(
                provider, BASELINE_MODEL, mock=False, verification_mode="off"
            )
        assert await evaluate(
            MockProvider(), BASELINE_MODEL, mock=True, verification_mode="off"
        )

    asyncio.run(exercise())
    assert seen == expected_llm_questions
    assert sleep.await_args_list == [call(10)] * 14
    live = json.loads(Path("results/results_baseline.json").read_text())
    mock = json.loads(Path("results/results_mock.json").read_text())
    assert live["mode"] == "live" and mock["mode"] == "mock"
    assert live["index_build_ms"] >= 0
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
    assert live["records"][10]["retrieval_status"] == "UNSUPPORTED"
    assert live["records"][14]["retrieval_status"] == "UNSUPPORTED"
    assert "sensitive diagnostic" not in str(live)
    for row in live["records"]:
        if row["status"] == "ok" and row["retrieval_status"] != "UNSUPPORTED":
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


def test_prompt5_datasets_contract():
    core = Path("eval/questions.txt").read_text(encoding="utf-8").splitlines()
    holdout = (
        Path("eval/holdout_questions.txt").read_text(encoding="utf-8").splitlines()
    )
    combined = (
        Path("eval/questions_prompt5.txt").read_text(encoding="utf-8").splitlines()
    )
    holdout_rubric = Path("eval/holdout_expected.md").read_text(encoding="utf-8")
    assert len(core) == 15
    assert len(holdout) == 10
    assert len(set(holdout)) == 10 and all(q.strip() for q in holdout)
    assert combined == core + holdout
    assert len(combined) == 25 and len(set(combined)) == 25
    for i, question in enumerate(holdout, 1):
        assert f"## H{i:02} — {question}" in holdout_rubric


def test_custom_dataset_cli_evaluation_preserves_frozen_outputs(tmp_path, monkeypatch):
    for folder in ("eval", "kb"):
        shutil.copytree(folder, tmp_path / folder)
    monkeypatch.chdir(tmp_path)
    Path("results").mkdir()
    frozen_baseline = Path("results/results_baseline.json")
    frozen_prompt4 = Path("results/results_prompt4.json")
    frozen_baseline.write_bytes(b"frozen baseline")
    frozen_prompt4.write_bytes(b"frozen prompt4")
    candidate = Path("results/results_prompt5.json")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "chatbot",
            "--evaluate",
            "--mock",
            "--dataset",
            "eval/questions_prompt5.txt",
            "--output",
            str(candidate),
        ],
    )
    with pytest.raises(SystemExit) as stopped:
        main()
    assert stopped.value.code == 0
    report = json.loads(candidate.read_text(encoding="utf-8"))
    assert report["mode"] == "mock" and len(report["records"]) == 25
    assert frozen_baseline.read_bytes() == b"frozen baseline"
    assert frozen_prompt4.read_bytes() == b"frozen prompt4"


@pytest.mark.parametrize(
    "content",
    ["", "\n\n", "one\none\n"],
)
def test_custom_dataset_rejects_empty_or_duplicate(tmp_path, monkeypatch, content):
    monkeypatch.chdir(tmp_path)
    Path("eval").mkdir()
    bad = Path("eval/bad.txt")
    bad.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError, match="distinct, nonempty"):
        asyncio.run(evaluate(MockProvider(), BASELINE_MODEL, True, dataset=bad))
    assert not Path("results").exists()


@pytest.mark.parametrize(
    ("mock", "output", "dataset"),
    [
        (False, None, "eval/questions_prompt5.txt"),
        (False, "results/results_baseline.json", "eval/questions_prompt5.txt"),
        (False, "results/results_prompt4.json", "eval/questions_prompt5.txt"),
        (True, "results/ok.json", "other.txt"),
        (True, "results/ok.json", "eval/bad.md"),
    ],
)
def test_custom_dataset_rejects_unsafe_paths(mock, output, dataset):
    out_path = Path(output) if output else None
    with pytest.raises(ValueError):
        asyncio.run(
            evaluate(
                MockProvider(),
                BASELINE_MODEL,
                mock,
                output=out_path,
                dataset=Path(dataset),
            )
        )


def test_dataset_requires_evaluate(monkeypatch):
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "chatbot",
            "--question",
            "How?",
            "--mock",
            "--dataset",
            "eval/questions_prompt5.txt",
        ],
    )
    with pytest.raises(SystemExit) as stopped:
        main()
    assert stopped.value.code == 2


def test_deterministic_verification_mode_integration(tmp_path, monkeypatch):
    for folder in ("eval", "kb"):
        shutil.copytree(folder, tmp_path / folder)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "chatbot",
            "--evaluate",
            "--mock",
            "--verification",
            "deterministic",
            "--output",
            "results/verified_mock.json",
        ],
    )
    with pytest.raises(SystemExit) as stopped:
        main()
    assert stopped.value.code == 0
    report = json.loads(Path("results/verified_mock.json").read_text(encoding="utf-8"))
    assert report["verification_mode"] == "deterministic"
    assert len(report["records"]) == 15
    assert report["records"][0]["correction_attempted"] is True
    assert report["records"][0]["fallback_used"] is True
    assert report["records"][10]["correction_attempted"] is False
    assert report["records"][10]["final_verification_decision"] == "PASS"
