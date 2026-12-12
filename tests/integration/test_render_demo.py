import asyncio
import json
import os
import sqlite3
from contextlib import asynccontextmanager, closing
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
from redis.asyncio import Redis

from daily_brew.api import main
from daily_brew.api.llm_budget import RedisLLMBudget
from daily_brew.chatbot.provider import ProviderError
from daily_brew.core.config import APISettings

ORIGIN = "https://daily-brew-example.onrender.com"
BROWSER = {"Origin": ORIGIN, "X-Daily-Brew-Browser": "1"}
CHAT = "/api/v1/browser/chat"
QUESTION = "Explain how gravity works."


@pytest.fixture
def anyio_backend():
    return "asyncio"


@asynccontextmanager
async def demo_client():
    async with (
        main.lifespan(main.app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=main.app),
            base_url=ORIGIN,
            headers=BROWSER,
        ) as client,
    ):
        yield client


@pytest.fixture
def demo_settings(tmp_path, monkeypatch):
    seed = Path("data").resolve()
    business_db = tmp_path / "business.sqlite3"
    support_db = tmp_path / "support.sqlite3"
    for name, value in {
        "DAILY_BREW_MODE": "production",
        "DAILY_BREW_FREE_DEMO": "true",
        "DAILY_BREW_API_KEY": "fixture-api-key",
        "DAILY_BREW_EXPOSE_DOCS": "false",
        "DAILY_BREW_REDIS_URL": "redis://127.0.0.1:1",
        "DAILY_BREW_REDIS_NAMESPACE": f"prompt20-test:{uuid4().hex}",
        "DAILY_BREW_WEB_ORIGIN": "",
        "RENDER_EXTERNAL_URL": ORIGIN,
        "SUPPORT_STAFF_API_KEY": "fixture-staff-key",
        "DAILY_BREW_SUPPORT_DB_PATH": str(support_db),
        "DAILY_BREW_BUSINESS_DB_PATH": str(business_db),
        "DAILY_BREW_ORDERS_CSV_PATH": str(seed / "orders.csv"),
        "DAILY_BREW_TICKETS_CSV_PATH": str(seed / "tickets.csv"),
        "LLM_API_KEY": "fixture-provider-key",
    }.items():
        monkeypatch.setenv(name, value)
    return support_db, business_db


@pytest.mark.anyio
async def test_startup_seeds_fresh_storage_and_preserves_edits(demo_settings):
    support_db, business_db = demo_settings
    for attempt in range(2):
        async with demo_client() as client:
            assert (await client.get("/health")).status_code == 200
            assert (await client.get("/ready")).json()["reason"] == "access_unavailable"
            for path in ("/docs", "/docs/oauth2-redirect", "/redoc", "/openapi.json"):
                assert (await client.get(path)).status_code == 404
        with closing(sqlite3.connect(support_db)) as conn, conn:
            assert conn.execute("SELECT count(*) FROM orders").fetchone() == (1000,)
            assert conn.execute("SELECT count(*) FROM tickets").fetchone() == (120,)
            if not attempt:
                conn.execute("UPDATE tickets SET message = 'Edited fixture'")
            else:
                assert conn.execute(
                    "SELECT count(*) FROM tickets WHERE message = 'Edited fixture'"
                ).fetchone() == (120,)
        with closing(sqlite3.connect(business_db)) as conn:
            assert conn.execute("SELECT count(*) FROM products").fetchone() == (5,)
            assert conn.execute("SELECT count(*) FROM outlets").fetchone() == (3,)


@pytest.mark.anyio
async def test_bad_seed_fails_startup_without_storing_partial_data(
    demo_settings, tmp_path, monkeypatch
):
    support_db, _ = demo_settings
    broken = tmp_path / "tickets.csv"
    broken.write_text("invalid_header\nvalue\n", encoding="utf-8")
    monkeypatch.setenv("DAILY_BREW_TICKETS_CSV_PATH", str(broken))
    with pytest.raises(RuntimeError, match="Demo support data initialization failed"):
        async with demo_client():
            pytest.fail("Invalid fixtures reached readiness")
    assert not support_db.exists()


