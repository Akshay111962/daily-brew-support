from __future__ import annotations

import csv
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from daily_brew.support import cli
from daily_brew.support.import_data import import_support_csv
from daily_brew.support.models import OrderRecord, TicketRecord
from daily_brew.support.replies import build_suggested_reply
from daily_brew.support.repository import SupportRepository, TicketNotFoundError
from daily_brew.support.service import SupportService
from scripts.generate_support_data import ORDERS_HEADER, TICKETS_HEADER


def _build_fixture_db(tmp_path: Path) -> tuple[SupportRepository, SupportService]:
    o_path = tmp_path / "orders.csv"
    t_path = tmp_path / "tickets.csv"
    db_path = tmp_path / "support.sqlite3"

    orders = [
        [
            "DB10231",
            "9876500011",
            "Asha R",
            "2026-11-20T10:12:00",
            "",
            "shipped",
            "Delhivery",
            "DL883201",
            "560034",
            "Cold Brew 6-pack x1",
            "540",
        ],
        [
            "DB10232",
            "9876500022",
            "Rohit K",
            "2026-11-21T14:40:00",
            "2026-11-22T10:00:00",
            "delivered",
            "BlueDart",
            "BD772110",
            "400050",
            "Beans 250g x2",
            "798",
        ],
        [
            "DB10233",
            "9876500011",
            "Asha R",
            "2026-11-25T09:05:00",
            "",
            "packed",
            "",
            "",
            "560034",
            "Instant Coffee x3",
            "747",
        ],
        [
            "DB10234",
            "9876500033",
            "Meera S",
            "2026-11-18T18:22:00",
            "2026-11-19T12:00:00",
            "returned",
            "Delhivery",
            "DL883355",
            "110017",
            "Cold Brew 6-pack x1",
            "540",
        ],
        # Same timestamp tie-break check for customer 9000100099
        [
            "DB10240",
            "9000100099",
            "Test Tie",
            "2026-11-25T10:00:00",
            "2026-11-26T10:00:00",
            "shipped",
            "Delhivery",
            "DL900240",
            "560001",
            "Beans 250g x1",
            "399",
        ],
        [
            "DB10241",
            "9000100099",
            "Test Tie",
            "2026-11-25T10:00:00",
            "2026-11-26T10:00:00",
            "shipped",
            "BlueDart",
            "BD900241",
            "560001",
            "Cold Brew 6-pack x1",
            "540",
        ],
        # Boundary test shipped order: shipped_at = 2026-11-20T12:00:00Z
        [
            "DB10242",
            "9000100100",
            "Shipped Seven",
            "2026-11-19T12:00:00",
            "2026-11-20T12:00:00",
            "shipped",
            "Xpressbees",
            "XP900242",
            "400001",
            "Instant Coffee x1",
            "249",
        ],
    ]
    tickets = [
        [
            "T501",
            "9876500011",
            "2026-11-26T11:00:00",
            "whatsapp",
            "where is my order??",
            "open",
        ],
        [
            "T502",
            "9876500033",
            "2026-11-26T12:30:00",
            "email",
            "I never got my coffee, refund please",
            "open",
        ],
        [
            "T503",
            "9876500011",
            "2026-11-27T11:00:00",
            "chat",
            "Still waiting on my coffee update",
            "open",
        ],
        [
            "T504",
            "9000999999",
            "2026-11-27T15:00:00",
            "email",
            "Order missing",
            "open",
        ],
        [
            "T505",
            "9876500022",
            "2026-11-25T09:00:00",
            "email",
            "Closed ticket should not appear",
            "closed",
        ],
    ]
    with o_path.open("w", encoding="utf-8", newline="") as handle:
        w = csv.writer(handle)
        w.writerow(ORDERS_HEADER)
        w.writerows(orders)
    with t_path.open("w", encoding="utf-8", newline="") as handle:
        w = csv.writer(handle)
        w.writerow(TICKETS_HEADER)
        w.writerows(tickets)

    import_support_csv(db_path, o_path, t_path)
    repo = SupportRepository(db_path)
    return repo, SupportService(repo)


