import sqlite3
from unittest.mock import AsyncMock, Mock

import httpx
import pytest

from daily_brew.api.main import app


@pytest.mark.anyio
@pytest.mark.parametrize("anyio_backend", ["asyncio"])
@pytest.mark.parametrize("storage_fails", [False, True])
async def test_production_lifespan_reports_storage_and_releases_resources(
    anyio_backend, storage_fails, tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    for name, value in {
        "DAILY_BREW_MODE": "production",
        "DAILY_BREW_WEB_ORIGIN": "https://brew.example",
        "DAILY_BREW_REDIS_URL": "redis://localhost",
        "DAILY_BREW_SUPPORT_DB_PATH": str(tmp_path / "support.sqlite3"),
        "DAILY_BREW_API_KEY": "synthetic-programmatic-fixture",
        "SUPPORT_STAFF_API_KEY": "synthetic-staff-fixture",
        "LLM_PROVIDER": "groq",
        "LLM_MODEL": "openai/gpt-oss-20b",
        "LLM_API_KEY": "synthetic-provider-fixture",
    }.items():
        monkeypatch.setenv(name, value)
    redis = Mock(ping=AsyncMock(return_value=True), aclose=AsyncMock())
    retriever = Mock(close=Mock())
    monkeypatch.setattr("daily_brew.api.main.Redis.from_url", lambda *a, **kw: redis)
    monkeypatch.setattr("daily_brew.api.main.KnowledgeRetriever", lambda: retriever)
    if storage_fails:
        monkeypatch.setattr(
            "daily_brew.api.main.SupportRepository.initialize",
            Mock(side_effect=sqlite3.OperationalError("synthetic storage failure")),
        )
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="https://brew.example"
        ) as client,
    ):
        upstream = app.state.http_client
        assert not upstream.is_closed
        assert (await client.get("/health")).json() == {"status": "ok"}
        readiness = await client.get("/ready")
        if storage_fails:
            assert readiness.status_code == 503
            assert readiness.json() == {
                "status": "not_ready",
                "reason": "support_unavailable",
            }
        else:
            assert readiness.status_code == 200
            assert readiness.json() == {"status": "ready"}
    assert upstream.is_closed
    redis.aclose.assert_awaited_once()
    retriever.close.assert_called_once()
