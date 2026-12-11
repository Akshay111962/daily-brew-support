from __future__ import annotations

import csv
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from daily_brew.support.import_data import ImportValidationError, import_support_csv
from daily_brew.support.models import VALID_ORDER_STATUSES, VALID_TICKET_STATUSES
from daily_brew.support.repository import SupportRepository
from scripts.generate_support_data import (
    ORDERS_HEADER,
    SEED_ORDERS,
    SEED_TICKETS,
    TICKETS_HEADER,
    generate_synthetic_rows,
    write_support_csvs,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_committed_csvs_preserve_seed_rows_and_constraints():
    orders_path = REPO_ROOT / "data" / "orders.csv"
    tickets_path = REPO_ROOT / "data" / "tickets.csv"

    with orders_path.open("r", encoding="utf-8", newline="") as handle:
        order_rows = list(csv.reader(handle))
    with tickets_path.open("r", encoding="utf-8", newline="") as handle:
        ticket_rows = list(csv.reader(handle))

    assert order_rows[0] == ORDERS_HEADER
    assert ticket_rows[0] == TICKETS_HEADER

    orders_body = order_rows[1:]
    tickets_body = ticket_rows[1:]
    assert len(orders_body) == 1000
    assert len(tickets_body) == 120

    assert orders_body[:4] == SEED_ORDERS
    assert tickets_body[:2] == SEED_TICKETS

    order_ids = [r[0] for r in orders_body]
    awbs = [r[7] for r in orders_body if r[7]]
    ticket_ids = [r[0] for r in tickets_body]
    assert len(set(order_ids)) == len(orders_body)
    assert len(set(awbs)) == len(awbs)
    assert len(set(ticket_ids)) == len(tickets_body)

    assert all(r[5] in VALID_ORDER_STATUSES for r in orders_body)
    assert all(r[5] in VALID_TICKET_STATUSES for r in tickets_body)


def test_synthetic_generation_is_reproducible_and_no_silent_overwrite(tmp_path):
    orders_a, tickets_a = generate_synthetic_rows(total_orders=50, total_tickets=20)
    orders_b, tickets_b = generate_synthetic_rows(total_orders=50, total_tickets=20)
    assert orders_a == orders_b
    assert tickets_a == tickets_b

    o_path = tmp_path / "orders.csv"
    t_path = tmp_path / "tickets.csv"
    write_support_csvs(o_path, t_path, total_orders=50, total_tickets=20)
    with pytest.raises(FileExistsError):
        write_support_csvs(o_path, t_path, total_orders=50, total_tickets=20)


def test_csv_import_idempotency_and_updates(tmp_path):
    o_path = tmp_path / "orders.csv"
    t_path = tmp_path / "tickets.csv"
    db_path = tmp_path / "support.sqlite3"
    write_support_csvs(o_path, t_path, total_orders=30, total_tickets=15)

    first = import_support_csv(db_path, o_path, t_path)
    assert first.orders_inserted == 30
    assert first.orders_updated == 0
    assert first.orders_skipped == 0
    assert first.tickets_inserted == 15

    second = import_support_csv(db_path, o_path, t_path)
    assert second.orders_inserted == 0
    assert second.orders_updated == 0
    assert second.orders_skipped == 30
    assert second.tickets_inserted == 0
    assert second.tickets_skipped == 15

    # Modify one row and verify update counts cleanly
    content = o_path.read_text(encoding="utf-8").replace(
        "DB10233,9876500011,Asha R,2026-11-25T09:05:00,,packed,,,560034",
        "DB10233,9876500011,Asha R,2026-11-25T09:05:00,2026-11-26T09:00:00,"
        "shipped,Delhivery,DL889999,560034",
    )
    o_path.write_text(content, encoding="utf-8")
    third = import_support_csv(db_path, o_path, t_path)
    assert third.orders_updated == 1
    assert third.orders_skipped == 29

    repo = SupportRepository(db_path)
    assert repo.count_records() == (30, 15)


@pytest.mark.parametrize(
    ("bad_order_row", "expected_reason_fragment"),
    [
        (
            [
                "DB10235",
                "9876500044",
                "Bad Status",
                "2026-11-25T10:00:00",
                "",
                "cancelled",
                "",
                "",
                "560034",
                "Coffee",
                "500",
            ],
            "Invalid order status",
        ),
        (
            [
                "DB10235",
                "9876500044",
                "Bad Total",
                "2026-11-25T10:00:00",
                "",
                "packed",
                "",
                "",
                "560034",
                "Coffee",
                "-10",
            ],
            "non-negative",
        ),
        (
            [
                "DB10235",
                "9876500044",
                "Packed With Ship",
                "2026-11-25T10:00:00",
                "2026-11-26T10:00:00",
                "packed",
                "",
                "",
                "560034",
                "Coffee",
                "500",
            ],
            "packed order cannot have shipped_at",
        ),
        (
            [
                "DB10231",
                "9876500044",
                "Dup Order",
                "2026-11-25T10:00:00",
                "",
                "packed",
                "",
                "",
                "560034",
                "Coffee",
                "500",
            ],
            "Duplicate order_id",
        ),
        (
            [
                "DB10235",
                "9876500044",
                "Dup AWB",
                "2026-11-25T10:00:00",
                "2026-11-26T10:00:00",
                "shipped",
                "Delhivery",
                "DL883201",
                "560034",
                "Coffee",
                "500",
            ],
            "Duplicate AWB",
        ),
    ],
)
def test_invalid_csv_rows_rejected_without_partial_commit(
    tmp_path, bad_order_row, expected_reason_fragment
):
    o_path = tmp_path / "orders.csv"
    t_path = tmp_path / "tickets.csv"
    db_path = tmp_path / "support.sqlite3"

    with o_path.open("w", encoding="utf-8", newline="") as handle:
        w = csv.writer(handle)
        w.writerow(ORDERS_HEADER)
        w.writerows(SEED_ORDERS)
        w.writerow(bad_order_row)
    with t_path.open("w", encoding="utf-8", newline="") as handle:
        w = csv.writer(handle)
        w.writerow(TICKETS_HEADER)
        w.writerows(SEED_TICKETS)

    with pytest.raises(ImportValidationError) as exc_info:
        import_support_csv(db_path, o_path, t_path)

    assert exc_info.value.summary.orders_rejected == 1
    assert expected_reason_fragment in exc_info.value.summary.errors[0].reason
    assert not db_path.exists()


def test_invalid_csv_headers_rejected(tmp_path):
    o_path = tmp_path / "orders.csv"
    t_path = tmp_path / "tickets.csv"
    db_path = tmp_path / "support.sqlite3"
    o_path.write_text("bad_col,other_col\n1,2\n", encoding="utf-8")
    t_path.write_text(",".join(TICKETS_HEADER) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid orders CSV headers"):
        import_support_csv(db_path, o_path, t_path)


def test_sqlite_wal_and_indexes_initialized(tmp_path):
    o_path = tmp_path / "orders.csv"
    t_path = tmp_path / "tickets.csv"
    db_path = tmp_path / "support.sqlite3"
    write_support_csvs(o_path, t_path, total_orders=20, total_tickets=10)
    import_support_csv(db_path, o_path, t_path)

    with closing(sqlite3.connect(db_path)) as conn:
        mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        assert str(mode).lower() == "wal"

    repo = SupportRepository(db_path)
    plans = repo.explain_query_plans("9876500011", "DB10231", "DL883201")
    assert all("TEMP B-TREE FOR ORDER BY" not in " ".join(p) for p in plans.values())
    assert "INDEX" in " ".join(plans["phone_orders"])
    assert "INDEX" in " ".join(plans["order_id_lookup"])
    assert "INDEX" in " ".join(plans["awb_lookup"])
