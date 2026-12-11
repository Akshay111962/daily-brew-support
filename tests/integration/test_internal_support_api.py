from __future__ import annotations

import csv
import json
import logging
import shutil
from io import StringIO
from pathlib import Path

import httpx
import pytest
from redis.exceptions import ConnectionError as RedisConnectionError

from daily_brew.api.access_store import verifier
from daily_brew.api.main import app
from daily_brew.chatbot.baseline import Result
from daily_brew.core.logging import JsonFormatter
from daily_brew.support.import_data import import_support_csv
from scripts.generate_support_data import ORDERS_HEADER, TICKETS_HEADER


def _clear_all_env(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    for name in (
        "LLM_API_KEY",
        "LLM_MODEL",
        "LLM_PROVIDER",
        "DAILY_BREW_API_KEY",
        "DAILY_BREW_RATE_LIMIT_PER_MINUTE",
        "DAILY_BREW_LOG_LEVEL",
        "DAILY_BREW_WEB_ORIGIN",
        "SUPPORT_STAFF_API_KEY",
        "DAILY_BREW_SUPPORT_DB_PATH",
        "DAILY_BREW_ORDERS_CSV_PATH",
        "DAILY_BREW_TICKETS_CSV_PATH",
    ):
        monkeypatch.delenv(name, raising=False)


def _setup_support_workspace(
    tmp_path: Path,
    monkeypatch,
    env_text: str,
) -> Path:
    for folder in ("eval", "kb"):
        source = Path(__file__).resolve().parents[2] / folder
        shutil.copytree(source, tmp_path / folder)

    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    orders_csv = data_dir / "orders.csv"
    tickets_csv = data_dir / "tickets.csv"
    db_path = data_dir / "support.sqlite3"

    with orders_csv.open("w", encoding="utf-8", newline="") as handle:
        w = csv.writer(handle)
        w.writerow(ORDERS_HEADER)
        w.writerow(
            [
                "DB10231",
                "9876500011",
                "Asha R",
                "2026-11-20T10:12:00",
                "2026-11-20T15:00:00",
                "shipped",
                "Delhivery",
                "DL883201",
                "560034",
                "Cold Brew 6-pack x1",
                "540",
            ]
        )
        w.writerow(
            [
                "DB10233",
                "9876500011",
                "Asha R",
                "2026-11-25T09:05:00",
                "",
                "packed",
                "",
                "",
                "560034",
                "Instant Coffee x3",
                "747",
            ]
        )

    with tickets_csv.open("w", encoding="utf-8", newline="") as handle:
        w = csv.writer(handle)
        w.writerow(TICKETS_HEADER)
        w.writerow(
            [
                "T501",
                "9876500011",
                "2026-11-26T11:00:00",
                "whatsapp",
                "where is my order??",
                "open",
            ]
        )
        w.writerow(
            [
                "T503",
                "9876500011",
                "2026-11-27T11:00:00",
                "chat",
                "second open ticket",
                "open",
            ]
        )

    import_support_csv(db_path, orders_csv, tickets_csv)
    _clear_all_env(monkeypatch, tmp_path)
    (tmp_path / ".env").write_text(env_text, encoding="utf-8")
    return db_path


@pytest.mark.anyio
@pytest.mark.parametrize("anyio_backend", ["asyncio"])
async def test_production_access_store_outage_fails_closed(
    anyio_backend,
    tmp_path,
    monkeypatch,
):
    origin = "https://brew.example"
    _setup_support_workspace(
        tmp_path,
        monkeypatch,
        "DAILY_BREW_MODE=production\nDAILY_BREW_REDIS_URL=redis://localhost\n"
        f"DAILY_BREW_WEB_ORIGIN={origin}\nDAILY_BREW_API_KEY=fixture\n"
        "SUPPORT_STAFF_API_KEY=staff-fixture\n",
    )

    class OfflineRedis:
        async def ping(self):
            raise RedisConnectionError("private connection diagnostic")

        async def eval(self, *args):
            await self.ping()

        async def aclose(self):
            pass

    monkeypatch.setattr(
        "daily_brew.api.main.Redis.from_url", lambda *a, **kw: OfflineRedis()
    )
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url=origin,
        ) as client,
    ):
        assert (await client.get("/health")).status_code == 200
        assert (await client.get("/ready")).json()["reason"] == "access_unavailable"
        login = await client.post(
            "/api/v1/browser/staff/session",
            json={"key": "staff-fixture"},
            headers={"Origin": origin, "X-Daily-Brew-Browser": "1"},
        )
        assert login.status_code == 503
        assert login.json() == {"detail": "Access service unavailable"}
        assert "set-cookie" not in login.headers
        denied = await client.get(
            "/api/v1/internal/tickets/open",
            headers={"X-Support-API-Key": "staff-fixture"},
        )
        assert denied.status_code == 503
        assert denied.headers["X-Request-ID"]


