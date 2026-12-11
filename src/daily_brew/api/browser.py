import hmac
import secrets
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field

from daily_brew.api.access_store import ABSOLUTE, AccessStore
from daily_brew.api.quotas import require_quota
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

COOKIE = "daily_brew_staff"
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


class LoginRequest(BaseModel):
    key: str = Field(min_length=1, max_length=512)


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


@router.post("/chat", response_model=ChatResponse)
async def browser_chat(
    payload: ChatRequest,
    request: Request,
    access: Browser,
    service: Annotated[BrewBuddyService, Depends(chat_routes.get_chat_service)],
) -> ChatResponse:
    await require_quota(request, "chat", access.chat_limit)
    return await chat_routes.chat(payload, request, None, service)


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
