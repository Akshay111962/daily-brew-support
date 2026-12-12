from __future__ import annotations

import hmac
import json
from collections.abc import AsyncIterator
from contextlib import aclosing
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse

from daily_brew.api.quotas import require_quota
from daily_brew.api.schemas.chat import ChatRequest, ChatResponse
from daily_brew.api.services import BrewBuddyService, ChatSession
from daily_brew.chatbot.baseline import Result
from daily_brew.chatbot.memory import MEMORY_ABSOLUTE_TTL
from daily_brew.core.config import APISettings

router = APIRouter(prefix="/api/v1", tags=["chat"])

_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})

_PROVIDER_ERROR_MAP: dict[str, tuple[int, str]] = {
    "rate_limited": (
        429,
        "Brew Buddy's AI limit has been reached. "
        "Try a catalogue question or come back later.",
    ),
    "budget_unavailable": (
        503,
        "Brew Buddy's AI is temporarily unavailable. "
        "You can still ask about the catalogue.",
    ),
    "prompt_budget_exceeded": (
        422,
        "This question is too large for the demo AI. Try a shorter question.",
    ),
    "timeout": (504, "Upstream LLM request timed out"),
    "connection_error": (503, "Upstream LLM service is unavailable"),
    "provider_unavailable": (503, "Upstream LLM service is unavailable"),
    "authentication_error": (502, "Upstream LLM authentication failed"),
}


def _extract_bearer_token(header_value: str | None) -> str | None:
    if not header_value:
        return None
    scheme, _, token = header_value.partition(" ")
    if scheme.lower() != "bearer":
        return None
    stripped = token.strip()
    return stripped or None


async def require_chat_access(request: Request) -> None:
    api_settings: APISettings = request.app.state.api_settings
    client_host = request.client.host if request.client else None
    if api_settings.api_key is not None:
        supplied = (
            request.headers.get("x-api-key")
            or _extract_bearer_token(request.headers.get("authorization"))
            or ""
        )
        if not hmac.compare_digest(supplied.encode(), api_settings.api_key.encode()):
            request.state.security_event = "authentication_failure"
            raise HTTPException(
                status_code=401,
                detail="Invalid or missing API key",
                headers={"WWW-Authenticate": "Bearer"},
            )
    elif client_host not in _LOOPBACK_HOSTS:
        raise HTTPException(
            status_code=403,
            detail="Chat endpoint requires DAILY_BREW_API_KEY for non-local access",
        )

    await require_quota(request, "chat", api_settings.rate_limit_per_minute)


def get_chat_service(request: Request) -> BrewBuddyService:
    ready: bool = getattr(request.app.state, "chatbot_ready", False)
    service: BrewBuddyService | None = getattr(request.app.state, "chat_service", None)
    if not ready or service is None:
        raise HTTPException(
            status_code=503, detail="Chatbot service is currently unavailable"
        )
    return service


def _result_to_chat_response(result: Result, request: Request) -> ChatResponse:
    logger = request.app.state.logger
    logger.info(
        "Chat pipeline usage",
        extra={
            "provider_ms": result.llm_latency_ms,
            "input_tokens": result.input_tokens,
            "output_tokens": result.output_tokens,
            "retrieval_ms": result.retrieval_latency_ms,
            "verification_ms": result.deterministic_verification_ms,
        },
    )
    if result.status == "error":
        code = result.error or "provider_error"
        status_code, detail = _PROVIDER_ERROR_MAP.get(
            code, (502, "Upstream LLM request failed")
        )
        logger.warning("Chat request failed: code=%s status=%s", code, status_code)
        headers = (
            {"Retry-After": str(result.retry_after_seconds)}
            if result.retry_after_seconds is not None
            else None
        )
        raise HTTPException(status_code=status_code, detail=detail, headers=headers)

    is_abstained = (
        result.retrieval_status == "UNSUPPORTED"
        or result.final_verification_decision == "ABSTAIN"
    )
    status: Literal["answered", "abstained"] = (
        "abstained" if is_abstained else "answered"
    )
    logger.info(
        "Chat completed: status=%s intent=%s route=%s retrieval=%s decision=%s "
        "correction=%s",
        status,
        result.intent,
        result.execution_route,
        result.retrieval_status,
        result.final_verification_decision,
        result.correction_attempted,
    )
    return ChatResponse(
        answer=result.answer or "",
        status=status,
        retrieval_status=result.retrieval_status or "UNSUPPORTED",
        verification_decision=result.final_verification_decision or "ABSTAIN",
        correction_attempted=result.correction_attempted,
        intent=result.intent,
        execution_route=result.execution_route,
        memory_status=result.memory_status,
        products=list(result.products),
        outlets=list(result.outlets),
        suggested_followups=list(result.suggested_followups),
    )


def _sse_event(event_name: str, payload: dict[str, object]) -> str:
    return f"event: {event_name}\ndata: {json.dumps(payload)}\n\n"


def build_sse_response(
    *,
    payload: ChatRequest,
    request: Request,
    service: BrewBuddyService,
    session: ChatSession | None = None,
    cookie_name: str | None = None,
    cookie_secure: bool = False,
) -> StreamingResponse:
    async def _generate() -> AsyncIterator[str]:
        stream = service.stream_with_session(
            payload.question,
            session=session,
            history=payload.history or None,
        )
        async with aclosing(stream):
            async for kind, data in stream:
                if kind == "delta":
                    yield _sse_event("delta", {"content": str(data)})
                elif kind == "done" and isinstance(data, Result):
                    if data.status == "error":
                        code = data.error or "provider_error"
                        status, detail = _PROVIDER_ERROR_MAP.get(
                            code, (502, "Upstream LLM request failed")
                        )
                        request.app.state.logger.warning(
                            "Chat stream failed: code=%s",
                            code,
                            extra={"provider_ms": data.llm_latency_ms},
                        )
                        yield _sse_event(
                            "error",
                            {
                                "detail": detail,
                                "status": status,
                                "retry_after_seconds": data.retry_after_seconds,
                            },
                        )
                        return
                    chat_resp = _result_to_chat_response(data, request)
                    yield _sse_event("done", chat_resp.model_dump())

    resp = StreamingResponse(
        _generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
    if cookie_name and session:
        resp.set_cookie(
            cookie_name,
            session[0],
            max_age=MEMORY_ABSOLUTE_TTL,
            httponly=True,
            secure=cookie_secure,
            samesite="strict",
            path="/",
        )
    return resp


@router.post("/chat", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    request: Request,
    _: Annotated[None, Depends(require_chat_access)],
    service: Annotated[BrewBuddyService, Depends(get_chat_service)],
) -> ChatResponse | StreamingResponse:
    accept = request.headers.get("accept", "").lower()
    if "text/event-stream" in accept and hasattr(service, "stream_with_session"):
        return build_sse_response(payload=payload, request=request, service=service)

    result = (
        await service.answer_question(payload.question, history=payload.history)
        if payload.history
        else await service.answer_question(payload.question)
    )
    return _result_to_chat_response(result, request)


@router.post("/chat/stream")
async def chat_stream(
    payload: ChatRequest,
    request: Request,
    _: Annotated[None, Depends(require_chat_access)],
    service: Annotated[BrewBuddyService, Depends(get_chat_service)],
) -> StreamingResponse:
    return build_sse_response(payload=payload, request=request, service=service)
