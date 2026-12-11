from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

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
