from __future__ import annotations

import argparse
import csv
import math
import sys
from contextlib import closing
from pathlib import Path
from typing import cast

from daily_brew.core.config import SupportSettings
from daily_brew.support.models import (
    VALID_ORDER_STATUSES,
    VALID_TICKET_STATUSES,
    ImportErrorDetail,
    ImportSummary,
    OrderRecord,
    OrderStatus,
    TicketRecord,
    TicketStatus,
    clean_optional_str,
    format_utc_timestamp,
    parse_utc_timestamp,
)
from daily_brew.support.repository import (
    SupportRepository,
    validate_shipped_at_consistency,
)

REQUIRED_ORDER_COLUMNS = (
    "order_id",
    "customer_phone",
    "customer_name",
    "created_at",
    "status",
    "courier",
    "awb",
    "pincode",
    "items",
    "total",
)
OPTIONAL_ORDER_COLUMNS = ("shipped_at",)
ALLOWED_ORDER_COLUMNS = frozenset(REQUIRED_ORDER_COLUMNS + OPTIONAL_ORDER_COLUMNS)

REQUIRED_TICKET_COLUMNS = (
    "ticket_id",
    "customer_phone",
    "created_at",
    "channel",
    "message",
    "status",
)
ALLOWED_TICKET_COLUMNS = frozenset(REQUIRED_TICKET_COLUMNS)


class ImportValidationError(ValueError):
    """Raised when CSV import encounters invalid headers or rejected rows."""

    def __init__(self, summary: ImportSummary, message: str | None = None) -> None:
        self.summary = summary
        super().__init__(
            message
            or (
                f"CSV import failed with {summary.orders_rejected} rejected order(s) "
                f"and {summary.tickets_rejected} rejected ticket(s)."
            )
        )


def _normalize_phone(raw: str | None) -> str:
    cleaned = (raw or "").strip().replace(" ", "").replace("-", "")
    if cleaned.startswith("+91") and len(cleaned) == 13 and cleaned[3:].isdigit():
        return cleaned[3:]
    if len(cleaned) == 10 and cleaned.isdigit():
        return cleaned
    raise ValueError("customer_phone must be a 10-digit number")


def _parse_orders_csv(
    orders_csv: Path,
) -> tuple[list[OrderRecord], list[ImportErrorDetail]]:
    if not orders_csv.is_file():
        raise FileNotFoundError(f"Orders CSV not found: {orders_csv}")

    records: list[OrderRecord] = []
    errors: list[ImportErrorDetail] = []
    seen_ids: set[str] = set()
    seen_awbs: set[str] = set()

    with orders_csv.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError("Orders CSV is empty or missing a header row")
        field_set = set(reader.fieldnames)
        missing = [c for c in REQUIRED_ORDER_COLUMNS if c not in field_set]
        unknown = [c for c in reader.fieldnames if c not in ALLOWED_ORDER_COLUMNS]
        if missing or unknown:
            raise ValueError(
                f"Invalid orders CSV headers: missing={missing}, unknown={unknown}"
            )

        for row_num, raw_row in enumerate(reader, start=2):
            order_id = (raw_row.get("order_id") or "").strip().upper()
            ident = order_id or f"row-{row_num}"
            try:
                if None in raw_row:
                    raise ValueError("Extra unmapped CSV column(s) on row")
                if not order_id:
                    raise ValueError("order_id is required")
                if order_id in seen_ids:
                    raise ValueError(f"Duplicate order_id in CSV: {order_id}")

                phone = _normalize_phone(raw_row.get("customer_phone"))
                customer_name = (raw_row.get("customer_name") or "").strip()
                if not customer_name:
                    raise ValueError("customer_name is required")

                created_at = format_utc_timestamp(
                    parse_utc_timestamp(raw_row.get("created_at") or "")
                )
                status_raw = (raw_row.get("status") or "").strip().lower()
                if status_raw not in VALID_ORDER_STATUSES:
                    raise ValueError(f"Invalid order status: {status_raw!r}")

                shipped_raw = clean_optional_str(raw_row.get("shipped_at"))
                shipped_at = validate_shipped_at_consistency(
                    status_raw, shipped_raw, created_at
                )

                courier = clean_optional_str(raw_row.get("courier"))
                awb = clean_optional_str(raw_row.get("awb"))
                if awb is not None:
                    awb = awb.upper()
                    if awb in seen_awbs:
                        raise ValueError(f"Duplicate AWB in CSV: {awb}")

                pincode = (raw_row.get("pincode") or "").strip()
                if not pincode.isdigit() or len(pincode) not in {5, 6}:
                    raise ValueError("pincode must be a 5- or 6-digit code")

                items = (raw_row.get("items") or "").strip()
                if not items:
                    raise ValueError("items is required")

                total_raw = (raw_row.get("total") or "").strip()
                total = float(total_raw)
                if not math.isfinite(total) or total < 0:
                    raise ValueError("total must be a non-negative number")

                seen_ids.add(order_id)
                if awb is not None:
                    seen_awbs.add(awb)

                records.append(
                    OrderRecord(
                        order_id=order_id,
                        customer_phone=phone,
                        customer_name=customer_name,
                        created_at=created_at,
                        shipped_at=shipped_at,
                        status=cast(OrderStatus, status_raw),
                        courier=courier,
                        awb=awb,
                        pincode=pincode,
                        items=items,
                        total=total,
                    )
                )
            except (ValueError, KeyError) as exc:
                errors.append(
                    ImportErrorDetail(
                        source=orders_csv.name,
                        row_number=row_num,
                        identifier=ident,
                        reason=str(exc),
                    )
                )
    return records, errors


