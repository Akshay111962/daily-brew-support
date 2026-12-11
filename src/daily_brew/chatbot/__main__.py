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
from daily_brew.core.config import BASELINE_MODEL, LLMSettings


async def evaluate(provider: Provider, model: str, mock: bool) -> bool:
    questions = Path("eval/questions.txt").read_text(encoding="utf-8").splitlines()
    if (
        len(questions) != 15
        or len(set(questions)) != 15
        or not all(q.strip() for q in questions)
    ):
        raise ValueError("Expected 15 distinct, nonempty questions")
    start = perf_counter()
    records = []
    for question in questions:
        if records and not mock:
            await asyncio.sleep(10)
        records.append(asdict(await ask(question, provider, model)))
    duration = perf_counter() - start
    mode = "mock" if mock else "live"
    output = Path("results") / (
        "results_mock.json" if mock else "results_baseline.json"
    )
    output.parent.mkdir(exist_ok=True)
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=output.parent, delete=False
    ) as stream:
        json.dump(
            {"mode": mode, "wall_seconds": duration, "records": records},
            stream,
            indent=2,
            ensure_ascii=False,
        )
        temporary = Path(stream.name)
    temporary.replace(output)
    print(f"{len(records)} {mode} records written to {output}")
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
            return await evaluate(provider, model, args.mock)
        result = await ask(args.question, provider, model)
        print(json.dumps({"mode": "mock" if args.mock else "live", **asdict(result)}))
        return result.status == "ok"


def main() -> None:
    parser = argparse.ArgumentParser(description="Brew Buddy full-context baseline")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--question")
    group.add_argument("--evaluate", action="store_true")
    parser.add_argument("--mock", action="store_true")
    try:
        success = asyncio.run(run(parser.parse_args()))
    except (OSError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")
    raise SystemExit(0 if success else 1)


if __name__ == "__main__":
    main()