def test_search_orders_by_phone_order_id_awb_and_pagination(tmp_path):
    _, svc = _build_fixture_db(tmp_path)

    by_phone = svc.search_orders("+91 98765-00011")
    assert by_phone.query_type == "phone"
    assert by_phone.customer_phone == "9876500011"
    assert by_phone.customer_name == "Asha R"
    assert by_phone.total_orders == 2
    assert [o.order_id for o in by_phone.orders] == ["DB10233", "DB10231"]

    by_order = svc.search_orders("db10231")
    assert by_order.query_type == "order_id"
    assert [o.order_id for o in by_order.orders] == ["DB10233", "DB10231"]

    by_awb = svc.search_orders("dl883201")
    assert by_awb.query_type == "awb"
    assert [o.order_id for o in by_awb.orders] == ["DB10233", "DB10231"]

    # Deterministic tie-breaker (order_id DESC) and pagination
    page1 = svc.search_orders("9000100099", limit=1, offset=0)
    page2 = svc.search_orders("9000100099", limit=1, offset=1)
    assert page1.total_orders == 2
    assert [o.order_id for o in page1.orders] == ["DB10241"]
    assert [o.order_id for o in page2.orders] == ["DB10240"]


def test_search_rejects_partial_phone_unknown_and_sqli(tmp_path):
    _, svc = _build_fixture_db(tmp_path)

    # Partial phone must NOT fuzzily match Asha R
    partial = svc.search_orders("98765")
    assert partial.query_type == "phone"
    assert partial.total_orders == 0
    assert partial.orders == []

    missing = svc.search_orders("DB99999")
    assert missing.total_orders == 0
    assert missing.orders == []

    with pytest.raises(ValueError, match="Invalid characters"):
        svc.search_orders("' OR '1'='1")

    with pytest.raises(ValueError, match="Invalid characters"):
        svc.search_orders("9876500011; DROP TABLE orders;--")


def test_open_tickets_latest_order_multi_flag_and_drafts(tmp_path):
    _, svc = _build_fixture_db(tmp_path)
    total, views = svc.list_open_tickets()

    assert total == 4
    # Newest first: T504, T503, T502, T501 (T505 is closed and excluded)
    assert [v.ticket.ticket_id for v in views] == ["T504", "T503", "T502", "T501"]

    by_id = {v.ticket.ticket_id: v for v in views}
    assert by_id["T501"].latest_order is not None
    assert by_id["T501"].latest_order.order_id == "DB10233"
    assert by_id["T501"].current_order_status == "packed"
    assert by_id["T501"].open_ticket_count == 2
    assert by_id["T501"].multiple_open_tickets is True
    assert by_id["T501"].sent is False

    assert by_id["T502"].current_order_status == "returned"
    assert by_id["T502"].multiple_open_tickets is False

    assert by_id["T504"].latest_order is None
    assert "order number" in by_id["T504"].suggested_reply.lower()

    saved = svc.save_reply_draft(
        "T501",
        "Hi Asha, order DB10233 is packed cleanly.",
        now=datetime(2026, 11, 27, 12, 0, 0, tzinfo=UTC),
    )
    assert saved.sent is False
    updated = svc.save_reply_draft(
        "T501",
        "Hi Asha, updated draft for DB10233.",
        now=datetime(2026, 11, 27, 13, 0, 0, tzinfo=UTC),
    )
    assert updated.updated_at == "2026-11-27T13:00:00Z"

    _, refreshed = svc.list_open_tickets()
    t501_refreshed = next(v for v in refreshed if v.ticket.ticket_id == "T501")
    assert t501_refreshed.saved_draft is not None
    assert (
        t501_refreshed.saved_draft.draft_text == "Hi Asha, updated draft for DB10233."
    )
    assert t501_refreshed.saved_draft.sent is False

    with pytest.raises(TicketNotFoundError):
        svc.save_reply_draft("T999", "missing ticket")


