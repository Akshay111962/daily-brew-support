import hmac
import secrets
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from daily_brew.api.access_store import ABSOLUTE, AccessStore
from daily_brew.api.quotas import require_quota
from daily_brew.api.routes import chat as chat_routes
from daily_brew.api.routes import internal_support as support
from daily_brew.api.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ChatSessionMessage,
    ChatSessionResetResponse,
    ChatSessionResponse,
)
from daily_brew.api.schemas.support import (
    OpenTicketsResponse,
    OrderSearchRequest,
    OrderSearchResponse,
    ReplyDraftRequest,
    ReplyDraftResponse,
    SupportFlagsResponse,
)
from daily_brew.api.services import BrewBuddyService, ChatSession
from daily_brew.chatbot.memory import (
    MEMORY_ABSOLUTE_TTL,
    is_valid_session_token,
)
from daily_brew.support.service import SupportService

COOKIE = "daily_brew_staff"
CHAT_COOKIE = "daily_brew_chat"
CSRF = "X-CSRF-Token"


class BrowserAccess:
    def __init__(self, origin: str, chat_limit: int, store: AccessStore):
        parts = urlsplit(origin)
        if (
            origin != f"{parts.scheme}://{parts.netloc}"
            or not parts.hostname
            or parts.username is not None
            or parts.scheme not in {"http", "https"}
            or (
                parts.scheme == "http"
                and parts.hostname not in {"127.0.0.1", "localhost", "::1"}
            )
        ):
            raise ValueError(
                "DAILY_BREW_WEB_ORIGIN must be an HTTPS origin or loopback HTTP origin"
            )
        self.origin = origin
        self.secure = parts.scheme == "https"
        self.cookie = f"__Host-{COOKIE}" if self.secure else COOKIE
        self.chat_cookie = f"__Host-{CHAT_COOKIE}" if self.secure else CHAT_COOKIE
        self.store = store
        self.chat_limit = chat_limit


async def browser_access(request: Request) -> BrowserAccess:
    access: BrowserAccess | None = request.app.state.browser_access
    if access is None:
        raise HTTPException(503, "Browser support is disabled")
    origin = request.headers.get("origin")
    if (
        request.headers.get("x-daily-brew-browser") != "1"
        or (origin is not None and origin != access.origin)
        or (request.method != "GET" and origin != access.origin)
    ):
        raise HTTPException(403, "Invalid browser origin")
    return access


Browser = Annotated[BrowserAccess, Depends(browser_access)]
router = APIRouter(prefix="/api/v1/browser", include_in_schema=False)
staff = APIRouter(prefix="/staff")


async def _chat_session(
    request: Request, access: BrowserAccess, service: BrewBuddyService
) -> ChatSession:
    raw_token = request.cookies.get(access.chat_cookie)
    session = await service.load_or_create_memory(
        raw_token if is_valid_session_token(raw_token) else None
    )
    settings = request.app.state.api_settings
    if settings.free_demo and session[2] != "persisted":
        await require_quota(
            request, "new_chat_session", settings.new_sessions_per_minute
        )
    return session


class LoginRequest(BaseModel):
    key: str = Field(min_length=1, max_length=512)


def _set_chat_cookie(response: Response, access: BrowserAccess, token: str) -> None:
    response.set_cookie(
        access.chat_cookie,
        token,
        max_age=MEMORY_ABSOLUTE_TTL,
        httponly=True,
        secure=access.secure,
        samesite="strict",
        path="/",
    )


async def require_session(request: Request, access: Browser) -> str:
    settings = request.app.state.api_settings
    await require_quota(request, "staff", settings.staff_limit)
    token = request.cookies.get(access.cookie, "")
    csrf = await access.store.session(token) if token else None
    if csrf is None:
        request.state.security_event = "authentication_failure"
        raise HTTPException(401, "Staff sign-in required")
    supplied = request.headers.get(CSRF, "")
    if request.method != "GET" and not hmac.compare_digest(
        supplied.encode(), csrf.encode()
    ):
        request.state.security_event = "csrf_rejected"
        raise HTTPException(403, "Invalid CSRF token")
    return csrf


@router.get("/chat/session", response_model=ChatSessionResponse)
async def get_chat_session(
    request: Request,
    response: Response,
    access: Browser,
) -> ChatSessionResponse:
    service: BrewBuddyService | None = getattr(request.app.state, "chat_service", None)
    raw_token = request.cookies.get(access.chat_cookie)
    if service is None or not hasattr(service, "load_or_create_memory"):
        return ChatSessionResponse(memory_status="ephemeral_dev")
    token, mem, status = await service.load_or_create_memory(
        raw_token if is_valid_session_token(raw_token) else None
    )
    if status in {"persisted", "ephemeral_dev"} and raw_token == token:
        _set_chat_cookie(response, access, token)
    return ChatSessionResponse(
        conversation_id=mem.conversation_id if mem.recent_messages else None,
        memory_status=status,
        messages=[
            ChatSessionMessage(
                role=m.role,
                content=m.content,
                intent=m.intent,
                timestamp=m.timestamp,
            )
            for m in mem.recent_messages
        ],
        active_product=mem.active_product,
        preferred_outlet=mem.preferred_outlet,
        preferred_coffee=mem.preferred_coffee,
        budget_inr=mem.budget_inr,
    )


