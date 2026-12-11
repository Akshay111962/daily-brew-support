from __future__ import annotations

import argparse
import csv
import random
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

ORDERS_HEADER = [
    "order_id",
    "customer_phone",
    "customer_name",
    "created_at",
    "shipped_at",
    "status",
    "courier",
    "awb",
    "pincode",
    "items",
    "total",
]

TICKETS_HEADER = [
    "ticket_id",
    "customer_phone",
    "created_at",
    "channel",
    "message",
    "status",
]

SEED_ORDERS: list[list[str]] = [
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
        "",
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
        "",
        "returned",
        "Delhivery",
        "DL883355",
        "110017",
        "Cold Brew 6-pack x1",
        "540",
    ],
]

SEED_TICKETS: list[list[str]] = [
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
]

_FIRST_NAMES = (
    "Aarav",
    "Ananya",
    "Arjun",
    "Bhavna",
    "Dev",
    "Diya",
    "Farhan",
    "Gauri",
    "Harsh",
    "Isha",
    "Kabir",
    "Kavya",
    "Manish",
    "Neha",
    "Nikhil",
    "Pooja",
    "Pranav",
    "Priya",
    "Rohan",
    "Riya",
    "Sameer",
    "Sanya",
    "Siddharth",
    "Tanvi",
    "Varun",
    "Vidya",
    "Yash",
    "Zoya",
)
_LAST_INITIALS = ("A", "B", "D", "G", "J", "K", "M", "N", "P", "R", "S", "T", "V")
_PINCODES = (
    "560034",
    "560001",
    "400050",
    "400001",
    "110017",
    "110001",
    "500081",
    "600034",
    "411004",
    "700019",
    "380015",
    "302001",
)
_CATALOG: tuple[tuple[str, int], ...] = (
    ("Cold Brew 6-pack", 540),
    ("Original Cold Brew 4-pack", 380),
    ("Beans 250g", 399),
    ("Instant Coffee", 249),
)
_COURIERS: tuple[tuple[str, str], ...] = (
    ("Delhivery", "DL"),
    ("BlueDart", "BD"),
    ("Xpressbees", "XP"),
    ("DTDC", "DT"),
)
_CHANNELS = ("whatsapp", "email", "chat", "phone")
_OPEN_MESSAGES = (
    "Where is my shipment? Tracking hasn't moved.",
    "Order still shows packed, when will it ship?",
    "Delivery partner marked delivered but package not received.",
    "Bottle leaked in transit, please review my case.",
    "Mera order abhi tak aaya nahi hai, please check.",
    "Need an update on my returned order.",
)
_CLOSED_MESSAGES = (
    "Thanks, received the coffee today!",
    "Asked about cold brew storage instructions.",
    "Confirmed delivery address before dispatch.",
    "Wanted invoice copy for recent beans order.",
)

DEFAULT_SEED = 20261212
REFERENCE_NOW_UTC = datetime(2026, 12, 12, 0, 0, 0, tzinfo=UTC)


