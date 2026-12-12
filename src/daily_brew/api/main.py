import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import partial
from pathlib import Path
from time import perf_counter
from typing import Literal
from uuid import uuid4

import httpx
from anyio import to_thread
from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from redis.asyncio import Redis
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff
from redis.exceptions import RedisError

from daily_brew.api.access_store import DevelopmentAccessStore, RedisAccessStore
from daily_brew.api.browser import BrowserAccess
from daily_brew.api.browser import router as browser_router
from daily_brew.api.llm_budget import DEMO_COMPLETION_TOKENS, RedisLLMBudget
from daily_brew.api.routes import chat_router, internal_support_router
from daily_brew.api.schemas import ReadinessResponse
from daily_brew.api.services import BrewBuddyService
from daily_brew.business.repository import BusinessRepository
from daily_brew.business.service import BusinessService
from daily_brew.chatbot.memory import (
    DevelopmentMemoryStore,
    RedisConversationMemoryStore,
)
from daily_brew.chatbot.provider import GroqProvider
from daily_brew.chatbot.retrieval import KnowledgeRetriever
from daily_brew.core.config import APISettings, LLMSettings, Settings, SupportSettings
from daily_brew.core.logging import configure_logging, request_id
from daily_brew.support.import_data import import_support_csv
from daily_brew.support.repository import SupportRepository
from daily_brew.support.service import SupportService


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = Settings.load()
    logger = configure_logging(settings.log_level)
    api_settings = APISettings.load()
    support_settings = SupportSettings.load()
    if api_settings.production and not support_settings.staff_api_key:
        raise ValueError("Production requires a staff API key")

    support_service: SupportService | None = None
    business_service: BusinessService | None = None
    try:
        support_repo = SupportRepository(support_settings.db_path)
        if api_settings.free_demo:
            await to_thread.run_sync(
                partial(
                    import_support_csv,
                    support_settings.db_path,
                    support_settings.orders_csv_path,
                    support_settings.tickets_csv_path,
                    preserve_existing=True,
                )
            )
        else:
            await to_thread.run_sync(support_repo.initialize)
        support_service = SupportService(support_repo)
    except (OSError, sqlite3.Error, ValueError):
        if api_settings.free_demo:
            raise RuntimeError("Demo support data initialization failed") from None
        logger.error("Internal support storage initialization failed")

    try:
        business_repo = BusinessRepository(support_settings.business_db_path)
        await to_thread.run_sync(business_repo.initialize)
        business_service = BusinessService(business_repo)
    except (OSError, sqlite3.Error):
        if api_settings.free_demo:
            raise RuntimeError("Demo business data initialization failed") from None
        logger.error("Business catalogue storage initialization failed")

    redis = (
        Redis.from_url(
            api_settings.redis_url,
            socket_connect_timeout=2,
            socket_timeout=2,
            retry=Retry(NoBackoff(), 0),
            max_connections=32 if api_settings.free_demo else None,
        )
        if api_settings.redis_url
        else None
    )
    access_store = (
        RedisAccessStore(redis, api_settings.redis_namespace)
        if redis
        else DevelopmentAccessStore()
    )
    memory_store = (
        RedisConversationMemoryStore(redis, api_settings.redis_namespace)
        if redis
        else DevelopmentMemoryStore()
    )
    app.state.redis = redis
    app.state.access_store = access_store
    app.state.memory_store = memory_store
    app.state.browser_access = (
        BrowserAccess(
            api_settings.web_origin, api_settings.rate_limit_per_minute, access_store
        )
        if api_settings.web_origin
        else None
    )
    http_client = httpx.AsyncClient(
        trust_env=False,
        limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
        timeout=30,
    )
    retriever: KnowledgeRetriever | None = None
    chat_service: BrewBuddyService | None = None
    chatbot_ready = False
    readiness_reason: str | None = None

    try:
        retriever = KnowledgeRetriever()
    except (OSError, ValueError):
        readiness_reason = "retrieval_unavailable"
        logger.error("Retrieval initialization failed")

    if retriever is not None:
        try:
            llm_settings = LLMSettings.load()
        except (OSError, ValueError):
            readiness_reason = "llm_unconfigured"
            logger.warning("Chatbot disabled: invalid or missing LLM configuration")
        else:
            session_provider = None
            if api_settings.free_demo:
                assert redis is not None  # Required by production settings.
                budget = RedisLLMBudget(redis, api_settings)

                def demo_provider(token: str | None) -> GroqProvider:
                    return GroqProvider(
                        http_client,
                        llm_settings,
                        max_completion_tokens=DEMO_COMPLETION_TOKENS,
                        admit=partial(budget.admit, token),
                    )

                session_provider = demo_provider
            provider = (
                session_provider(None)
                if session_provider
                else GroqProvider(http_client, llm_settings)
            )
            chat_service = BrewBuddyService(
                retriever,
                provider,
                llm_settings.model,
                business_service=business_service,
                memory_store=memory_store,
                session_provider=session_provider,
            )
            chatbot_ready = True

    app.state.settings = settings
    app.state.api_settings = api_settings
    app.state.support_settings = support_settings
    app.state.logger = logger
    app.state.http_client = http_client
    app.state.retriever = retriever
    app.state.chat_service = chat_service
    app.state.support_service = support_service
    app.state.business_service = business_service
    app.state.chatbot_ready = chatbot_ready
    app.state.readiness_reason = readiness_reason

    logger.info("Application started")
    try:
        yield
    finally:
        if retriever is not None:
            retriever.close()
        await http_client.aclose()
        if redis is not None:
            await redis.aclose()
        logger.info("Application stopped")