def _parse_tickets_csv(
    tickets_csv: Path,
) -> tuple[list[TicketRecord], list[ImportErrorDetail]]:
    if not tickets_csv.is_file():
        raise FileNotFoundError(f"Tickets CSV not found: {tickets_csv}")

    records: list[TicketRecord] = []
    errors: list[ImportErrorDetail] = []
    seen_ids: set[str] = set()

    with tickets_csv.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError("Tickets CSV is empty or missing a header row")
        field_set = set(reader.fieldnames)
        missing = [c for c in REQUIRED_TICKET_COLUMNS if c not in field_set]
        unknown = [c for c in reader.fieldnames if c not in ALLOWED_TICKET_COLUMNS]
        if missing or unknown:
            raise ValueError(
                f"Invalid tickets CSV headers: missing={missing}, unknown={unknown}"
            )

        for row_num, raw_row in enumerate(reader, start=2):
            ticket_id = (raw_row.get("ticket_id") or "").strip().upper()
            ident = ticket_id or f"row-{row_num}"
            try:
                if None in raw_row:
                    raise ValueError("Extra unmapped CSV column(s) on row")
                if not ticket_id:
                    raise ValueError("ticket_id is required")
                if ticket_id in seen_ids:
                    raise ValueError(f"Duplicate ticket_id in CSV: {ticket_id}")

                phone = _normalize_phone(raw_row.get("customer_phone"))
                created_at = format_utc_timestamp(
                    parse_utc_timestamp(raw_row.get("created_at") or "")
                )
                channel = (raw_row.get("channel") or "").strip().lower()
                if not channel:
                    raise ValueError("channel is required")

                message = (raw_row.get("message") or "").strip()
                if not message:
                    raise ValueError("message is required")

                status_raw = (raw_row.get("status") or "").strip().lower()
                if status_raw not in VALID_TICKET_STATUSES:
                    raise ValueError(f"Invalid ticket status: {status_raw!r}")

                seen_ids.add(ticket_id)
                records.append(
                    TicketRecord(
                        ticket_id=ticket_id,
                        customer_phone=phone,
                        created_at=created_at,
                        channel=channel,
                        message=message,
                        status=cast(TicketStatus, status_raw),
                    )
                )
            except (ValueError, KeyError) as exc:
                errors.append(
                    ImportErrorDetail(
                        source=tickets_csv.name,
                        row_number=row_num,
                        identifier=ident,
                        reason=str(exc),
                    )
                )
    return records, errors


