from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from daily_brew.api.browser import BrowserAccess
from daily_brew.api.browser import router as browser_router
from daily_brew.api.routes import chat_router, internal_support_router
from daily_brew.api.schemas import ReadinessResponse
from daily_brew.api.services import BrewBuddyService, SlidingWindowRateLimiter
from daily_brew.chatbot.provider import GroqProvider
from daily_brew.chatbot.retrieval import KnowledgeRetriever
from daily_brew.core.config import APISettings, LLMSettings, Settings, SupportSettings
from daily_brew.core.logging import configure_logging
from daily_brew.support.repository import SupportRepository
from daily_brew.support.service import SupportService


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = Settings.load()
    logger = configure_logging(settings.log_level)
    api_settings = APISettings.load()
    support_settings = SupportSettings.load()
    app.state.browser_access = (
        BrowserAccess(api_settings.web_origin, api_settings.rate_limit_per_minute)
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
    support_service: SupportService | None = None
    chatbot_ready = False
    readiness_reason: str | None = None

    try:
        support_repo = SupportRepository(support_settings.db_path)
        support_repo.initialize()
        support_service = SupportService(support_repo)
    except OSError:
        logger.error("Internal support storage initialization failed")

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
            provider = GroqProvider(http_client, llm_settings)
            chat_service = BrewBuddyService(retriever, provider, llm_settings.model)
            chatbot_ready = True

    app.state.settings = settings
    app.state.api_settings = api_settings
    app.state.support_settings = support_settings
    app.state.logger = logger
    app.state.http_client = http_client
    app.state.retriever = retriever
    app.state.chat_service = chat_service
    app.state.support_service = support_service
    app.state.chatbot_ready = chatbot_ready
    app.state.readiness_reason = readiness_reason
    app.state.rate_limiter = SlidingWindowRateLimiter(
        api_settings.rate_limit_per_minute
    )

    logger.info("Application started")
    try:
        yield
    finally:
        if retriever is not None:
            retriever.close()
        await http_client.aclose()
        logger.info("Application stopped")


app = FastAPI(title="Daily Brew", lifespan=lifespan)
app.include_router(chat_router)
app.include_router(internal_support_router)
app.include_router(browser_router)


@app.middleware("http")
async def prevent_support_caching(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/v1/browser"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def validate_request(request: Request, exc: RequestValidationError):
    if request.url.path.startswith("/api/v1/browser"):
        return JSONResponse(status_code=422, content={"detail": "Invalid submission"})
    return await request_validation_exception_handler(request, exc)


_DIST = Path(__file__).resolve().parents[3] / "frontend" / "dist"
if (_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=_DIST / "assets"), name="assets")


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
    if getattr(request.app.state, "chatbot_ready", False):
        return ReadinessResponse(status="ready")
    reason = getattr(request.app.state, "readiness_reason", None) or "unavailable"
    return JSONResponse(
        status_code=503,
        content=ReadinessResponse(status="not_ready", reason=reason).model_dump(),
    )