@pytest.mark.parametrize(
    ("status", "expected_phrase", "forbidden_phrases"),
    [
        ("packed", "packed", ("guaranteed delivery", "http", "refunded")),
        ("shipped", "Delhivery", ("http", "arriving tomorrow", "tracking url")),
        ("delivered", "delivered", ("will refund", "sent a replacement")),
        ("returned", "returned", ("refunded", "replacement sent")),
    ],
)
def test_suggested_reply_templates_grounded_by_status(
    status, expected_phrase, forbidden_phrases
):
    ticket = TicketRecord(
        ticket_id="T1",
        customer_phone="9876500011",
        created_at="2026-11-26T11:00:00Z",
        channel="whatsapp",
        message="update?",
        status="open",
    )
    order = OrderRecord(
        order_id="DB999",
        customer_phone="9876500011",
        customer_name="Test",
        created_at="2026-11-20T10:00:00Z",
        shipped_at="2026-11-21T10:00:00Z" if status != "packed" else None,
        status=status,
        courier="Delhivery" if status != "packed" else None,
        awb="DL999" if status != "packed" else None,
        pincode="560034",
        items="Cold Brew",
        total=540.0,
    )
    reply = build_suggested_reply(ticket, order)
    assert expected_phrase in reply
    for bad in forbidden_phrases:
        assert bad not in reply.lower()


def test_delayed_shipment_seven_day_boundaries_and_exclusions(tmp_path):
    _, svc = _build_fixture_db(tmp_path)
    shipped_base = datetime(2026, 11, 20, 12, 0, 0, tzinfo=UTC)

    # Less than 7 days -> none delayed
    _, d_lt = svc.get_delayed_shipments(now=shipped_base + timedelta(days=6, hours=23))
    assert d_lt == []

    # Exactly 7 days -> NOT delayed (> 7 days required)
    _, d_exact = svc.get_delayed_shipments(now=shipped_base + timedelta(days=7))
    assert d_exact == []

    # 7 days + 1 second -> ONLY DB10242 delayed;
    # DB10231 (missing shipped_at), DB10232 (delivered), DB10234 (returned) excluded
    total_delayed, d_plus1 = svc.get_delayed_shipments(
        now=shipped_base + timedelta(days=7, seconds=1)
    )
    assert total_delayed == 1
    assert [f.order_id for f in d_plus1] == ["DB10242"]
    assert d_plus1[0].delayed is True
    assert d_plus1[0].awb == "XP900242"

    # Also 15 days later: DB10240/DB10241 delayed too, still never DB10231/232/234
    _, d_later = svc.get_delayed_shipments(now=shipped_base + timedelta(days=15))
    ids_later = {f.order_id for f in d_later}
    assert ids_later == {"DB10240", "DB10241", "DB10242"}
    for offset, expected in enumerate(d_later):
        total, page = svc.get_delayed_shipments(
            now=shipped_base + timedelta(days=15), limit=1, offset=offset
        )
        assert total == 3
        assert [flag.order_id for flag in page] == [expected.order_id]

    # Multiple open ticket flag count
    multi_total, multi = svc.get_multiple_open_ticket_customers()
    assert multi_total == 1
    assert multi[0].customer_phone == "9876500011"
    assert multi[0].open_ticket_count == 2
    assert multi[0].ticket_ids == ["T503", "T501"]


def test_support_cli_end_to_end(tmp_path, capsys):
    repo, _ = _build_fixture_db(tmp_path)
    db_str = str(repo.db_path)

    assert cli.main(["--db", db_str, "search", "--query", "9876500011"]) == 0
    assert "DB10233" in capsys.readouterr().out

    assert cli.main(["--db", db_str, "tickets", "--limit", "5"]) == 0
    assert "T501" in capsys.readouterr().out

    assert (
        cli.main(
            [
                "--db",
                db_str,
                "draft",
                "--ticket-id",
                "T501",
                "--text",
                "CLI saved draft",
            ]
        )
        == 0
    )
    assert "sent=False" in capsys.readouterr().out

    assert (
        cli.main(
            [
                "--db",
                db_str,
                "flags",
                "--as-of",
                "2026-11-27T12:00:01Z",
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "DB10242" in out
    assert "9876500011" in out
