import argparse
import asyncio
import json
from dataclasses import asdict
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter

import httpx

from daily_brew.chatbot.baseline import ask
from daily_brew.chatbot.provider import GroqProvider, MockProvider, Provider
from daily_brew.chatbot.retrieval import KnowledgeRetriever
from daily_brew.chatbot.verification import VerificationMode
from daily_brew.core.config import BASELINE_MODEL, LLMSettings

FROZEN_OUTPUTS = frozenset({"results_baseline.json", "results_prompt4.json"})
LIVE_FROZEN_OUTPUTS = frozenset({"results_prompt5.json", "results_prompt6.json"})


def _resolve_dataset(dataset: Path | None) -> Path:
    if dataset is None:
        return Path("eval/questions.txt")
    eval_dir = Path("eval").resolve()
    resolved = dataset.resolve()
    if not resolved.is_relative_to(eval_dir) or resolved.suffix != ".txt":
        raise ValueError("--dataset must be a .txt file under eval/")
    return resolved


def _resolve_output(output: Path | None, mock: bool, custom_dataset: bool) -> Path:
    directory = Path("results")
    if output is None:
        if custom_dataset and not mock:
            raise ValueError("--dataset requires --output in live mode")
        return directory / ("results_mock.json" if mock else "results_baseline.json")
    resolved = output.resolve()
    if not resolved.is_relative_to(directory.resolve()) or resolved.suffix != ".json":
        raise ValueError("--output must be a JSON file under results/")
    reserved = "results_baseline.json" if mock else "results_mock.json"
    if resolved == (directory / reserved).resolve():
        raise ValueError("--output belongs to the other evaluation mode")
    if custom_dataset and (
        resolved.name in FROZEN_OUTPUTS
        or (not mock and resolved.name in LIVE_FROZEN_OUTPUTS)
    ):
        raise ValueError("--output cannot overwrite frozen benchmark evidence")
    return resolved


async def evaluate(
    provider: Provider,
    model: str,
    mock: bool,
    output: Path | None = None,
    dataset: Path | None = None,
    verification_mode: VerificationMode = "deterministic",
) -> bool:
    dataset_path = _resolve_dataset(dataset)
    resolved_output = _resolve_output(output, mock, dataset is not None)
    questions = dataset_path.read_text(encoding="utf-8").splitlines()
    if (
        not questions
        or len(set(questions)) != len(questions)
        or not all(q.strip() for q in questions)
        or (dataset is None and len(questions) != 15)
    ):
        message = (
            "Expected 15 distinct, nonempty questions"
            if dataset is None
            else "Expected distinct, nonempty questions"
        )
        raise ValueError(message)
    resolved_output.parent.mkdir(parents=True, exist_ok=True)
    retriever = KnowledgeRetriever()
    start = perf_counter()
    records = []
    try:
        for question in questions:
            if records and not mock:
                await asyncio.sleep(10)
            records.append(
                asdict(
                    await ask(
                        question,
                        provider,
                        model,
                        retriever=retriever,
                        verification_mode=verification_mode,
                    )
                )
            )
    finally:
        retriever.close()
    duration = perf_counter() - start
    mode = "mock" if mock else "live"
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=resolved_output.parent, delete=False
    ) as stream:
        json.dump(
            {
                "mode": mode,
                "wall_seconds": duration,
                "index_build_ms": retriever.index_build_ms,
                "verification_mode": verification_mode,
                "records": records,
            },
            stream,
            indent=2,
            ensure_ascii=False,
        )
        temporary = Path(stream.name)
    temporary.replace(resolved_output)
    print(f"{len(records)} {mode} records written to {resolved_output}")
    return all(row["status"] == "ok" for row in records)


async def run(args: argparse.Namespace) -> bool:
    async with httpx.AsyncClient(trust_env=False) as client:
        provider: Provider
        if args.mock:
            provider, model = MockProvider(), BASELINE_MODEL
        else:
            settings = LLMSettings.load()
            provider, model = GroqProvider(client, settings), settings.model
        if args.evaluate:
            return await evaluate(
                provider,
                model,
                args.mock,
                args.output,
                args.dataset,
                args.verification,
            )
        result = await ask(
            args.question, provider, model, verification_mode=args.verification
        )
        print(json.dumps({"mode": "mock" if args.mock else "live", **asdict(result)}))
        return result.status == "ok"


def main() -> None:
    parser = argparse.ArgumentParser(description="Brew Buddy full-context baseline")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--question")
    group.add_argument("--evaluate", action="store_true")
    parser.add_argument("--mock", action="store_true")
    parser.add_argument(
        "--output", type=Path, help="Evaluation JSON path under results/"
    )
    parser.add_argument(
        "--dataset", type=Path, help="Evaluation question .txt path under eval/"
    )
    parser.add_argument(
        "--verification",
        choices=("off", "deterministic", "llm"),
        default="deterministic",
        help="Post-generation verification mode (default: deterministic)",
    )
    args = parser.parse_args()
    if args.output is not None and not args.evaluate:
        parser.error("--output requires --evaluate")
    if args.dataset is not None and not args.evaluate:
        parser.error("--dataset requires --evaluate")
    try:
        success = asyncio.run(run(args))
    except (OSError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")
    raise SystemExit(0 if success else 1)


if __name__ == "__main__":
    main()