@router.delete("/chat/session", response_model=ChatSessionResetResponse)
async def reset_chat_session(
    request: Request,
    response: Response,
    access: Browser,
) -> ChatSessionResetResponse:
    service: BrewBuddyService | None = getattr(request.app.state, "chat_service", None)
    raw_token = request.cookies.get(access.chat_cookie)
    status = "reset"
    if (
        service is not None
        and getattr(service, "memory_store", None) is not None
        and is_valid_session_token(raw_token)
    ):
        assert raw_token is not None
        assert service.memory_store is not None
        del_res = await service.memory_store.delete(raw_token)
        status = del_res.status
    response.delete_cookie(
        access.chat_cookie,
        path="/",
        httponly=True,
        secure=access.secure,
        samesite="strict",
    )
    return ChatSessionResetResponse(status="reset", memory_status=status)


@router.post("/chat", response_model=ChatResponse)
async def browser_chat(
    payload: ChatRequest,
    request: Request,
    response: Response,
    access: Browser,
    service: Annotated[BrewBuddyService, Depends(chat_routes.get_chat_service)],
) -> ChatResponse | StreamingResponse:
    await require_quota(request, "chat", access.chat_limit)
    accept = request.headers.get("accept", "").lower()
    if "text/event-stream" in accept and hasattr(service, "stream_with_session"):
        return chat_routes.build_sse_response(
            payload=payload,
            request=request,
            service=service,
            session=await _chat_session(request, access, service),
            cookie_name=access.chat_cookie,
            cookie_secure=access.secure,
        )

    if hasattr(service, "answer_with_session") and (
        getattr(service, "memory_store", None) is not None
        or getattr(service, "business_service", None) is not None
    ):
        result, token, _ = await service.answer_with_session(
            payload.question,
            session=await _chat_session(request, access, service),
            history=payload.history or None,
        )
        _set_chat_cookie(response, access, token)
        return chat_routes._result_to_chat_response(result, request)

    return await chat_routes.chat(payload, request, None, service)


@router.post("/chat/stream")
async def browser_chat_stream(
    payload: ChatRequest,
    request: Request,
    access: Browser,
    service: Annotated[BrewBuddyService, Depends(chat_routes.get_chat_service)],
) -> StreamingResponse:
    await require_quota(request, "chat", access.chat_limit)
    return chat_routes.build_sse_response(
        payload=payload,
        request=request,
        service=service,
        session=await _chat_session(request, access, service),
        cookie_name=access.chat_cookie,
        cookie_secure=access.secure,
    )


@staff.post("/session", status_code=204)
async def login(
    payload: LoginRequest, request: Request, response: Response, access: Browser
) -> None:
    await require_quota(request, "login", request.app.state.api_settings.login_limit)
    expected = request.app.state.support_settings.staff_api_key
    if not expected:
        raise HTTPException(503, "Staff sign-in is unavailable")
    if not hmac.compare_digest(payload.key.encode(), expected.encode()):
        request.state.security_event = "authentication_failure"
        raise HTTPException(401, "Invalid staff credential")
    old_token = request.cookies.get(access.cookie)
    if old_token:
        await access.store.revoke(old_token)
    token = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(32)
    await access.store.issue(token, csrf)
    response.headers[CSRF] = csrf
    response.set_cookie(
        access.cookie,
        token,
        max_age=ABSOLUTE,
        httponly=True,
        secure=access.secure,
        samesite="strict",
        path="/",
    )


@staff.get("/session", status_code=204)
async def session(
    response: Response, csrf: Annotated[str, Depends(require_session)]
) -> None:
    response.headers[CSRF] = csrf


@staff.delete("/session", status_code=204, dependencies=[Depends(require_session)])
async def logout(request: Request, response: Response, access: Browser) -> None:
    await access.store.revoke(request.cookies[access.cookie])
    response.delete_cookie(
        access.cookie,
        path="/",
        httponly=True,
        secure=access.secure,
        samesite="strict",
    )


private = APIRouter(dependencies=[Depends(require_session)])
Service = Annotated[SupportService, Depends(support.get_support_service)]


@private.post("/orders/search")
async def search(
    payload: OrderSearchRequest, request: Request, service: Service
) -> OrderSearchResponse:
    return await support.search_orders(payload, request, None, service)


@private.get("/tickets/open")
async def tickets(
    request: Request,
    service: Service,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0, le=1_000_000_000)] = 0,
) -> OpenTicketsResponse:
    return await support.list_open_tickets(request, None, service, limit, offset)


@private.get("/flags")
async def flags(
    request: Request,
    service: Service,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0, le=1_000_000_000)] = 0,
) -> SupportFlagsResponse:
    return await support.get_flags(request, None, service, limit=limit, offset=offset)


@private.put("/tickets/{ticket_id}/draft")
async def draft(
    ticket_id: str, payload: ReplyDraftRequest, request: Request, service: Service
) -> ReplyDraftResponse:
    return await support.save_reply_draft(ticket_id, payload, request, None, service)


staff.include_router(private)
router.include_router(staff)
