from __future__ import annotations

from datetime import UTC, datetime

from daily_brew.support.models import (
    DelayedShipmentFlag,
    MultipleOpenTicketsFlag,
    OpenTicketView,
    ReplyDraftRecord,
    SearchOrdersResult,
)
from daily_brew.support.replies import build_suggested_reply
from daily_brew.support.repository import SupportRepository


class SupportService:
    """Internal support workflows built over the SQLite SupportRepository."""

    def __init__(self, repository: SupportRepository) -> None:
        self.repository = repository

    def search_orders(
        self,
        query: str,
        *,
        limit: int = 20,
        offset: int = 0,
    ) -> SearchOrdersResult:
        return self.repository.search_orders(query, limit=limit, offset=offset)

    def list_open_tickets(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[int, list[OpenTicketView]]:
        total = self.repository.count_open_tickets()
        rows = self.repository.list_open_tickets(limit=limit, offset=offset)
        views: list[OpenTicketView] = []
        for ticket, latest_order, saved_draft, open_count in rows:
            suggested = build_suggested_reply(ticket, latest_order)
            views.append(
                OpenTicketView(
                    ticket=ticket,
                    latest_order=latest_order,
                    current_order_status=(
                        latest_order.status if latest_order is not None else None
                    ),
                    suggested_reply=suggested,
                    saved_draft=saved_draft,
                    open_ticket_count=open_count,
                    multiple_open_tickets=open_count > 1,
                    sent=False,
                )
            )
        return total, views

    def save_reply_draft(
        self,
        ticket_id: str,
        draft_text: str,
        *,
        now: datetime | None = None,
    ) -> ReplyDraftRecord:
        return self.repository.save_reply_draft(ticket_id, draft_text, now=now)

    def get_delayed_shipments(
        self,
        *,
        now: datetime | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[int, list[DelayedShipmentFlag]]:
        effective_now = now or datetime.now(UTC)
        return self.repository.get_delayed_shipments(
            effective_now, limit=limit, offset=offset
        )

    def get_multiple_open_ticket_customers(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[int, list[MultipleOpenTicketsFlag]]:
        return self.repository.get_multiple_open_ticket_customers(
            limit=limit, offset=offset
        )

    def get_flags(
        self,
        *,
        now: datetime | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[
        int, list[DelayedShipmentFlag], int, list[MultipleOpenTicketsFlag], datetime
    ]:
        effective_now = (
            (now.replace(tzinfo=UTC) if now.tzinfo is None else now.astimezone(UTC))
            if now is not None
            else datetime.now(UTC)
        )
        delayed_total, delayed = self.repository.get_delayed_shipments(
            effective_now, limit=limit, offset=offset
        )
        multi_total, multi = self.repository.get_multiple_open_ticket_customers(
            limit=limit, offset=offset
        )
        return delayed_total, delayed, multi_total, multi, effective_now
