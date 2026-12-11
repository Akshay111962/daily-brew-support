"""Measure the local ASGI app or submit three explicitly bounded live prompts."""

import argparse
import asyncio
import json
import os
from math import ceil
from pathlib import Path
from statistics import mean, median
from tempfile import TemporaryDirectory
from time import perf_counter

import httpx

from daily_brew.api.main import app
from daily_brew.chatbot.provider import Reply
from daily_brew.support.import_data import import_support_csv

QUESTIONS = (
    "How should I serve Original cold brew?",
    "How should I store coffee beans?",
    "What should I do if my delivery arrives damaged?",
)
ORIGIN = "http://127.0.0.1:8000"
BROWSER = {"Origin": ORIGIN, "X-Daily-Brew-Browser": "1"}


class FixtureProvider:
    async def generate(self, model: str, system: str, question: str) -> Reply:
        return Reply(
            "Serve bottled Original cold brew chilled, straight or over ice.", None
        )


def summary(samples: list[float]) -> dict:
    ordered = sorted(samples)
    return {
        "n": len(samples),
        "mean_ms": round(mean(samples), 3),
        "median_ms": round(median(samples), 3),
        "p95_ms": round(ordered[ceil(len(ordered) * 0.95) - 1], 3),
    }


async def run(live: bool) -> None:
    with TemporaryDirectory() as temporary:
        db_path = Path(temporary) / "support.sqlite3"
        if not live:
            import_support_csv(
                db_path, Path("data/orders.csv"), Path("data/tickets.csv")
            )

        os.environ.update(
            {
                "DAILY_BREW_MODE": "development",
                "DAILY_BREW_REDIS_URL": "",
                "DAILY_BREW_WEB_ORIGIN": ORIGIN,
                "DAILY_BREW_SUPPORT_DB_PATH": str(db_path),
                "SUPPORT_STAFF_API_KEY": "local-benchmark-fixture",
                "DAILY_BREW_API_KEY": "local-programmatic-fixture",
                "DAILY_BREW_RATE_LIMIT_PER_MINUTE": "100",
                "DAILY_BREW_STAFF_LIMIT_PER_MINUTE": "300",
                "DAILY_BREW_LOG_LEVEL": "WARNING",
            }
        )
        if not live:
            os.environ["LLM_API_KEY"] = "local-provider-fixture"

        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),
                base_url=ORIGIN,
            ) as client,
        ):
            service = app.state.chat_service
            if service is None:
                if live:
                    raise SystemExit(
                        "Groq configuration unavailable. No live calls sent."
                    )
                raise RuntimeError("Mock service could not initialize")
            if not live:
                service.provider = FixtureProvider()
            original = service.answer_question
            pipeline = []

            async def collect(question):
                result = await original(question)
                pipeline.append(result)
                return result

            service.answer_question = collect
            if live:
                for question in QUESTIONS:
                    prior = len(pipeline)
                    response = await client.post(
                        "/api/v1/browser/chat",
                        json={"question": question},
                        headers=BROWSER,
                    )
                    result = pipeline[-1] if len(pipeline) > prior else None
                    print(
                        json.dumps(
                            {
                                "question": question,
                                "http_status": response.status_code,
                                "response": response.json(),
                                "provider_ms": (
                                    result.llm_latency_ms if result else None
                                ),
                                "input_tokens": result.input_tokens if result else None,
                                "output_tokens": result.output_tokens
                                if result
                                else None,
                                "error": result.error if result else None,
                            },
                            ensure_ascii=True,
                        )
                    )
                return

            login = await client.post(
                "/api/v1/browser/staff/session",
                headers=BROWSER,
                json={"key": "local-benchmark-fixture"},
            )
            login.raise_for_status()
            staff_headers = {**BROWSER, "X-CSRF-Token": login.headers["X-CSRF-Token"]}
            with Path("data/orders.csv").open(encoding="utf-8", newline="") as source:
                import csv

                first_order = next(csv.DictReader(source))
            suite = {
                "mock_chat": (
                    "POST",
                    "/api/v1/browser/chat",
                    {"question": QUESTIONS[0]},
                    BROWSER,
                ),
                "order_search": (
                    "POST",
                    "/api/v1/browser/staff/orders/search",
                    {"query": first_order["customer_phone"], "limit": 25},
                    staff_headers,
                ),
                "ticket_page": (
                    "GET",
                    "/api/v1/browser/staff/tickets/open?limit=25&offset=25",
                    None,
                    staff_headers,
                ),
                "staff_flags": (
                    "GET",
                    "/api/v1/browser/staff/flags?limit=25",
                    None,
                    staff_headers,
                ),
            }

            async def measure(args) -> float:
                method, path, payload, headers = args
                before = perf_counter()
                response = await client.request(
                    method, path, json=payload, headers=headers
                )
                response.raise_for_status()
                return (perf_counter() - before) * 1000

            results = {}
            for name, args in suite.items():
                samples = []
                for _ in range(5):
                    samples.extend(
                        await asyncio.gather(*(measure(args) for _ in range(8)))
                    )
                results[name] = summary(samples)
            results["retrieval"] = summary(
                [row.retrieval_latency_ms for row in pipeline]
            )
            results["verification"] = summary(
                [row.deterministic_verification_ms for row in pipeline]
            )
            print(json.dumps(results, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--live", action="store_true", help="Submit exactly three Groq questions"
    )
    asyncio.run(run(parser.parse_args().live))
