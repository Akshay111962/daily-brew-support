from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class OrderSearchRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    query: str = Field(min_length=1, max_length=64)
    limit: int = Field(default=20, ge=1, le=200)
    offset: int = Field(default=0, ge=0)


class OrderItemResponse(BaseModel):
    order_id: str
    customer_phone: str
    customer_name: str
    created_at: str
    shipped_at: str | None
    status: Literal["packed", "shipped", "delivered", "returned"]
    courier: str | None
    awb: str | None
    pincode: str
    items: str
    total: float


class OrderSearchResponse(BaseModel):
    query_type: Literal["phone", "order_id", "awb"]
    normalized_query: str
    customer_phone: str | None
    customer_name: str | None
    total_orders: int
    limit: int
    offset: int
    orders: list[OrderItemResponse]
    search_latency_ms: float


class TicketResponse(BaseModel):
    ticket_id: str
    customer_phone: str
    created_at: str
    channel: str
    message: str
    status: Literal["open", "closed"]


class ReplyDraftRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    draft_text: str = Field(min_length=1, max_length=2000)


class ReplyDraftResponse(BaseModel):
    ticket_id: str
    draft_text: str
    created_at: str
    updated_at: str
    sent: Literal[False] = False


class OpenTicketItemResponse(BaseModel):
    ticket: TicketResponse
    latest_order: OrderItemResponse | None
    current_order_status: Literal["packed", "shipped", "delivered", "returned"] | None
    suggested_reply: str
    saved_draft: ReplyDraftResponse | None
    open_ticket_count: int
    multiple_open_tickets: bool
    sent: Literal[False] = False


class OpenTicketsResponse(BaseModel):
    total_open_tickets: int
    limit: int
    offset: int
    tickets: list[OpenTicketItemResponse]


class DelayedShipmentResponse(BaseModel):
    order_id: str
    customer_name: str
    customer_phone: str
    shipped_at: str
    courier: str | None
    awb: str | None
    days_since_shipment: float
    delayed: Literal[True] = True


class MultipleOpenTicketsResponse(BaseModel):
    customer_phone: str
    customer_name: str | None
    open_ticket_count: int
    ticket_ids: list[str]
    multiple_open_tickets: Literal[True] = True


class SupportFlagsResponse(BaseModel):
    evaluated_at: str
    delayed_shipment_count: int
    delayed_shipments: list[DelayedShipmentResponse]
    multiple_open_ticket_customer_count: int
    multiple_open_ticket_customers: list[MultipleOpenTicketsResponse]
