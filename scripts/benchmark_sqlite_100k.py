from __future__ import annotations

import random
import sqlite3
import statistics
import tempfile
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import perf_counter

from daily_brew.support.repository import SCHEMA_SQL, SupportRepository

_COURIERS = (("Delhivery", "DL"), ("BlueDart", "BD"), ("Xpressbees", "XP"))
_STATUSES = ("packed", "shipped", "delivered", "returned")


def _percentile(sorted_values: list[float], pct: float) -> float:
    if not sorted_values:
        return 0.0
    idx = min(
        len(sorted_values) - 1,
        max(0, int((pct / 100.0) * len(sorted_values) + 0.999999) - 1),
    )
    return sorted_values[idx]


def _summarize(values: list[float]) -> dict[str, float]:
    ordered = sorted(values)
    return {
        "mean_ms": round(statistics.mean(ordered), 4),
        "p50_ms": round(statistics.median(ordered), 4),
        "p95_ms": round(_percentile(ordered, 95.0), 4),
        "min_ms": round(ordered[0], 4),
        "max_ms": round(ordered[-1], 4),
    }


def run_benchmark(
    *,
    num_orders: int = 100_000,
    num_queries: int = 200,
    seed: int = 20261212,
) -> dict[str, object]:
    rng = random.Random(seed)
    base_now = datetime(2026, 12, 12, 0, 0, 0, tzinfo=UTC)

    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = Path(tmp_dir) / "bench_100k.sqlite3"
        t_gen0 = perf_counter()

        num_customers = 30_000
        phones = [f"9000{idx + 1:06d}" for idx in range(num_customers)]

        rows: list[tuple[object, ...]] = []
        sample_phones: list[str] = []
        sample_order_ids: list[str] = []
        sample_awbs: list[str] = []

        for idx in range(num_orders):
            order_id = f"DB{100000 + idx}"
            phone = phones[idx % num_customers]
            name = f"Customer {idx % num_customers}"
            created_dt = base_now - timedelta(
                days=rng.randint(0, 90),
                hours=rng.randint(0, 23),
                minutes=rng.randint(0, 59),
            )
            status = _STATUSES[idx % 4]
            if status == "packed":
                shipped_at = None
                courier = None
                awb = None
            else:
                shipped_at = (created_dt + timedelta(hours=12)).strftime(
                    "%Y-%m-%dT%H:%M:%SZ"
                )
                courier, prefix = _COURIERS[idx % len(_COURIERS)]
                awb = f"{prefix}{1000000 + idx}"
                if (
                    len(sample_awbs) < num_queries
                    and idx % (num_orders // num_queries) == 1
                ):
                    sample_awbs.append(awb)

            if (
                len(sample_phones) < num_queries
                and idx % (num_orders // num_queries) == 0
            ):
                sample_phones.append(phone)
                sample_order_ids.append(order_id)

            rows.append(
                (
                    order_id,
                    phone,
                    name,
                    created_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    shipped_at,
                    status,
                    courier,
                    awb,
                    "560034",
                    "Cold Brew 6-pack x1",
                    540.0,
                )
            )
        gen_ms = (perf_counter() - t_gen0) * 1000

        # Build DB, insert rows, create indexes
        t_db0 = perf_counter()
        repo = SupportRepository(db_path)
        repo.initialize(wal_mode=True)
        with closing(repo._connect()) as conn:
            with conn:
                conn.executemany(
                    "INSERT INTO orders (order_id, customer_phone, customer_name, "
                    "created_at, shipped_at, status, courier, awb, pincode, items, "
                    "total) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    rows,
                )
                conn.execute("ANALYZE;")
        load_and_index_ms = (perf_counter() - t_db0) * 1000
        db_size_mb = round(db_path.stat().st_size / (1024 * 1024), 2)

        # Warm one query
        repo.search_orders(sample_phones[0])

        phone_lat: list[float] = []
        order_lat: list[float] = []
        awb_lat: list[float] = []
        newest_sql_lat: list[float] = []

        for q in sample_phones[:num_queries]:
            phone_lat.append(repo.search_orders(q).search_latency_ms)

        for q in sample_order_ids[:num_queries]:
            order_lat.append(repo.search_orders(q).search_latency_ms)

        for q in sample_awbs[:num_queries]:
            awb_lat.append(repo.search_orders(q).search_latency_ms)

        with closing(sqlite3.connect(db_path)) as conn:
            for q in sample_phones[:num_queries]:
                t0 = perf_counter()
                conn.execute(
                    "SELECT order_id, created_at, status FROM orders "
                    "WHERE customer_phone = ? ORDER BY created_at DESC, order_id DESC",
                    (q,),
                ).fetchall()
                newest_sql_lat.append((perf_counter() - t0) * 1000)

        plans = repo.explain_query_plans(
            sample_phones[0], sample_order_ids[0], sample_awbs[0]
        )

    return {
        "num_orders": num_orders,
        "num_queries_per_type": min(num_queries, len(sample_phones), len(sample_awbs)),
        "db_size_mb": db_size_mb,
        "row_generation_ms": round(gen_ms, 2),
        "sqlite_load_and_index_ms": round(load_and_index_ms, 2),
        "phone_search_end_to_end": _summarize(phone_lat),
        "order_id_search_end_to_end": _summarize(order_lat),
        "awb_search_end_to_end": _summarize(awb_lat),
        "newest_first_customer_query": _summarize(newest_sql_lat),
        "explain_query_plans": plans,
        "schema_statement_count": len(
            [s for s in SCHEMA_SQL.strip().split(";") if s.strip()]
        ),
    }


def main() -> int:
    results = run_benchmark()
    print("SQLite 100,000-order benchmark (temp DB deleted after run)")
    print(
        f"Orders: {results['num_orders']} | DB size: {results['db_size_mb']} MB | "
        f"Load+index+ANALYZE: {results['sqlite_load_and_index_ms']} ms"
    )
    for key in (
        "phone_search_end_to_end",
        "order_id_search_end_to_end",
        "awb_search_end_to_end",
        "newest_first_customer_query",
    ):
        stats = results[key]
        print(f"  {key}: {stats}")
    print("EXPLAIN QUERY PLAN:")
    for q_name, details in results["explain_query_plans"].items():
        print(f"  {q_name}: {details}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