@pytest.mark.anyio
@pytest.mark.parametrize("anyio_backend", ["asyncio"])
async def test_browser_sessions_and_staff_workflow(
    anyio_backend, tmp_path, monkeypatch
):
    origin = "https://brew.example"
    _setup_support_workspace(
        tmp_path,
        monkeypatch,
        f"DAILY_BREW_WEB_ORIGIN={origin}\nSUPPORT_STAFF_API_KEY=staff-fixture\n",
    )
    headers = {"Origin": origin, "X-Daily-Brew-Browser": "1"}
    base = "/api/v1/browser/staff"
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url=origin,
            headers=headers,
        ) as client,
    ):
        assert (await client.get(base + "/tickets/open")).status_code == 401
        blocked = await client.post(
            base + "/session",
            headers={"Origin": "https://other.example"},
            json={"key": "staff-fixture"},
        )
        assert blocked.status_code == 403
        invalid = await client.post(base + "/session", json={"key": "sensitive" * 70})
        assert invalid.status_code == 422 and "sensitive" not in invalid.text
        assert (
            await client.post(base + "/session", json={"key": "bad"})
        ).status_code == 401
        signed_in = await client.post(base + "/session", json={"key": "staff-fixture"})
        assert signed_in.status_code == 204
        cookie = signed_in.headers["set-cookie"].lower()
        assert all(
            value in cookie for value in ("httponly", "secure", "samesite=strict")
        )
        assert "staff-fixture" not in cookie
        assert "__host-daily_brew_staff=" in cookie and "path=/" in cookie
        assert "domain=" not in cookie
        client.headers["X-CSRF-Token"] = signed_in.headers["X-CSRF-Token"]
        assert (await client.get(base + "/session")).status_code == 204
        result = await client.post(base + "/orders/search", json={"query": "DB10231"})
        assert {order["order_id"] for order in result.json()["orders"]} == {
            "DB10231",
            "DB10233",
        }
        assert result.headers["cache-control"] == "no-store"
        assert (await client.get(base + "/flags")).status_code == 200
        first = (await client.get(base + "/tickets/open?limit=1")).json()
        second = (await client.get(base + "/tickets/open?limit=1&offset=1")).json()
        assert first["total_open_tickets"] == second["total_open_tickets"] == 2
        assert (
            first["tickets"][0]["ticket"]["ticket_id"]
            != second["tickets"][0]["ticket"]["ticket_id"]
        )
        assert (await client.get(base + "/tickets/open?limit=201")).status_code == 422
        assert (
            await client.put(
                base + "/tickets/T501/draft",
                headers={"X-CSRF-Token": "wrong"},
                json={"draft_text": "Blocked"},
            )
        ).status_code == 403
        assert (
            await client.put(
                base + "/tickets/T501/draft",
                headers={"Origin": "https://other.example"},
                json={"draft_text": "Blocked"},
            )
        ).status_code == 403
        saved = await client.put(
            base + "/tickets/T501/draft", json={"draft_text": "Draft only"}
        )
        assert saved.json()["sent"] is False
        opened = await client.get(base + "/tickets/open")
        assert any(
            item["saved_draft"] and item["saved_draft"]["draft_text"] == "Draft only"
            for item in opened.json()["tickets"]
        )
        assert (await client.get("/api/v1/internal/tickets/open")).status_code == 401
        token = client.cookies.get("__Host-daily_brew_staff")
        assert (await client.delete(base + "/session")).status_code == 204
        assert (await client.get(base + "/session")).status_code == 401
        client.cookies.set("__Host-daily_brew_staff", token, domain="brew.example")
        assert (await client.get(base + "/session")).status_code == 401
        client.cookies.clear()
        await client.post(base + "/session", json={"key": "staff-fixture"})
        token = client.cookies.get("__Host-daily_brew_staff", domain="brew.example")
        csrf, absolute, _ = app.state.access_store.sessions[verifier(token)]
        app.state.access_store.sessions[verifier(token)] = (csrf, absolute, 0)
        assert (await client.get(base + "/session")).status_code == 401


