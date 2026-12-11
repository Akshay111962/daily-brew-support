from __future__ import annotations

from datetime import UTC, datetime, timedelta

from daily_brew.support.models import (
    DelayedShipmentFlag,
    OrderRecord,
    format_utc_timestamp,
    parse_utc_timestamp,
)

DELAYED_SHIPMENT_THRESHOLD = timedelta(days=7)


def evaluate_delayed_shipment(
    order: OrderRecord,
    now: datetime,
) -> DelayedShipmentFlag | None:
    """Return a DelayedShipmentFlag iff shipped > 7 days ago and shipped_at exists."""
    if order.status != "shipped" or not order.shipped_at:
        return None
    now_utc = now.replace(tzinfo=UTC) if now.tzinfo is None else now.astimezone(UTC)
    shipped_dt = parse_utc_timestamp(order.shipped_at)
    elapsed = now_utc - shipped_dt
    if elapsed <= DELAYED_SHIPMENT_THRESHOLD:
        return None
    days_since = round(elapsed.total_seconds() / 86400.0, 2)
    return DelayedShipmentFlag(
        order_id=order.order_id,
        customer_name=order.customer_name,
        customer_phone=order.customer_phone,
        shipped_at=format_utc_timestamp(shipped_dt),
        courier=order.courier,
        awb=order.awb,
        days_since_shipment=days_since,
        delayed=True,
    )
