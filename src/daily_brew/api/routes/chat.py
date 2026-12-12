from __future__ import annotations

import hmac
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request

from daily_brew.api.quotas import require_quota
from daily_brew.api.schemas.chat import ChatRequest, ChatResponse
from daily_brew.api.services import BrewBuddyService
from daily_brew.core.config import APISettings

router = APIRouter(prefix="/api/v1", tags=["chat"])

_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})

_PROVIDER_ERROR_MAP: dict[str, tuple[int, str]] = {
    "rate_limited": (429, "Upstream LLM rate limit exceeded"),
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


@router.post("/chat", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    request: Request,
    _: Annotated[None, Depends(require_chat_access)],
    service: Annotated[BrewBuddyService, Depends(get_chat_service)],
) -> ChatResponse:
    logger = request.app.state.logger
    result = (
        await service.answer_question(payload.question, history=payload.history)
        if payload.history
        else await service.answer_question(payload.question)
    )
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
        raise HTTPException(status_code=status_code, detail=detail)

    is_abstained = (
        result.retrieval_status == "UNSUPPORTED"
        or result.final_verification_decision == "ABSTAIN"
    )
    status: Literal["answered", "abstained"] = (
        "abstained" if is_abstained else "answered"
    )
    logger.info(
        "Chat completed: status=%s intent=%s retrieval=%s decision=%s correction=%s",
        status,
        result.intent,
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
    )
