from __future__ import annotations

import hmac
from dataclasses import asdict
from datetime import datetime
from typing import Annotated

from anyio import to_thread
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Security
from fastapi.security import APIKeyHeader

from daily_brew.api.quotas import require_quota
from daily_brew.api.schemas.support import (
    DelayedShipmentResponse,
    MultipleOpenTicketsResponse,
    OpenTicketItemResponse,
    OpenTicketsResponse,
    OrderItemResponse,
    OrderSearchRequest,
    OrderSearchResponse,
    ReplyDraftRequest,
    ReplyDraftResponse,
    SupportFlagsResponse,
    TicketResponse,
)
from daily_brew.core.config import SupportSettings
from daily_brew.support.repository import TicketNotFoundError
from daily_brew.support.service import SupportService

router = APIRouter(prefix="/api/v1/internal", tags=["internal-support"])

_support_key_header = APIKeyHeader(
    name="X-Support-API-Key",
    scheme_name="SupportStaffAPIKey",
    description="Dedicated API key for authorized Daily Brew internal support staff.",
    auto_error=False,
)


async def require_staff_access(
    request: Request,
    supplied_key: Annotated[str | None, Security(_support_key_header)],
) -> None:
    await require_quota(
        request, "staff-api", request.app.state.api_settings.staff_limit
    )
    support_settings: SupportSettings | None = getattr(
        request.app.state, "support_settings", None
    )
    if support_settings is None or support_settings.staff_api_key is None:
        raise HTTPException(
            status_code=503,
            detail="Internal support authentication is not configured",
        )
    if not supplied_key or not hmac.compare_digest(
        supplied_key.encode(), support_settings.staff_api_key.encode()
    ):
        request.state.security_event = "authentication_failure"
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing support staff API key",
            headers={"WWW-Authenticate": "ApiKey"},
        )


def get_support_service(request: Request) -> SupportService:
    service: SupportService | None = getattr(request.app.state, "support_service", None)
    if service is None:
        raise HTTPException(
            status_code=503,
            detail="Internal support service is currently unavailable",
        )
    return service


@router.post("/orders/search", response_model=OrderSearchResponse)
async def search_orders(
    payload: OrderSearchRequest,
    request: Request,
    _: Annotated[None, Depends(require_staff_access)],
    service: Annotated[SupportService, Depends(get_support_service)],
) -> OrderSearchResponse:
    logger = request.app.state.logger
    try:
        result = await to_thread.run_sync(
            lambda: service.search_orders(
                payload.query, limit=payload.limit, offset=payload.offset
            )
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    # Never log full phone numbers or personal customer data.
    logger.info(
        "Internal order search: query_type=%s total_orders=%s",
        result.query_type,
        result.total_orders,
    )
    return OrderSearchResponse(
        query_type=result.query_type,
        normalized_query=result.normalized_query,
        customer_phone=result.customer_phone,
        customer_name=result.customer_name,
        total_orders=result.total_orders,
        limit=result.limit,
        offset=result.offset,
        orders=[OrderItemResponse(**asdict(order)) for order in result.orders],
        search_latency_ms=result.search_latency_ms,
    )


@router.get("/tickets/open", response_model=OpenTicketsResponse)
async def list_open_tickets(
    request: Request,
    _: Annotated[None, Depends(require_staff_access)],
    service: Annotated[SupportService, Depends(get_support_service)],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> OpenTicketsResponse:
    logger = request.app.state.logger
    total, views = await to_thread.run_sync(
        lambda: service.list_open_tickets(limit=limit, offset=offset)
    )
    logger.info("Internal open tickets listed: total=%s returned=%s", total, len(views))
    return OpenTicketsResponse(
        total_open_tickets=total,
        limit=limit,
        offset=offset,
        tickets=[
            OpenTicketItemResponse(
                ticket=TicketResponse(**asdict(v.ticket)),
                latest_order=(
                    OrderItemResponse(**asdict(v.latest_order))
                    if v.latest_order is not None
                    else None
                ),
                current_order_status=v.current_order_status,
                suggested_reply=v.suggested_reply,
                saved_draft=(
                    ReplyDraftResponse(**asdict(v.saved_draft))
                    if v.saved_draft is not None
                    else None
                ),
                open_ticket_count=v.open_ticket_count,
                multiple_open_tickets=v.multiple_open_tickets,
                sent=False,
            )
            for v in views
        ],
    )


@router.get("/flags", response_model=SupportFlagsResponse)
async def get_flags(
    request: Request,
    _: Annotated[None, Depends(require_staff_access)],
    service: Annotated[SupportService, Depends(get_support_service)],
    as_of: Annotated[datetime | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SupportFlagsResponse:
    logger = request.app.state.logger
    d_total, delayed, m_total, multi, evaluated_at = await to_thread.run_sync(
        lambda: service.get_flags(now=as_of, limit=limit, offset=offset)
    )
    logger.info(
        "Internal support flags computed: delayed=%s multi_open=%s",
        d_total,
        m_total,
    )
    return SupportFlagsResponse(
        evaluated_at=evaluated_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        delayed_shipment_count=d_total,
        delayed_shipments=[DelayedShipmentResponse(**asdict(d)) for d in delayed],
        multiple_open_ticket_customer_count=m_total,
        multiple_open_ticket_customers=[
            MultipleOpenTicketsResponse(**asdict(m)) for m in multi
        ],
    )


@router.put("/tickets/{ticket_id}/draft", response_model=ReplyDraftResponse)
async def save_reply_draft(
    ticket_id: str,
    payload: ReplyDraftRequest,
    request: Request,
    _: Annotated[None, Depends(require_staff_access)],
    service: Annotated[SupportService, Depends(get_support_service)],
) -> ReplyDraftResponse:
    logger = request.app.state.logger
    try:
        draft = await to_thread.run_sync(
            lambda: service.save_reply_draft(ticket_id, payload.draft_text)
        )
    except TicketNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Ticket not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    logger.info("Internal reply draft saved")
    return ReplyDraftResponse(**asdict(draft))
