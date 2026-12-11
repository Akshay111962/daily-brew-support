from __future__ import annotations

import re
import sqlite3
from collections.abc import Sequence
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import perf_counter

from daily_brew.support.flags import (
    DELAYED_SHIPMENT_THRESHOLD,
    evaluate_delayed_shipment,
)
from daily_brew.support.models import (
    DelayedShipmentFlag,
    MultipleOpenTicketsFlag,
    OrderRecord,
    OrderStatus,
    QueryType,
    ReplyDraftRecord,
    SearchOrdersResult,
    TicketRecord,
    TicketStatus,
    format_utc_timestamp,
    parse_utc_timestamp,
)

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    customer_phone TEXT NOT NULL,
    customer_name TEXT NOT NULL,
    created_at TEXT NOT NULL,
    shipped_at TEXT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('packed', 'shipped', 'delivered', 'returned')
    ),
    courier TEXT NULL,
    awb TEXT NULL,
    pincode TEXT NOT NULL,
    items TEXT NOT NULL,
    total REAL NOT NULL CHECK (total >= 0)
);

CREATE TABLE IF NOT EXISTS tickets (
    ticket_id TEXT PRIMARY KEY,
    customer_phone TEXT NOT NULL,
    created_at TEXT NOT NULL,
    channel TEXT NOT NULL,
    message TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('open', 'closed'))
);