def import_support_csv(
    db_path: Path,
    orders_csv: Path,
    tickets_csv: Path,
    *,
    fail_on_invalid: bool = True,
    preserve_existing: bool = False,
) -> ImportSummary:
    """Validate and idempotently import orders and tickets into SQLite in one txn."""
    order_records, order_errors = _parse_orders_csv(orders_csv)
    ticket_records, ticket_errors = _parse_tickets_csv(tickets_csv)
    all_errors = [*order_errors, *ticket_errors]

    if all_errors and fail_on_invalid:
        raise ImportValidationError(
            ImportSummary(
                orders_rejected=len(order_errors),
                tickets_rejected=len(ticket_errors),
                errors=all_errors,
            )
        )

    repo = SupportRepository(db_path)
    repo.initialize()

    orders_inserted = 0
    orders_updated = 0
    orders_skipped = 0
    tickets_inserted = 0
    tickets_updated = 0
    tickets_skipped = 0

    with closing(repo._connect()) as conn:
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            existing_orders = {
                row["order_id"]: row
                for row in conn.execute("SELECT * FROM orders").fetchall()
            }
            for order in order_records:
                prev = existing_orders.get(order.order_id)
                params = (
                    order.order_id,
                    order.customer_phone,
                    order.customer_name,
                    order.created_at,
                    order.shipped_at,
                    order.status,
                    order.courier,
                    order.awb,
                    order.pincode,
                    order.items,
                    order.total,
                )
                if prev is None:
                    conn.execute(
                        "INSERT INTO orders (order_id, customer_phone, customer_name, "
                        "created_at, shipped_at, status, courier, awb, pincode, "
                        "items, total) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        params,
                    )
                    orders_inserted += 1
                else:
                    unchanged = (
                        prev["customer_phone"] == order.customer_phone
                        and prev["customer_name"] == order.customer_name
                        and prev["created_at"] == order.created_at
                        and prev["shipped_at"] == order.shipped_at
                        and prev["status"] == order.status
                        and prev["courier"] == order.courier
                        and prev["awb"] == order.awb
                        and prev["pincode"] == order.pincode
                        and prev["items"] == order.items
                        and float(prev["total"]) == order.total
                    )
                    if unchanged or preserve_existing:
                        orders_skipped += 1
                    else:
                        conn.execute(
                            "UPDATE orders SET customer_phone = ?, customer_name = ?, "
                            "created_at = ?, shipped_at = ?, status = ?, courier = ?, "
                            "awb = ?, pincode = ?, items = ?, total = ? "
                            "WHERE order_id = ?",
                            (
                                order.customer_phone,
                                order.customer_name,
                                order.created_at,
                                order.shipped_at,
                                order.status,
                                order.courier,
                                order.awb,
                                order.pincode,
                                order.items,
                                order.total,
                                order.order_id,
                            ),
                        )
                        orders_updated += 1

            existing_tickets = {
                row["ticket_id"]: row
                for row in conn.execute("SELECT * FROM tickets").fetchall()
            }
            for ticket in ticket_records:
                prev_t = existing_tickets.get(ticket.ticket_id)
                if prev_t is None:
                    conn.execute(
                        "INSERT INTO tickets (ticket_id, customer_phone, created_at, "
                        "channel, message, status) VALUES (?, ?, ?, ?, ?, ?)",
                        (
                            ticket.ticket_id,
                            ticket.customer_phone,
                            ticket.created_at,
                            ticket.channel,
                            ticket.message,
                            ticket.status,
                        ),
                    )
                    tickets_inserted += 1
                else:
                    unchanged_t = (
                        prev_t["customer_phone"] == ticket.customer_phone
                        and prev_t["created_at"] == ticket.created_at
                        and prev_t["channel"] == ticket.channel
                        and prev_t["message"] == ticket.message
                        and prev_t["status"] == ticket.status
                    )
                    if unchanged_t or preserve_existing:
                        tickets_skipped += 1
                    else:
                        conn.execute(
                            "UPDATE tickets SET customer_phone = ?, created_at = ?, "
                            "channel = ?, message = ?, status = ? WHERE ticket_id = ?",
                            (
                                ticket.customer_phone,
                                ticket.created_at,
                                ticket.channel,
                                ticket.message,
                                ticket.status,
                                ticket.ticket_id,
                            ),
                        )
                        tickets_updated += 1

    return ImportSummary(
        orders_inserted=orders_inserted,
        orders_updated=orders_updated,
        orders_skipped=orders_skipped,
        orders_rejected=len(order_errors),
        tickets_inserted=tickets_inserted,
        tickets_updated=tickets_updated,
        tickets_skipped=tickets_skipped,
        tickets_rejected=len(ticket_errors),
        errors=all_errors,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate and import orders.csv and tickets.csv into SQLite."
    )
    parser.add_argument("--orders", type=Path, help="Path to orders CSV file")
    parser.add_argument("--tickets", type=Path, help="Path to tickets CSV file")
    parser.add_argument("--db", type=Path, help="Path to SQLite database file")
    return parser


def main(argv: list[str] | None = None) -> int:
    settings = SupportSettings.load()
    args = build_parser().parse_args(argv)
    orders_csv = args.orders or settings.orders_csv_path
    tickets_csv = args.tickets or settings.tickets_csv_path
    db_path = args.db or settings.db_path
    try:
        summary = import_support_csv(db_path, orders_csv, tickets_csv)
    except ImportValidationError as exc:
        print(
            f"Import failed: orders_rejected={exc.summary.orders_rejected} "
            f"tickets_rejected={exc.summary.tickets_rejected}",
            file=sys.stderr,
        )
        for err in exc.summary.errors[:20]:
            print(
                f"  - {err.source} row {err.row_number} "
                f"({err.identifier}): {err.reason}",
                file=sys.stderr,
            )
        return 1
    except (OSError, ValueError) as exc:
        print(f"Import failed: {exc}", file=sys.stderr)
        return 1

    print(
        f"Imported into {db_path}: "
        f"orders(inserted={summary.orders_inserted}, updated={summary.orders_updated}, "
        f"skipped={summary.orders_skipped}, rejected={summary.orders_rejected}) "
        f"tickets(inserted={summary.tickets_inserted}, "
        f"updated={summary.tickets_updated}, skipped={summary.tickets_skipped}, "
        f"rejected={summary.tickets_rejected})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
