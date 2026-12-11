import asyncio
import os
from uuid import uuid4

import pytest
from redis.asyncio import Redis

from daily_brew.api import access_store
from daily_brew.api.access_store import (
    DevelopmentAccessStore,
    RedisAccessStore,
    verifier,
)


def test_idle_absolute_and_no_raw_token(monkeypatch):
    moment = 100.0
    monkeypatch.setattr(access_store, "time", lambda: moment)

    async def exercise():
        nonlocal moment
        store = DevelopmentAccessStore()
        await store.issue("idle-token", "csrf")
        assert "idle-token" not in store.sessions
        assert verifier("idle-token") in store.sessions
        moment += access_store.IDLE + 1
        assert await store.session("idle-token") is None
        await store.issue("active-token", "csrf")
        for _ in range(16):
            moment += 1700
            assert await store.session("active-token") == "csrf"
        moment += 1700
        assert await store.session("active-token") is None

    asyncio.run(exercise())


def test_local_quota_is_atomic_and_expires(monkeypatch):
    moment = 100.0
    monkeypatch.setattr(access_store, "time", lambda: moment)

    async def exercise():
        nonlocal moment
        store = DevelopmentAccessStore()
        results = await asyncio.gather(*(store.quota("chat", 10) for _ in range(50)))
        assert results.count(0) == 10 and results.count(60) == 40
        moment += 60
        assert await store.quota("chat", 10) == 0

    asyncio.run(exercise())


def test_redis_cross_worker_quota_and_session():
    url = os.environ.get("DAILY_BREW_TEST_REDIS_URL")
    if not url:
        pytest.skip("requires an isolated Redis test service")

    async def exercise():
        namespace = f"daily-brew-test-{uuid4().hex}"
        async with (
            Redis.from_url(url) as left_client,
            Redis.from_url(url) as right_client,
        ):
            workers = [
                RedisAccessStore(left_client, namespace),
                RedisAccessStore(right_client, namespace),
            ]
            first, second = workers
            await first.issue("raw-token", "test-csrf")
            assert await second.session("raw-token") == "test-csrf"
            session_key = second.key("session", verifier("raw-token"))
            assert await right_client.ttl(session_key) > 0
            assert b"raw-token" not in await right_client.get(session_key)
            await second.revoke("raw-token")
            assert await first.session("raw-token") is None
            results = await asyncio.gather(
                *(workers[index % 2].quota("chat", 12) for index in range(80))
            )
            assert results.count(0) == 12
            assert all(0 <= retry <= 60 for retry in results)
            quota_key = first.key("quota", "chat")
            assert 0 < await left_client.ttl(quota_key) <= 60
            await left_client.delete(quota_key)

    asyncio.run(exercise())