@pytest.mark.anyio
@pytest.mark.parametrize("anyio_backend", ["asyncio"])
async def test_browser_chat_uses_service_and_keeps_programmatic_auth(
    anyio_backend,
    tmp_path,
    monkeypatch,
):
    origin = "http://127.0.0.1:5173"
    _setup_support_workspace(
        tmp_path,
        monkeypatch,
        (
            f"DAILY_BREW_WEB_ORIGIN={origin}\nDAILY_BREW_API_KEY=programmatic\n"
            "DAILY_BREW_RATE_LIMIT_PER_MINUTE=1\n"
        ),
    )

    class ChatService:
        async def answer_question(self, question):
            assert question == "Coffee?"
            return Result(
                question,
                "model",
                1.0,
                "ok",
                answer="Integration fixture",
                retrieval_status="SUPPORTED",
                final_verification_decision="PASS",
            )

    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url=origin,
        ) as client,
    ):
        app.state.chatbot_ready = True
        app.state.chat_service = ChatService()
        body = {"question": "Coffee?"}
        route = "/api/v1/browser/chat"
        assert (await client.post(route, json=body)).status_code == 403
        hdr = {"Origin": origin, "X-Daily-Brew-Browser": "1"}
        result = await client.post(route, json=body, headers=hdr)
        assert result.json()["answer"] == "Integration fixture"
        assert (await client.post(route, json=body, headers=hdr)).status_code == 429
        assert (await client.post("/api/v1/chat", json=body)).status_code == 401


@pytest.mark.anyio
@pytest.mark.parametrize("anyio_backend", ["asyncio"])
async def test_internal_endpoints_fail_closed_when_staff_key_unconfigured(
    anyio_backend, tmp_path, monkeypatch
):
    _setup_support_workspace(
        tmp_path,
        monkeypatch,
        "DAILY_BREW_API_KEY=public-chat-key\nSUPPORT_STAFF_API_KEY=\n",
    )
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app, client=("127.0.0.1", 5000)),
            base_url="http://test",
        ) as client:
            r1 = await client.post(
                "/api/v1/internal/orders/search",
                json={"query": "9876500011"},
            )
            r2 = await client.get(
                "/api/v1/internal/tickets/open",
                headers={"X-API-Key": "public-chat-key"},
            )
            r3 = await client.get("/api/v1/internal/flags")
            r4 = await client.put(
                "/api/v1/internal/tickets/T501/draft",
                json={"draft_text": "unauthorized"},
            )
    for resp in (r1, r2, r3, r4):
        assert resp.status_code == 503
        assert "not configured" in resp.json()["detail"].lower()


