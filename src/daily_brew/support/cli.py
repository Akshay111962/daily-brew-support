from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from daily_brew.core.config import SupportSettings
from daily_brew.support.models import parse_utc_timestamp
from daily_brew.support.replies import build_suggested_reply
from daily_brew.support.repository import SupportRepository, TicketNotFoundError
from daily_brew.support.service import SupportService


def _format_table(headers: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))
    sep = "-+-".join("-" * w for w in widths)
    lines = [" | ".join(h.ljust(widths[i]) for i, h in enumerate(headers)), sep]
    for row in rows:
        lines.append(" | ".join(cell.ljust(widths[i]) for i, cell in enumerate(row)))
    return "\n".join(lines)


def _print_search(service: SupportService, query: str, limit: int, offset: int) -> int:
    try:
        res = service.search_orders(query, limit=limit, offset=offset)
    except ValueError as exc:
        print(f"Search error: {exc}", file=sys.stderr)
        return 1
    if res.total_orders == 0:
        print(f"No orders found for {res.query_type} query: {res.normalized_query}")
        return 0
    print(
        f"Customer: {res.customer_name} | Phone: {res.customer_phone} | "
        f"Total orders: {res.total_orders} | Query type: {res.query_type} | "
        f"Latency: {res.search_latency_ms:.3f} ms"
    )
    rows = [
        [
            o.order_id,
            o.created_at,
            o.status,
            o.courier or "-",
            o.awb or "-",
            o.shipped_at or "-",
            o.items,
            f"{o.total:.0f}",
        ]
        for o in res.orders
    ]
    print(
        _format_table(
            [
                "Order ID",
                "Created",
                "Status",
                "Courier",
                "AWB",
                "Shipped",
                "Items",
                "Total",
            ],
            rows,
        )
    )
    return 0


def _print_tickets(service: SupportService, limit: int, offset: int) -> int:
    total, views = service.list_open_tickets(limit=limit, offset=offset)
    print(f"Open tickets: {total} (showing {len(views)})")
    if not views:
        return 0
    rows = []
    for v in views:
        rows.append(
            [
                v.ticket.ticket_id,
                v.ticket.customer_phone,
                v.ticket.channel,
                v.latest_order.order_id if v.latest_order else "-",
                v.current_order_status or "none",
                str(v.open_ticket_count),
                "YES" if v.multiple_open_tickets else "no",
                "saved (unsent)" if v.saved_draft else "unsaved",
            ]
        )
    print(
        _format_table(
            [
                "Ticket",
                "Phone",
                "Channel",
                "Latest Order",
                "Status",
                "Open#",
                "Multi?",
                "Draft",
            ],
            rows,
        )
    )
    print("\nSuggested & saved drafts (never sent automatically):")
    for v in views:
        print(f"\n[{v.ticket.ticket_id}] Customer msg: {v.ticket.message}")
        print(f"  Suggested reply: {v.suggested_reply}")
        if v.saved_draft is not None:
            print(
                f"  Saved draft ({v.saved_draft.updated_at}, sent=false): "
                f"{v.saved_draft.draft_text}"
            )
    return 0


def _save_draft(service: SupportService, ticket_id: str, text: str) -> int:
    try:
        draft = service.save_reply_draft(ticket_id, text)
    except (TicketNotFoundError, ValueError) as exc:
        print(f"Draft error: {exc}", file=sys.stderr)
        return 1
    print(
        f"Saved draft for {draft.ticket_id} at {draft.updated_at} "
        f"(sent={draft.sent}):\n{draft.draft_text}"
    )
    return 0


def _print_flags(
    service: SupportService,
    as_of: datetime | None,
    limit: int,
    offset: int,
) -> int:
    d_total, delayed, m_total, multi, evaluated_at = service.get_flags(
        now=as_of, limit=limit, offset=offset
    )
    print(f"Evaluated at {evaluated_at.isoformat()}")
    print(f"\nDelayed shipments (>7 days, shipped_at present): {d_total}")
    if delayed:
        print(
            _format_table(
                ["Order ID", "Name", "Phone", "Shipped At", "Courier", "AWB", "Days"],
                [
                    [
                        f.order_id,
                        f.customer_name,
                        f.customer_phone,
                        f.shipped_at,
                        f.courier or "-",
                        f.awb or "-",
                        f"{f.days_since_shipment:.2f}",
                    ]
                    for f in delayed
                ],
            )
        )
    print(f"\nCustomers with multiple open tickets (>1): {m_total}")
    if multi:
        print(
            _format_table(
                ["Phone", "Customer Name", "Open Count", "Ticket IDs"],
                [
                    [
                        m.customer_phone,
                        m.customer_name or "-",
                        str(m.open_ticket_count),
                        ", ".join(m.ticket_ids),
                    ]
                    for m in multi
                ],
            )
        )
    return 0