def generate_synthetic_rows(
    *,
    total_orders: int = 1000,
    total_tickets: int = 120,
    seed: int = DEFAULT_SEED,
    reference_now: datetime = REFERENCE_NOW_UTC,
) -> tuple[list[list[str]], list[list[str]]]:
    """Generate deterministic synthetic orders and tickets preserving seed rows."""
    if total_orders < len(SEED_ORDERS):
        raise ValueError(f"total_orders must be at least {len(SEED_ORDERS)}")
    if total_tickets < len(SEED_TICKETS):
        raise ValueError(f"total_tickets must be at least {len(SEED_TICKETS)}")

    rng = random.Random(seed)
    orders: list[list[str]] = [list(row) for row in SEED_ORDERS]
    tickets: list[list[str]] = [list(row) for row in SEED_TICKETS]

    # Reserve synthetic test phone range 9000100001..9000199999
    # (disjoint from seed phones)
    num_customers = max(120, min(460, total_orders // 2))
    customers: list[tuple[str, str, str]] = []
    for idx in range(num_customers):
        phone = f"90001{idx + 1:05d}"
        name = f"{rng.choice(_FIRST_NAMES)} {rng.choice(_LAST_INITIALS)}"
        pincode = rng.choice(_PINCODES)
        customers.append((phone, name, pincode))

    status_choices = ("packed", "shipped", "delivered", "returned")
    status_weights = (0.18, 0.27, 0.45, 0.10)

    syn_order_count = total_orders - len(SEED_ORDERS)
    for idx in range(syn_order_count):
        order_num = 10235 + idx
        order_id = f"DB{order_num}"
        phone, name, pincode = customers[idx % num_customers]
        if idx >= num_customers:
            phone, name, pincode = rng.choice(customers)

        age_days = rng.randint(0, 45)
        age_hours = rng.randint(0, 23)
        age_minutes = rng.randint(0, 59)
        created_dt = reference_now - timedelta(
            days=age_days, hours=age_hours, minutes=age_minutes
        )

        # Ensure enough delayed-shipped orders (>7 days) and recent shipped orders
        if idx < 30:
            status = "shipped"
            shipped_dt = reference_now - timedelta(
                days=rng.randint(8, 22), hours=rng.randint(1, 20)
            )
            created_dt = shipped_dt - timedelta(days=1, hours=rng.randint(1, 12))
        elif idx < 50:
            status = "shipped"
            shipped_dt = reference_now - timedelta(
                days=rng.randint(1, 6), hours=rng.randint(1, 20)
            )
            created_dt = shipped_dt - timedelta(hours=rng.randint(4, 24))
        else:
            status = rng.choices(status_choices, weights=status_weights, k=1)[0]
            if status == "packed":
                shipped_dt = None
            else:
                ship_offset_hours = rng.randint(4, 36)
                candidate_ship = created_dt + timedelta(hours=ship_offset_hours)
                shipped_dt = min(candidate_ship, reference_now - timedelta(minutes=15))

        if status == "packed":
            courier = ""
            awb = ""
            shipped_str = ""
        else:
            courier_name, awb_prefix = rng.choice(_COURIERS)
            courier = courier_name
            awb = f"{awb_prefix}{900000 + order_num}"
            shipped_str = (
                shipped_dt.strftime("%Y-%m-%dT%H:%M:%S")
                if shipped_dt is not None
                else ""
            )

        item_name, unit_price = rng.choice(_CATALOG)
        qty = rng.randint(1, 3)
        items = f"{item_name} x{qty}"
        total = unit_price * qty

        orders.append(
            [
                order_id,
                phone,
                name,
                created_dt.strftime("%Y-%m-%dT%H:%M:%S"),
                shipped_str,
                status,
                courier,
                awb,
                pincode,
                items,
                str(total),
            ]
        )

    syn_ticket_count = total_tickets - len(SEED_TICKETS)
    multi_open_phones = [customers[i][0] for i in range(12)]
    # Synthetic customer with open ticket and no orders to cover no-order fallback
    no_order_phone = "9000999999"

    for t_idx in range(syn_ticket_count):
        ticket_id = f"T{503 + t_idx}"
        if t_idx < 28:
            # 2-3 open tickets for the first 12 synthetic customers
            phone = multi_open_phones[t_idx % len(multi_open_phones)]
            t_status = "open"
            msg = rng.choice(_OPEN_MESSAGES)
        elif t_idx == 28:
            phone = no_order_phone
            t_status = "open"
            msg = "Hi, I have not received my order update yet."
        elif t_idx < 60:
            phone = rng.choice(customers[12:])[0]
            t_status = "open"
            msg = rng.choice(_OPEN_MESSAGES)
        else:
            phone = rng.choice(customers)[0]
            t_status = "closed"
            msg = rng.choice(_CLOSED_MESSAGES)

        created_dt = reference_now - timedelta(
            days=rng.randint(0, 14),
            hours=rng.randint(0, 23),
            minutes=rng.randint(0, 59),
        )
        channel = rng.choice(_CHANNELS)
        tickets.append(
            [
                ticket_id,
                phone,
                created_dt.strftime("%Y-%m-%dT%H:%M:%S"),
                channel,
                msg,
                t_status,
            ]
        )

    return orders, tickets


def write_support_csvs(
    orders_csv: Path,
    tickets_csv: Path,
    *,
    total_orders: int = 1000,
    total_tickets: int = 120,
    seed: int = DEFAULT_SEED,
    force: bool = False,
) -> tuple[int, int]:
    """Write deterministic synthetic CSV files safely without silent overwrites."""
    if not force and (orders_csv.exists() or tickets_csv.exists()):
        raise FileExistsError(
            "Target CSV file already exists. Re-run with --force to regenerate."
        )

    orders_rows, tickets_rows = generate_synthetic_rows(
        total_orders=total_orders,
        total_tickets=total_tickets,
        seed=seed,
    )

    orders_csv.parent.mkdir(parents=True, exist_ok=True)
    tickets_csv.parent.mkdir(parents=True, exist_ok=True)

    with orders_csv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(ORDERS_HEADER)
        writer.writerows(orders_rows)

    with tickets_csv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(TICKETS_HEADER)
        writer.writerows(tickets_rows)

    return len(orders_rows), len(tickets_rows)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate deterministic synthetic Daily Brew orders & tickets CSVs."
    )
    parser.add_argument("--orders", type=Path, default=Path("data/orders.csv"))
    parser.add_argument("--tickets", type=Path, default=Path("data/tickets.csv"))
    parser.add_argument("--total-orders", type=int, default=1000)
    parser.add_argument("--total-tickets", type=int, default=120)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument(
        "--force",
        action="store_true",
        help="Allow overwriting existing CSV files.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        n_orders, n_tickets = write_support_csvs(
            args.orders,
            args.tickets,
            total_orders=args.total_orders,
            total_tickets=args.total_tickets,
            seed=args.seed,
            force=args.force,
        )
    except (FileExistsError, ValueError, OSError) as exc:
        print(f"Data generation failed: {exc}", file=sys.stderr)
        return 1
    print(
        f"Generated {n_orders} orders -> {args.orders} and "
        f"{n_tickets} tickets -> {args.tickets} (seed={args.seed}, synthetic data)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
