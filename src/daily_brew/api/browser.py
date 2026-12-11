import hmac
import secrets
from collections import deque
from time import monotonic
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from daily_brew.api.routes import chat as chat_routes
from daily_brew.api.routes import internal_support as support
from daily_brew.api.schemas.chat import ChatRequest, ChatResponse
from daily_brew.api.schemas.support import (
    OpenTicketsResponse,
    OrderSearchRequest,
    OrderSearchResponse,
    ReplyDraftRequest,
    ReplyDraftResponse,
    SupportFlagsResponse,
)
from daily_brew.api.services import BrewBuddyService
from daily_brew.support.service import SupportService

SESSION_SECONDS = 8 * 3600
COOKIE = "daily_brew_staff"


class BrowserAccess:
    def __init__(self, origin: str, chat_limit: int):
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
        self.sessions: dict[str, float] = {}
        self.chat_attempts: deque[float] = deque()
        self.login_attempts: deque[float] = deque()
        self.chat_limit = chat_limit

    def limit(self, attempts: deque[float], maximum: int) -> None:
        now = monotonic()
        while attempts and attempts[0] <= now - 60:
            attempts.popleft()
        if len(attempts) >= maximum:
            raise HTTPException(429, "Too many requests. Try again shortly.")
        attempts.append(now)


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


class LoginRequest(BaseModel):
    key: str = Field(min_length=1, max_length=512)


async def require_session(request: Request, access: Browser) -> None:
    token = request.cookies.get(COOKIE, "")
    expiry = access.sessions.get(token, 0)
    if expiry <= monotonic():
        access.sessions.pop(token, None)
        raise HTTPException(401, "Staff sign-in required")


@router.post("/chat", response_model=ChatResponse)
async def browser_chat(
    payload: ChatRequest,
    request: Request,
    access: Browser,
    service: Annotated[BrewBuddyService, Depends(chat_routes.get_chat_service)],
) -> ChatResponse:
    access.limit(access.chat_attempts, access.chat_limit)
    return await chat_routes.chat(payload, request, None, service)


@staff.post("/session", status_code=204)
async def login(
    payload: LoginRequest, request: Request, response: Response, access: Browser
) -> None:
    access.limit(access.login_attempts, 10)
    expected = request.app.state.support_settings.staff_api_key
    if not expected:
        raise HTTPException(503, "Staff sign-in is unavailable")
    if not hmac.compare_digest(payload.key.encode(), expected.encode()):
        raise HTTPException(401, "Invalid staff credential")
    now = monotonic()
    access.sessions = {
        token: expiry for token, expiry in access.sessions.items() if expiry > now
    }
    access.sessions.pop(request.cookies.get(COOKIE, ""), None)
    if len(access.sessions) >= 256:
        raise HTTPException(503, "Staff session capacity reached")
    token = secrets.token_urlsafe(32)
    access.sessions[token] = now + SESSION_SECONDS
    response.set_cookie(
        COOKIE,
        token,
        max_age=SESSION_SECONDS,
        httponly=True,
        secure=access.secure,
        samesite="strict",
        path="/api/v1/browser/staff",
    )


@staff.get("/session", status_code=204, dependencies=[Depends(require_session)])
async def session() -> None:
    pass


@staff.delete("/session", status_code=204)
async def logout(request: Request, response: Response, access: Browser) -> None:
    access.sessions.pop(request.cookies.get(COOKIE, ""), None)
    response.delete_cookie(
        COOKIE,
        path="/api/v1/browser/staff",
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
async def tickets(request: Request, service: Service) -> OpenTicketsResponse:
    return await support.list_open_tickets(request, None, service)


@private.get("/flags")
async def flags(request: Request, service: Service) -> SupportFlagsResponse:
    return await support.get_flags(request, None, service)


@private.put("/tickets/{ticket_id}/draft")
async def draft(
    ticket_id: str, payload: ReplyDraftRequest, request: Request, service: Service
) -> ReplyDraftResponse:
    return await support.save_reply_draft(ticket_id, payload, request, None, service)


staff.include_router(private)
router.include_router(staff)