def _interactive_loop(service: SupportService, as_of: datetime | None) -> int:
    menu = (
        "\nDaily Brew Internal Support CLI\n"
        "1. Search orders (phone / order ID / AWB)\n"
        "2. List open tickets & suggested replies\n"
        "3. Edit & save reply draft\n"
        "4. View delayed shipments & multi-ticket flags\n"
        "5. Exit"
    )
    while True:
        print(menu)
        try:
            choice = input("Select option [1-5]: ").strip()
        except EOFError:
            return 0
        if choice == "1":
            q = input("Enter phone, order ID (e.g. DB10231), or AWB: ")
            _print_search(service, q, limit=20, offset=0)
        elif choice == "2":
            _print_tickets(service, limit=20, offset=0)
        elif choice == "3":
            tid = input("Ticket ID (e.g. T501): ")
            ticket = service.repository.get_ticket(tid)
            if ticket is None:
                print(f"Ticket {tid} not found.", file=sys.stderr)
                continue
            search_res = service.search_orders(ticket.customer_phone, limit=1, offset=0)
            latest_order = search_res.orders[0] if search_res.orders else None
            suggested = build_suggested_reply(ticket, latest_order)
            print(f"Current suggested reply: {suggested}")
            text = input("Enter edited reply draft (leave blank to cancel): ").strip()
            if text:
                _save_draft(service, ticket.ticket_id, text)
        elif choice == "4":
            _print_flags(service, as_of=as_of, limit=50, offset=0)
        elif choice == "5":
            return 0
        else:
            print("Invalid option. Choose 1-5.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Daily Brew internal customer support & order tracking CLI."
    )
    parser.add_argument("--db", type=Path, help="Path to SQLite support database")
    parser.add_argument("--as-of", type=str, help="Override UTC reference timestamp")
    sub = parser.add_subparsers(dest="command")

    p_search = sub.add_parser("search", help="Search orders by phone, order ID, or AWB")
    p_search.add_argument("--query", required=True, help="Phone, order ID, or AWB")
    p_search.add_argument("--limit", type=int, default=20)
    p_search.add_argument("--offset", type=int, default=0)

    p_tickets = sub.add_parser(
        "tickets", help="List open tickets and suggested replies"
    )
    p_tickets.add_argument("--limit", type=int, default=50)
    p_tickets.add_argument("--offset", type=int, default=0)

    p_draft = sub.add_parser("draft", help="Edit and save a reply draft")
    p_draft.add_argument("--ticket-id", required=True)
    p_draft.add_argument("--text", required=True)

    p_flags = sub.add_parser(
        "flags", help="View delayed shipments and multi-ticket flags"
    )
    p_flags.add_argument("--as-of", dest="sub_as_of", type=str)
    p_flags.add_argument("--limit", type=int, default=50)
    p_flags.add_argument("--offset", type=int, default=0)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    settings = SupportSettings.load()
    args = build_parser().parse_args(argv)
    db_path = args.db or settings.db_path
    raw_as_of = getattr(args, "sub_as_of", None) or args.as_of
    as_of = parse_utc_timestamp(raw_as_of) if raw_as_of else None

    repo = SupportRepository(db_path)
    repo.initialize()
    service = SupportService(repo)

    if args.command == "search":
        return _print_search(service, args.query, args.limit, args.offset)
    if args.command == "tickets":
        return _print_tickets(service, args.limit, args.offset)
    if args.command == "draft":
        return _save_draft(service, args.ticket_id, args.text)
    if args.command == "flags":
        return _print_flags(service, as_of, args.limit, args.offset)
    return _interactive_loop(service, as_of)


if __name__ == "__main__":
    raise SystemExit(main())