@pytest.mark.anyio
@pytest.mark.parametrize("anyio_backend", ["asyncio"])
async def test_internal_endpoints_auth_crud_and_privacy(
    anyio_backend, tmp_path, monkeypatch
):
    _setup_support_workspace(
        tmp_path,
        monkeypatch,
        "LLM_API_KEY=mock-llm-secret\n"
        "DAILY_BREW_API_KEY=public-only-key\n"
        "SUPPORT_STAFF_API_KEY=staff-secret-token\n",
    )
    log_stream = StringIO()
    logger = logging.getLogger("daily_brew")
    handler = logging.StreamHandler(log_stream)
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)

    def mock_groq(request):
        return httpx.Response(
            200,
            json={
                "model": "openai/gpt-oss-20b",
                "choices": [
                    {
                        "message": {
                            "content": (
                                "To check your order status, please share your "
                                "order number so I can connect you with our support "
                                "team for follow-up."
                            )
                        },
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": 10,
                    "completion_tokens": 8,
                    "total_tokens": 18,
                },
            },
        )

    try:
        async with app.router.lifespan_context(app):
            app.state.http_client = httpx.AsyncClient(
                transport=httpx.MockTransport(mock_groq)
            )
            app.state.chat_service.provider.client = app.state.http_client
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),
                base_url="http://test",
            ) as client:
                # 1. Missing or invalid or public-key auth -> 401
                unauth = await client.post(
                    "/api/v1/internal/orders/search",
                    json={"query": "9876500011"},
                )
                wrong_key = await client.post(
                    "/api/v1/internal/orders/search",
                    headers={"X-Support-API-Key": "public-only-key"},
                    json={"query": "9876500011"},
                )
                assert unauth.status_code == 401
                assert wrong_key.status_code == 401

                staff_headers = {"X-Support-API-Key": "staff-secret-token"}

                # 2. Authorized order search (newest first)
                ok_search = await client.post(
                    "/api/v1/internal/orders/search",
                    headers=staff_headers,
                    json={"query": "DB10231"},
                )
                assert ok_search.status_code == 200
                body = ok_search.json()
                assert body["customer_phone"] == "9876500011"
                assert [o["order_id"] for o in body["orders"]] == ["DB10233", "DB10231"]

                # SQL injection attempt rejected cleanly (422) without tracebacks
                sqli = await client.post(
                    "/api/v1/internal/orders/search",
                    headers=staff_headers,
                    json={"query": "' OR '1'='1"},
                )
                assert sqli.status_code == 422

                # 3. Open tickets + suggested replies + multi-ticket flag
                tickets_resp = await client.get(
                    "/api/v1/internal/tickets/open",
                    headers=staff_headers,
                )
                assert tickets_resp.status_code == 200
                t_body = tickets_resp.json()
                assert t_body["total_open_tickets"] == 2
                assert t_body["tickets"][0]["ticket"]["ticket_id"] == "T503"
                assert t_body["tickets"][0]["multiple_open_tickets"] is True
                assert t_body["tickets"][0]["sent"] is False

                # 4. Save edited draft and re-fetch
                draft_resp = await client.put(
                    "/api/v1/internal/tickets/T501/draft",
                    headers=staff_headers,
                    json={"draft_text": "Verified draft text before send."},
                )
                assert draft_resp.status_code == 200
                assert draft_resp.json()["sent"] is False

                missing_draft = await client.put(
                    "/api/v1/internal/tickets/T999/draft",
                    headers=staff_headers,
                    json={"draft_text": "hello"},
                )
                assert missing_draft.status_code == 404

                # 5. Flags endpoint
                flags_resp = await client.get(
                    "/api/v1/internal/flags?as_of=2026-11-28T00:00:00Z",
                    headers=staff_headers,
                )
                assert flags_resp.status_code == 200
                f_body = flags_resp.json()
                assert f_body["delayed_shipment_count"] == 1
                assert f_body["delayed_shipments"][0]["order_id"] == "DB10231"
                assert f_body["multiple_open_ticket_customer_count"] == 1

                # 6. Public chatbot cannot inspect order DB records
                pub_chat = await client.post(
                    "/api/v1/chat",
                    headers={"X-API-Key": "public-only-key"},
                    json={"question": "Where is order DB10231 for 9876500011?"},
                )
                assert pub_chat.status_code == 200
                assert "DL883201" not in pub_chat.json()["answer"]
                assert "Asha R" not in pub_chat.json()["answer"]
    finally:
        logger.removeHandler(handler)

    logs = log_stream.getvalue()
    assert "staff-secret-token" not in logs
    assert "9876500011" not in logs
    assert "where is my order??" not in logs
    assert "Verified draft text" not in logs
    # Verify JSON valid lines
    parsed_logs = [
        json.loads(line) for line in logs.strip().splitlines() if line.strip()
    ]
    assert parsed_logs
