from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal

OrderStatus = Literal["packed", "shipped", "delivered", "returned"]
TicketStatus = Literal["open", "closed"]
QueryType = Literal["phone", "order_id", "awb"]

VALID_ORDER_STATUSES: frozenset[str] = frozenset(
    {"packed", "shipped", "delivered", "returned"}
)
VALID_TICKET_STATUSES: frozenset[str] = frozenset({"open", "closed"})


def parse_utc_timestamp(value: str) -> datetime:
    """Parse an ISO-8601 timestamp into a timezone-aware UTC datetime."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Timestamp cannot be empty")
    normalized = f"{cleaned[:-1]}+00:00" if cleaned.endswith(("Z", "z")) else cleaned
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def format_utc_timestamp(dt: datetime) -> str:
    """Format a datetime as canonical UTC ISO-8601 (YYYY-MM-DDTHH:MM:SSZ)."""
    utc_dt = dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)
    return utc_dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def clean_optional_str(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


@dataclass(frozen=True)
class OrderRecord:
    order_id: str
    customer_phone: str
    customer_name: str
    created_at: str
    shipped_at: str | None
    status: OrderStatus
    courier: str | None
    awb: str | None
    pincode: str
    items: str
    total: float


@dataclass(frozen=True)
class TicketRecord:
    ticket_id: str
    customer_phone: str
    created_at: str
    channel: str
    message: str
    status: TicketStatus


@dataclass(frozen=True)
class ReplyDraftRecord:
    ticket_id: str
    draft_text: str
    created_at: str
    updated_at: str
    sent: Literal[False] = False


@dataclass(frozen=True)
class SearchOrdersResult:
    query: str
    query_type: QueryType
    normalized_query: str
    customer_phone: str | None
    customer_name: str | None
    total_orders: int
    limit: int
    offset: int
    orders: list[OrderRecord]
    search_latency_ms: float


@dataclass(frozen=True)
class OpenTicketView:
    ticket: TicketRecord
    latest_order: OrderRecord | None
    current_order_status: OrderStatus | None
    suggested_reply: str
    saved_draft: ReplyDraftRecord | None
    open_ticket_count: int
    multiple_open_tickets: bool
    sent: Literal[False] = False


@dataclass(frozen=True)
class DelayedShipmentFlag:
    order_id: str
    customer_name: str
    customer_phone: str
    shipped_at: str
    courier: str | None
    awb: str | None
    days_since_shipment: float
    delayed: Literal[True] = True


@dataclass(frozen=True)
class MultipleOpenTicketsFlag:
    customer_phone: str
    customer_name: str | None
    open_ticket_count: int
    ticket_ids: list[str]
    multiple_open_tickets: Literal[True] = True


@dataclass(frozen=True)
class ImportErrorDetail:
    source: str
    row_number: int
    identifier: str
    reason: str


@dataclass(frozen=True)
class ImportSummary:
    orders_inserted: int = 0
    orders_updated: int = 0
    orders_skipped: int = 0
    orders_rejected: int = 0
    tickets_inserted: int = 0
    tickets_updated: int = 0
    tickets_skipped: int = 0
    tickets_rejected: int = 0
    errors: list[ImportErrorDetail] = field(default_factory=list)
