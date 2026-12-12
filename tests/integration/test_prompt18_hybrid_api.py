from __future__ import annotations

import json
import shutil
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI
from redis.exceptions import RedisError

from daily_brew.api.browser import router as browser_router
from daily_brew.api.main import app, lifespan
from daily_brew.api.routes import chat_router
from daily_brew.api.services import BrewBuddyService
from daily_brew.business.repository import BusinessRepository
from daily_brew.business.service import BusinessService
from daily_brew.chatbot.memory import (
    DevelopmentMemoryStore,
    RedisConversationMemoryStore,
)
from daily_brew.chatbot.provider import Reply
from daily_brew.chatbot.retrieval import KnowledgeRetriever


def _setup_workspace(tmp_path: Path, monkeypatch, env_text: str) -> None:
    for folder in ("eval", "kb"):
        source = Path(__file__).resolve().parents[2] / folder
        shutil.copytree(source, tmp_path / folder)
    monkeypatch.chdir(tmp_path)
    for name in (
        "LLM_API_KEY",
        "LLM_MODEL",
        "LLM_PROVIDER",
        "DAILY_BREW_API_KEY",
        "DAILY_BREW_STAFF_API_KEY",
        "DAILY_BREW_RATE_LIMIT_PER_MINUTE",
        "DAILY_BREW_WEB_ORIGIN",
        "DAILY_BREW_REDIS_URL",
        "DAILY_BREW_BUSINESS_DB_PATH",
        "DAILY_BREW_LOG_LEVEL",
    ):
        monkeypatch.delenv(name, raising=False)
    (tmp_path / ".env").write_text(env_text, encoding="utf-8")


class _HybridMockProvider:
    async def generate(self, model: str, system: str, question: str) -> Reply:
        if "artificial intelligence" in question.lower():
            return Reply(
                "Artificial intelligence lets software perform reasoning and "
                "language tasks.",
                None,
            )
        return Reply("Coffee starts as roasted coffee beans brewed with water.", None)

    async def generate_stream(self, model: str, system: str, question: str):
        reply = await self.generate(model, system, question)
        for token in reply.answer.split(" "):
            yield token + " "

    async def generate_structured(
        self, model: str, system: str, prompt: str, schema_name: str, schema: dict
    ) -> Reply:
        return Reply('{"decision":"PASS"}', None)


class _SharedFakeRedis:
    """Thread/worker-shared async Redis stub supporting Lua TTL scripts."""

    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.store: dict[str, str] = {}
        self.now = 5_000_000

    async def eval(self, script: str, numkeys: int, key: str, *args) -> object:
        if self.fail:
            raise RedisError("redis connection lost")
        if "local raw = redis.call('GET', KEYS[1])" in script:
            raw = self.store.get(key)
            return raw.split("|", 1)[1] if raw else None
        self.store[key] = f"{args[0]}|{args[2]}"
        return int(args[1])

    async def delete(self, key: str) -> int:
        if self.fail:
            raise RedisError("redis connection lost")
        return 1 if self.store.pop(key, None) is not None else 0

    async def strlen(self, key: str) -> int:
        if self.fail:
            raise RedisError("redis connection lost")
        raw = self.store.get(key)
        return len(raw.encode("utf-8")) if raw else 0