CREATE TABLE IF NOT EXISTS reply_drafts (
    ticket_id TEXT PRIMARY KEY REFERENCES tickets(ticket_id) ON DELETE CASCADE,
    draft_text TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_orders_awb
    ON orders(awb)
    WHERE awb IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_orders_customer_created
    ON orders(customer_phone, created_at DESC, order_id DESC);

CREATE INDEX IF NOT EXISTS idx_orders_status_shipped
    ON orders(status, shipped_at);

CREATE INDEX IF NOT EXISTS idx_tickets_customer_status_created
    ON tickets(customer_phone, status, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_tickets_status_created
    ON tickets(status, created_at DESC, ticket_id DESC);
"""

_PHONE_STRIP_RE = re.compile(r"[\s\-()]+")
_ORDER_ID_RE = re.compile(r"^DB\d+$", flags=re.IGNORECASE)
_ALNUM_CODE_RE = re.compile(r"^[A-Za-z0-9_-]{3,40}$")
_SAFE_DIGITS_RE = re.compile(r"^\d+$")


class TicketNotFoundError(LookupError):
    """Raised when attempting to attach a reply draft to a missing ticket."""


def normalize_search_query(raw_query: str) -> tuple[QueryType, str]:
    """Validate and classify exact search input into phone, order_id, or awb."""
    stripped = raw_query.strip()
    if not stripped:
        raise ValueError("Search query cannot be empty")
    if len(stripped) > 64:
        raise ValueError("Search query must be 64 characters or fewer")

    compact = _PHONE_STRIP_RE.sub("", stripped)
    if compact.startswith("+91") and len(compact) == 13 and compact[3:].isdigit():
        return "phone", compact[3:]
    if _SAFE_DIGITS_RE.match(compact):
        # Numeric inputs are treated as phones; non-10-digit values yield no match
        # so partial phone fragments never trigger fuzzy matching.
        return "phone", compact
    if _ORDER_ID_RE.match(compact):
        return "order_id", compact.upper()
    if _ALNUM_CODE_RE.match(compact):
        return "awb", compact.upper()
    raise ValueError("Invalid characters in search query")


def _row_to_order(row: sqlite3.Row) -> OrderRecord:
    status_val: OrderStatus = row["status"]
    return OrderRecord(
        order_id=row["order_id"],
        customer_phone=row["customer_phone"],
        customer_name=row["customer_name"],
        created_at=row["created_at"],
        shipped_at=row["shipped_at"],
        status=status_val,
        courier=row["courier"],
        awb=row["awb"],
        pincode=row["pincode"],
        items=row["items"],
        total=float(row["total"]),
    )


def _row_to_ticket(row: sqlite3.Row) -> TicketRecord:
    status_val: TicketStatus = row["status"]
    return TicketRecord(
        ticket_id=row["ticket_id"],
        customer_phone=row["customer_phone"],
        created_at=row["created_at"],
        channel=row["channel"],
        message=row["message"],
        status=status_val,
    )


class SupportRepository:
    """Thread-safe SQLite repository opening short-lived connections per operation."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA busy_timeout = 5000;")
        return conn

    def initialize(self, *, wal_mode: bool = True) -> None:
        if str(self.db_path) != ":memory:":
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as conn:
            if wal_mode and str(self.db_path) != ":memory:":
                conn.execute("PRAGMA journal_mode = WAL;")
            with conn:
                conn.executescript(SCHEMA_SQL)

    def check_schema(self) -> None:
        uri = self.db_path.resolve().as_uri() + "?mode=rw"
        with closing(sqlite3.connect(uri, uri=True, timeout=1)) as conn:
            conn.execute("SELECT 1 FROM orders LIMIT 1").fetchone()
            conn.execute("SELECT 1 FROM tickets LIMIT 1").fetchone()

    def search_orders(
        self,
        raw_query: str,
        *,
        limit: int = 20,
        offset: int = 0,
    ) -> SearchOrdersResult:
        if limit < 1 or limit > 200:
            raise ValueError("limit must be between 1 and 200")
        if offset < 0:
            raise ValueError("offset cannot be negative")

        query_type, normalized = normalize_search_query(raw_query)
        start = perf_counter()

        if query_type == "phone" and len(normalized) != 10:
            return SearchOrdersResult(
                query=raw_query,
                query_type="phone",
                normalized_query=normalized,
                customer_phone=None,
                customer_name=None,
                total_orders=0,
                limit=limit,
                offset=offset,
                orders=[],
                search_latency_ms=(perf_counter() - start) * 1000,
            )

        with closing(self._connect()) as conn:
            customer_phone: str | None = None
            if query_type == "phone":
                customer_phone = normalized
            elif query_type == "order_id":
                row = conn.execute(
                    "SELECT customer_phone FROM orders WHERE order_id = ?",
                    (normalized,),
                ).fetchone()
                if row is not None:
                    customer_phone = row["customer_phone"]
            else:
                row = conn.execute(
                    "SELECT customer_phone FROM orders WHERE awb = ?",
                    (normalized,),
                ).fetchone()
                if row is not None:
                    customer_phone = row["customer_phone"]

            if customer_phone is None:
                return SearchOrdersResult(
                    query=raw_query,
                    query_type=query_type,
                    normalized_query=normalized,
                    customer_phone=None,
                    customer_name=None,
                    total_orders=0,
                    limit=limit,
                    offset=offset,
                    orders=[],
                    search_latency_ms=(perf_counter() - start) * 1000,
                )

            count_row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM orders WHERE customer_phone = ?",
                (customer_phone,),
            ).fetchone()
            total_orders = int(count_row["cnt"]) if count_row is not None else 0
            if total_orders == 0:
                return SearchOrdersResult(
                    query=raw_query,
                    query_type=query_type,
                    normalized_query=normalized,
                    customer_phone=None,
                    customer_name=None,
                    total_orders=0,
                    limit=limit,
                    offset=offset,
                    orders=[],
                    search_latency_ms=(perf_counter() - start) * 1000,
                )

            name_row = conn.execute(
                "SELECT customer_name FROM orders WHERE customer_phone = ? "
                "ORDER BY created_at DESC, order_id DESC LIMIT 1",
                (customer_phone,),
            ).fetchone()
            customer_name = name_row["customer_name"] if name_row is not None else None

            rows = conn.execute(
                "SELECT order_id, customer_phone, customer_name, created_at, "
                "shipped_at, status, courier, awb, pincode, items, total "
                "FROM orders WHERE customer_phone = ? "
                "ORDER BY created_at DESC, order_id DESC LIMIT ? OFFSET ?",
                (customer_phone, limit, offset),
            ).fetchall()

        orders = [_row_to_order(row) for row in rows]
        return SearchOrdersResult(
            query=raw_query,
            query_type=query_type,
            normalized_query=normalized,
            customer_phone=customer_phone,
            customer_name=customer_name,
            total_orders=total_orders,
            limit=limit,
            offset=offset,
            orders=orders,
            search_latency_ms=(perf_counter() - start) * 1000,
        )

    def count_open_tickets(self) -> int:
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM tickets WHERE status = 'open'"
            ).fetchone()
        return int(row["cnt"]) if row is not None else 0

    def list_open_tickets(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> list[
        tuple[
            TicketRecord,
            OrderRecord | None,
            ReplyDraftRecord | None,
            int,
        ]
    ]:
        if limit < 1 or limit > 200:
            raise ValueError("limit must be between 1 and 200")
        if offset < 0:
            raise ValueError("offset cannot be negative")

        with closing(self._connect()) as conn:
            ticket_rows = conn.execute(
                "SELECT ticket_id, customer_phone, created_at, channel, message, "
                "status FROM tickets WHERE status = 'open' "
                "ORDER BY created_at DESC, ticket_id DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
            if not ticket_rows:
                return []

            tickets = [_row_to_ticket(row) for row in ticket_rows]
            phones = tuple(dict.fromkeys(t.customer_phone for t in tickets))
            ticket_ids = tuple(t.ticket_id for t in tickets)

            phone_placeholders = ",".join("?" for _ in phones)
            count_rows = conn.execute(
                "SELECT customer_phone, COUNT(*) AS open_count "
                "FROM tickets WHERE status = 'open' "
                f"AND customer_phone IN ({phone_placeholders}) "
                "GROUP BY customer_phone",
                phones,
            ).fetchall()
            open_counts = {
                row["customer_phone"]: int(row["open_count"]) for row in count_rows
            }

            latest_orders: dict[str, OrderRecord] = {}
            for phone in phones:
                order_row = conn.execute(
                    "SELECT order_id, customer_phone, customer_name, created_at, "
                    "shipped_at, status, courier, awb, pincode, items, total "
                    "FROM orders WHERE customer_phone = ? "
                    "ORDER BY created_at DESC, order_id DESC LIMIT 1",
                    (phone,),
                ).fetchone()
                if order_row is not None:
                    latest_orders[phone] = _row_to_order(order_row)

            id_placeholders = ",".join("?" for _ in ticket_ids)
            draft_rows = conn.execute(
                "SELECT ticket_id, draft_text, created_at, updated_at "
                f"FROM reply_drafts WHERE ticket_id IN ({id_placeholders})",
                ticket_ids,
            ).fetchall()
            drafts = {
                row["ticket_id"]: ReplyDraftRecord(
                    ticket_id=row["ticket_id"],
                    draft_text=row["draft_text"],
                    created_at=row["created_at"],
                    updated_at=row["updated_at"],
                    sent=False,
                )
                for row in draft_rows
            }

        return [
            (
                ticket,
                latest_orders.get(ticket.customer_phone),
                drafts.get(ticket.ticket_id),
                open_counts.get(ticket.customer_phone, 1),
            )
            for ticket in tickets
        ]

    def get_ticket(self, ticket_id: str) -> TicketRecord | None:
        cleaned = ticket_id.strip().upper()
        if not cleaned:
            return None
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT ticket_id, customer_phone, created_at, channel, message, "
                "status FROM tickets WHERE ticket_id = ?",
                (cleaned,),
            ).fetchone()
        return _row_to_ticket(row) if row is not None else None

    def save_reply_draft(
        self,
        ticket_id: str,
        draft_text: str,
        *,
        now: datetime | None = None,
    ) -> ReplyDraftRecord:
        cleaned_id = ticket_id.strip().upper()
        cleaned_text = draft_text.strip()
        if not cleaned_id:
            raise ValueError("ticket_id cannot be empty")
        if not cleaned_text:
            raise ValueError("draft_text cannot be empty")
        timestamp = format_utc_timestamp(now or datetime.now(UTC))

        with closing(self._connect()) as conn:
            with conn:
                ticket_row = conn.execute(
                    "SELECT ticket_id FROM tickets WHERE ticket_id = ?",
                    (cleaned_id,),
                ).fetchone()
                if ticket_row is None:
                    raise TicketNotFoundError(f"Ticket {cleaned_id} was not found")

                conn.execute(
                    "INSERT INTO reply_drafts (ticket_id, draft_text, created_at, "
                    "updated_at) VALUES (?, ?, ?, ?) "
                    "ON CONFLICT(ticket_id) DO UPDATE SET "
                    "draft_text = excluded.draft_text, "
                    "updated_at = excluded.updated_at",
                    (cleaned_id, cleaned_text, timestamp, timestamp),
                )
                saved = conn.execute(
                    "SELECT ticket_id, draft_text, created_at, updated_at "
                    "FROM reply_drafts WHERE ticket_id = ?",
                    (cleaned_id,),
                ).fetchone()

        assert saved is not None
        return ReplyDraftRecord(
            ticket_id=saved["ticket_id"],
            draft_text=saved["draft_text"],
            created_at=saved["created_at"],
            updated_at=saved["updated_at"],
            sent=False,
        )

    def get_delayed_shipments(
        self,
        now: datetime,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[int, list[DelayedShipmentFlag]]:
        if limit < 1 or limit > 200:
            raise ValueError("limit must be between 1 and 200")
        if offset < 0:
            raise ValueError("offset cannot be negative")

        now_utc = now.replace(tzinfo=UTC) if now.tzinfo is None else now.astimezone(UTC)
        cutoff = now_utc - DELAYED_SHIPMENT_THRESHOLD
        cutoff_iso = format_utc_timestamp(cutoff)
        comparison = "<=" if cutoff.microsecond else "<"
        predicate = (
            "FROM orders WHERE status = 'shipped' AND shipped_at IS NOT NULL "
            f"AND shipped_at {comparison} ?"
        )

        with closing(self._connect()) as conn:
            conn.execute("BEGIN")
            total = conn.execute(
                f"SELECT COUNT(*) {predicate}", (cutoff_iso,)
            ).fetchone()[0]
            rows = conn.execute(
                "SELECT order_id, customer_phone, customer_name, created_at, "
                "shipped_at, status, courier, awb, pincode, items, total "
                f"{predicate} ORDER BY shipped_at ASC, order_id ASC LIMIT ? OFFSET ?",
                (cutoff_iso, limit, offset),
            ).fetchall()

        delayed_all: list[DelayedShipmentFlag] = []
        for row in rows:
            flag = evaluate_delayed_shipment(_row_to_order(row), now_utc)
            if flag is not None:
                delayed_all.append(flag)
        return total, delayed_all

    def get_multiple_open_ticket_customers(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[int, list[MultipleOpenTicketsFlag]]:
        if limit < 1 or limit > 200:
            raise ValueError("limit must be between 1 and 200")
        if offset < 0:
            raise ValueError("offset cannot be negative")

        with closing(self._connect()) as conn:
            total_row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM ("
                "SELECT customer_phone FROM tickets WHERE status = 'open' "
                "GROUP BY customer_phone HAVING COUNT(*) > 1)"
            ).fetchone()
            total = int(total_row["cnt"]) if total_row is not None else 0
            if total == 0:
                return 0, []

            grouped_rows = conn.execute(
                "SELECT customer_phone, COUNT(*) AS open_count "
                "FROM tickets WHERE status = 'open' "
                "GROUP BY customer_phone HAVING COUNT(*) > 1 "
                "ORDER BY open_count DESC, customer_phone ASC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()

            results: list[MultipleOpenTicketsFlag] = []
            for group in grouped_rows:
                phone = group["customer_phone"]
                t_rows = conn.execute(
                    "SELECT ticket_id FROM tickets WHERE customer_phone = ? "
                    "AND status = 'open' ORDER BY created_at DESC, ticket_id DESC",
                    (phone,),
                ).fetchall()
                name_row = conn.execute(
                    "SELECT customer_name FROM orders WHERE customer_phone = ? "
                    "ORDER BY created_at DESC, order_id DESC LIMIT 1",
                    (phone,),
                ).fetchone()
                results.append(
                    MultipleOpenTicketsFlag(
                        customer_phone=phone,
                        customer_name=(
                            name_row["customer_name"] if name_row is not None else None
                        ),
                        open_ticket_count=int(group["open_count"]),
                        ticket_ids=[r["ticket_id"] for r in t_rows],
                        multiple_open_tickets=True,
                    )
                )

        return total, results

    def explain_query_plans(
        self,
        sample_phone: str,
        sample_order_id: str,
        sample_awb: str,
    ) -> dict[str, list[str]]:
        """Run EXPLAIN QUERY PLAN for key support queries."""
        queries: dict[str, tuple[str, Sequence[object]]] = {
            "phone_orders": (
                "SELECT order_id, created_at FROM orders WHERE customer_phone = ? "
                "ORDER BY created_at DESC, order_id DESC",
                (sample_phone,),
            ),
            "order_id_lookup": (
                "SELECT customer_phone FROM orders WHERE order_id = ?",
                (sample_order_id,),
            ),
            "awb_lookup": (
                "SELECT customer_phone FROM orders WHERE awb = ?",
                (sample_awb,),
            ),
            "delayed_shipments": (
                "SELECT order_id FROM orders WHERE status = 'shipped' "
                "AND shipped_at IS NOT NULL AND shipped_at <= ?",
                (format_utc_timestamp(datetime.now(UTC) - timedelta(days=7)),),
            ),
            "open_tickets": (
                "SELECT ticket_id FROM tickets WHERE status = 'open' "
                "ORDER BY created_at DESC, ticket_id DESC LIMIT 50 OFFSET 0",
                (),
            ),
        }
        plans: dict[str, list[str]] = {}
        with closing(self._connect()) as conn:
            for name, (sql, params) in queries.items():
                rows = conn.execute(f"EXPLAIN QUERY PLAN {sql}", params).fetchall()
                plans[name] = [str(row["detail"]) for row in rows]
        return plans

    def count_records(self) -> tuple[int, int]:
        with closing(self._connect()) as conn:
            o_cnt = int(
                conn.execute("SELECT COUNT(*) AS cnt FROM orders").fetchone()["cnt"]
            )
            t_cnt = int(
                conn.execute("SELECT COUNT(*) AS cnt FROM tickets").fetchone()["cnt"]
            )
        return o_cnt, t_cnt


def validate_shipped_at_consistency(
    status: str, shipped_at: str | None, created_at: str
) -> str | None:
    if shipped_at is None:
        return None
    shipped_dt = parse_utc_timestamp(shipped_at)
    created_dt = parse_utc_timestamp(created_at)
    if shipped_dt < created_dt:
        raise ValueError("shipped_at cannot precede created_at")
    if status == "packed":
        raise ValueError("packed order cannot have shipped_at")
    return format_utc_timestamp(shipped_dt)