app = FastAPI(title="Daily Brew", lifespan=lifespan)
app.include_router(chat_router)
app.include_router(internal_support_router)
app.include_router(browser_router)


@app.middleware("http")
async def observe_request(request: Request, call_next):
    identity = uuid4().hex
    token = request_id.set(identity)
    start = perf_counter()
    status = 500
    try:
        settings = getattr(request.app.state, "api_settings", None)
        if (
            settings
            and not settings.expose_docs
            and request.url.path.rstrip("/")
            in {"/docs", "/docs/oauth2-redirect", "/redoc", "/openapi.json"}
        ):
            response = JSONResponse({"detail": "Not Found"}, status_code=404)
        else:
            response = await call_next(request)
        status = response.status_code
        response.headers["X-Request-ID"] = identity
        response.headers["X-Content-Type-Options"] = "nosniff"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response
    finally:
        logger = getattr(request.app.state, "logger", None)
        if logger:
            logger.info(
                "HTTP request",
                extra={
                    "method": request.method,
                    "route": getattr(request.scope.get("route"), "path", None),
                    "status": status,
                    "duration_ms": round((perf_counter() - start) * 1000, 2),
                    "security_event": getattr(request.state, "security_event", None),
                },
            )
        request_id.reset(token)


@app.exception_handler(RedisError)
async def access_store_unavailable(request: Request, exc: RedisError) -> JSONResponse:
    request.state.security_event = "access_store_unavailable"
    return JSONResponse(
        status_code=503, content={"detail": "Access service unavailable"}
    )


@app.exception_handler(RequestValidationError)
async def validate_request(request: Request, exc: RequestValidationError):
    settings = getattr(request.app.state, "api_settings", None)
    if request.url.path.startswith("/api/v1/browser") or (
        settings and settings.free_demo
    ):
        return JSONResponse(status_code=422, content={"detail": "Invalid submission"})
    return await request_validation_exception_handler(request, exc)


_DIST = Path(__file__).resolve().parents[3] / "frontend" / "dist"
if (_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=_DIST / "assets"), name="assets")


@app.get("/third-party-notices.txt", include_in_schema=False)
async def frontend_notices() -> FileResponse:
    notices = _DIST.parents[1] / "THIRD_PARTY_NOTICES"
    if not notices.is_file():
        raise HTTPException(404, "Frontend notices are unavailable")
    return FileResponse(notices, media_type="text/plain")


@app.get("/", include_in_schema=False)
@app.get("/staff", include_in_schema=False)
async def frontend() -> FileResponse:
    index = _DIST / "index.html"
    if not index.is_file():
        raise HTTPException(404, "Frontend build is unavailable")
    return FileResponse(
        index,
        headers={
            "Cache-Control": "no-cache",
            "Content-Security-Policy": (
                "default-src 'self'; base-uri 'none'; object-src 'none'; "
                "frame-ancestors 'none'; form-action 'self'"
            ),
        },
    )


@app.get("/health")
async def health() -> dict[str, Literal["ok"]]:
    return {"status": "ok"}


@app.get("/ready", response_model=ReadinessResponse, response_model_exclude_none=True)
async def ready(request: Request) -> ReadinessResponse | JSONResponse:
    redis = getattr(request.app.state, "redis", None)
    if redis is not None:
        try:
            await redis.ping()
        except RedisError:
            return JSONResponse(
                status_code=503,
                content={"status": "not_ready", "reason": "access_unavailable"},
            )
    settings = getattr(request.app.state, "api_settings", None)
    if settings and settings.production:
        service = request.app.state.support_service
        try:
            if service is None:
                raise sqlite3.OperationalError("Support unavailable")
            await to_thread.run_sync(service.repository.check_schema)
        except (OSError, sqlite3.Error):
            return JSONResponse(
                status_code=503,
                content={"status": "not_ready", "reason": "support_unavailable"},
            )
    if getattr(request.app.state, "chatbot_ready", False):
        return ReadinessResponse(status="ready")
    reason = getattr(request.app.state, "readiness_reason", None) or "unavailable"
    return JSONResponse(
        status_code=503,
        content=ReadinessResponse(status="not_ready", reason=reason).model_dump(),
    )