@pytest.mark.anyio
@pytest.mark.parametrize("anyio_backend", ["asyncio"])
async def test_browser_chat_memory_refresh_clear_isolation_and_fixation(
    anyio_backend, tmp_path: Path, monkeypatch
) -> None:
    db_file = tmp_path / "data" / "business.sqlite3"
    _setup_workspace(
        tmp_path,
        monkeypatch,
        (
            "LLM_API_KEY=dummy-key\n"
            "DAILY_BREW_API_KEY=test-chat-secret\n"
            f"DAILY_BREW_BUSINESS_DB_PATH={db_file}\n"
            "DAILY_BREW_WEB_ORIGIN=http://127.0.0.1:8000\n"
            "DAILY_BREW_RATE_LIMIT_PER_MINUTE=50\n"
        ),
    )
    browser_headers = {
        "Origin": "http://127.0.0.1:8000",
        "X-Daily-Brew-Browser": "1",
    }

    async with app.router.lifespan_context(app):
        repo = BusinessRepository(db_file)
        repo.initialize(seed=True)
        biz = BusinessService(repo)
        app.state.chat_service = BrewBuddyService(
            app.state.retriever,
            _HybridMockProvider(),
            "openai/gpt-oss-20b",
            business_service=biz,
            memory_store=DevelopmentMemoryStore(),
        )
        app.state.chatbot_ready = True

        transport = httpx.ASGITransport(app=app)
        async with (
            httpx.AsyncClient(
                transport=transport,
                base_url="http://127.0.0.1:8000",
                headers=browser_headers,
            ) as client_a,
            httpx.AsyncClient(
                transport=transport,
                base_url="http://127.0.0.1:8000",
                headers=browser_headers,
            ) as client_b,
        ):
            # Spoofed/missing browser header must fail with 403.
            spoofed = await client_a.get(
                "/api/v1/browser/chat/session",
                headers={"Origin": "https://evil.example", "X-Daily-Brew-Browser": "1"},
            )
            assert spoofed.status_code == 403

            # Session fixation defense: attacker-crafted cookie must be ignored.
            client_a.cookies.set("daily_brew_chat", "attacker-fixed-token")
            sess0 = await client_a.get("/api/v1/browser/chat/session")
            assert sess0.status_code == 200
            assert sess0.json()["messages"] == []
            assert "attacker-fixed-token" not in (sess0.headers.get("set-cookie") or "")

            # Multi-turn conversation with follow-up resolution via server memory.
            r1 = await client_a.post(
                "/api/v1/browser/chat",
                json={"question": "I like cold coffee."},
            )
            assert r1.status_code == 200
            set_cookie = r1.headers.get("set-cookie", "")
            assert "HttpOnly" in set_cookie
            assert "samesite=strict" in set_cookie.lower()
            assert r1.json()["intent"] == "PREFERENCE_DISCOVERY"

            r2 = await client_a.post(
                "/api/v1/browser/chat", json={"question": "Ready to drink."}
            )
            assert r2.status_code == 200
            assert "Original Cold Brew" in r2.json()["answer"]

            r3 = await client_a.post(
                "/api/v1/browser/chat", json={"question": "What is its price?"}
            )
            assert r3.status_code == 200
            assert "₹149" in r3.json()["answer"]
            assert r3.json()["products"][0]["id"] == "original_cold_brew"

            # Simulated browser page reload restores conversation messages & state.
            reloaded = await client_a.get("/api/v1/browser/chat/session")
            assert reloaded.status_code == 200
            body = reloaded.json()
            assert len(body["messages"]) == 6
            assert body["active_product"] == "original_cold_brew"

            # Client B is an isolated session with no access to Client A history.
            other_sess = await client_b.get("/api/v1/browser/chat/session")
            assert other_sess.status_code == 200
            assert other_sess.json()["messages"] == []

            # Clear Chat resets backend memory and rotates cookie cleanly.
            cleared = await client_a.delete("/api/v1/browser/chat/session")
            assert cleared.status_code == 200
            assert cleared.json()["status"] == "reset"
            after_clear = await client_a.get("/api/v1/browser/chat/session")
            assert after_clear.json()["messages"] == []


@pytest.mark.anyio
@pytest.mark.parametrize("anyio_backend", ["asyncio"])
async def test_cross_worker_redis_continuity_and_graceful_degradation(
    anyio_backend, tmp_path: Path, monkeypatch
) -> None:
    db_file = tmp_path / "data" / "business.sqlite3"
    _setup_workspace(
        tmp_path,
        monkeypatch,
        (
            "LLM_API_KEY=dummy-key\n"
            f"DAILY_BREW_BUSINESS_DB_PATH={db_file}\n"
            "DAILY_BREW_WEB_ORIGIN=http://127.0.0.1:8000\n"
        ),
    )
    browser_headers = {
        "Origin": "http://127.0.0.1:8000",
        "X-Daily-Brew-Browser": "1",
    }

    shared_redis = _SharedFakeRedis()
    memory_store = RedisConversationMemoryStore(shared_redis)  # type: ignore[arg-type]
    repo = BusinessRepository(db_file)
    repo.initialize(seed=True)
    biz = BusinessService(repo)

    def _build_worker() -> FastAPI:
        worker = FastAPI(lifespan=lifespan)
        worker.include_router(browser_router)
        worker.include_router(chat_router)
        return worker

    worker1 = _build_worker()
    worker2 = _build_worker()

    async with (
        worker1.router.lifespan_context(worker1),
        worker2.router.lifespan_context(worker2),
    ):
        retriever1: KnowledgeRetriever = worker1.state.retriever
        retriever2: KnowledgeRetriever = worker2.state.retriever
        worker1.state.chat_service = BrewBuddyService(
            retriever1,
            _HybridMockProvider(),
            "openai/gpt-oss-20b",
            business_service=biz,
            memory_store=memory_store,
        )
        worker1.state.chatbot_ready = True
        worker2.state.chat_service = BrewBuddyService(
            retriever2,
            _HybridMockProvider(),
            "openai/gpt-oss-20b",
            business_service=biz,
            memory_store=memory_store,
        )
        worker2.state.chatbot_ready = True

        async with (
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=worker1),
                base_url="http://127.0.0.1:8000",
                headers=browser_headers,
            ) as c1,
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=worker2),
                base_url="http://127.0.0.1:8000",
                headers=browser_headers,
            ) as c2,
        ):
            resp1 = await c1.post(
                "/api/v1/browser/chat",
                json={"question": "What is the price of Whole Coffee Beans?"},
            )
            assert resp1.status_code == 200
            assert resp1.json()["memory_status"] == "persisted"
            token = c1.cookies.get("daily_brew_chat")
            assert token is not None

            # Worker 2 reads the cookie and recalls active_product from Redis!
            c2.cookies.set("daily_brew_chat", token)
            resp2 = await c2.post(
                "/api/v1/browser/chat", json={"question": "Which outlet has it?"}
            )
            assert resp2.status_code == 200
            assert resp2.json()["memory_status"] == "persisted"
            assert resp2.json()["products"][0]["id"] == "whole_coffee_beans"
            assert "Gandhinagar" in resp2.json()["answer"]

            resp3 = await c2.post(
                "/api/v1/browser/chat", json={"question": "Gandhinagar"}
            )
            assert resp3.status_code == 200
            assert "Whole Coffee Beans" in resp3.json()["answer"]
            assert "Low stock" in resp3.json()["answer"]

            # Simulate Redis failure: API keeps answering with degraded memory status.
            shared_redis.fail = True
            degraded = await c2.post(
                "/api/v1/browser/chat", json={"question": "What coffees do you offer?"}
            )
            assert degraded.status_code == 200
            assert degraded.json()["memory_status"] == "degraded"
            assert "Original Cold Brew" in degraded.json()["answer"]


