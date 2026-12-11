from __future__ import annotations

from daily_brew.support.models import OrderRecord, TicketRecord


def build_suggested_reply(
    ticket: TicketRecord,
    latest_order: OrderRecord | None,
) -> str:
    """Generate a deterministic, grounded reply draft from order status."""
    _ = ticket
    if latest_order is None:
        return (
            "Hello! We reviewed your message, but we do not see a matching order "
            "linked to this ticket yet. Please share your order number so our "
            "support team can investigate further."
        )

    order_id = latest_order.order_id
    status = latest_order.status

    if status == "packed":
        return (
            f"Hello! Our records show your order {order_id} is currently marked as "
            "packed and is awaiting dispatch. We cannot confirm an exact dispatch "
            "date yet, and our support team is happy to check on any updates."
        )

    if status == "shipped":
        courier = latest_order.courier or "not listed"
        awb = latest_order.awb or "not listed"
        return (
            f"Hello! Our records show your order {order_id} is currently marked as "
            f"shipped (Courier: {courier}, AWB: {awb}). We do not have a confirmed "
            "delivery ETA listed in this system; please let our support team know "
            "if you would like us to check with the courier."
        )

    if status == "delivered":
        return (
            f"Hello! Our records currently show your order {order_id} as delivered. "
            "If you have not received the package, please let us know so our "
            "support team can investigate this with the delivery partner."
        )

    if status == "returned":
        return (
            f"Hello! Our records show your order {order_id} is marked as returned. "
            "Our support team will review your case and share the available next "
            "steps with you once reviewed."
        )

    raise ValueError(f"Unsupported order status for suggested reply: {status}")