def test_free_demo_llm_fails_closed_without_redis():
    async def check():
        async with Redis.from_url(
            "redis://127.0.0.1:1", socket_connect_timeout=0.2
        ) as redis:
            budget = RedisLLMBudget(redis, APISettings())
            with pytest.raises(ProviderError, match="budget_unavailable"):
                async with budget.admit(None, 100):
                    pytest.fail("Admission cannot run without the shared store")

    asyncio.run(check())


@pytest.mark.anyio
async def test_real_redis_quota_sse_cooldown_and_deterministic_fallback(
    demo_settings, monkeypatch
):
    redis_url = os.environ.get("DAILY_BREW_TEST_REDIS_URL")
    if not redis_url:
        pytest.skip("Set DAILY_BREW_TEST_REDIS_URL to an isolated Redis")
    monkeypatch.setenv("DAILY_BREW_REDIS_URL", redis_url)
    monkeypatch.setenv("DAILY_BREW_LLM_RPD_LIMIT", "2")
    calls = []

    def groq_mock(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        calls.append(payload)
        assert payload["max_completion_tokens"] == 768
        if len(calls) == 2:
            return httpx.Response(429, headers={"Retry-After": "15"})
        return httpx.Response(
            200,
            text='data: {"choices":[{"delta":{"content":"Gravity attracts objects."}}]}'
            "\n\ndata: [DONE]\n\n",
        )

    client_type = httpx.AsyncClient
    monkeypatch.setattr(
        main,
        "httpx",
        SimpleNamespace(
            AsyncClient=lambda **kwargs: client_type(
                transport=httpx.MockTransport(groq_mock), **kwargs
            ),
            Limits=httpx.Limits,
        ),
    )
    async with demo_client() as client:
        assert (await client.get("/ready")).status_code == 200
        assert (
            await client.get("/api/v1/browser/staff/tickets/open")
        ).status_code == 401
        streaming = {"Accept": "text/event-stream"}
        answer = await client.post(CHAT, json={"question": QUESTION}, headers=streaming)
        assert "event: delta" in answer.text and "event: done" in answer.text
        cookie = answer.headers["Set-Cookie"]
        assert "__Host-daily_brew_chat" in cookie and "Secure" in cookie
        restored = (await client.get(CHAT + "/session")).json()
        assert restored["messages"][0]["content"] == QUESTION
        upstream = await client.post(CHAT, json={"question": QUESTION})
        assert upstream.status_code == 429 and upstream.headers["Retry-After"] == "15"
        client.cookies.clear()
        local = await client.post(CHAT, json={"question": QUESTION}, headers=streaming)
        assert "event: error" in local.text and '"status": 429' in local.text
        assert "retry_after_seconds" in local.text
        catalogue = await client.post(CHAT, json={"question": "Best coffee under ₹200"})
        assert catalogue.status_code == 200 and catalogue.json()["products"]
        assert len(calls) == 2


def test_real_redis_budget_is_atomic_and_counts_daily():
    redis_url = os.environ.get("DAILY_BREW_TEST_REDIS_URL")
    if not redis_url:
        pytest.skip("Set DAILY_BREW_TEST_REDIS_URL to an isolated Redis")

    async def check():
        settings = APISettings(
            redis_namespace=f"prompt20-budget:{uuid4().hex}",
            llm_rpd_limit=2,
            llm_max_concurrent=1,
        )
        async with Redis.from_url(redis_url) as redis:
            budget = RedisLLMBudget(redis, settings)
            async with budget.admit(None, 100):
                with pytest.raises(ProviderError, match="rate_limited") as congestion:
                    async with budget.admit("second session", 100):
                        pytest.fail("A second concurrent call was admitted")
                assert congestion.value.retry_after_seconds == 1
            async with budget.admit("second session", 100):
                pass
            with pytest.raises(ProviderError, match="rate_limited") as daily:
                async with budget.admit("third session", 100):
                    pytest.fail("The daily limit was exceeded")
            assert 60 < daily.value.retry_after_seconds <= 86_400

    asyncio.run(check())