@pytest.mark.anyio
@pytest.mark.parametrize("anyio_backend", ["asyncio"])
async def test_sse_streaming_validation_auth_and_rate_limiting(
    anyio_backend, tmp_path: Path, monkeypatch
) -> None:
    db_file = tmp_path / "data" / "business.sqlite3"
    _setup_workspace(
        tmp_path,
        monkeypatch,
        (
            "LLM_API_KEY=dummy-key\n"
            "DAILY_BREW_API_KEY=stream-secret\n"
            f"DAILY_BREW_BUSINESS_DB_PATH={db_file}\n"
            "DAILY_BREW_WEB_ORIGIN=http://127.0.0.1:8000\n"
            "DAILY_BREW_RATE_LIMIT_PER_MINUTE=3\n"
        ),
    )
    browser_headers = {
        "Origin": "http://127.0.0.1:8000",
        "X-Daily-Brew-Browser": "1",
    }

    async with app.router.lifespan_context(app):
        repo = BusinessRepository(db_file)
        repo.initialize(seed=True)
        app.state.chat_service = BrewBuddyService(
            app.state.retriever,
            _HybridMockProvider(),
            "openai/gpt-oss-20b",
            business_service=BusinessService(repo),
            memory_store=DevelopmentMemoryStore(),
        )
        app.state.chatbot_ready = True

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://127.0.0.1:8000",
            headers=browser_headers,
        ) as client:
            # Validation: empty question & malformed history reject with 422.
            bad_q = await client.post("/api/v1/browser/chat", json={"question": "   "})
            assert bad_q.status_code == 422

            bad_hist = await client.post(
                "/api/v1/browser/chat",
                json={"question": "Hi", "history": [{"role": "system", "text": "x"}]},
            )
            assert bad_hist.status_code == 422

            # Direct SSE on /api/v1/browser/chat with Accept: text/event-stream.
            stream_resp = await client.post(
                "/api/v1/browser/chat",
                headers={"Accept": "text/event-stream"},
                json={"question": "What is artificial intelligence?"},
            )
            assert stream_resp.status_code == 200
            assert "text/event-stream" in stream_resp.headers["content-type"]
            body_text = stream_resp.text
            assert "event: delta" in body_text
            assert "event: done" in body_text
            done_line = [
                line[6:] for line in body_text.splitlines() if line.startswith("data: ")
            ][-1]
            done_payload = json.loads(done_line)
            assert done_payload["execution_route"] == "DIRECT_LLM"
            assert "Artificial intelligence" in done_payload["answer"]

            restored = await client.get("/api/v1/browser/chat/session")
            assert [m["role"] for m in restored.json()["messages"]] == [
                "user",
                "assistant",
            ]

            # Protected API streaming requires valid bearer API key.
            unauth = await client.post(
                "/api/v1/chat/stream",
                json={"question": "Coffee under 175"},
            )
            assert unauth.status_code == 401

            auth_stream = await client.post(
                "/api/v1/chat/stream",
                headers={"Authorization": "Bearer stream-secret"},
                json={"question": "Coffee under 175"},
            )
            assert auth_stream.status_code == 200
            assert "Original Cold Brew" in auth_stream.text

            # Rate limiting kicks in after browser quota (limit=2).
            ok2 = await client.post("/api/v1/browser/chat", json={"question": "Hi"})
            assert ok2.status_code == 200
            limited = await client.post("/api/v1/browser/chat", json={"question": "Hi"})
            assert limited.status_code == 429
