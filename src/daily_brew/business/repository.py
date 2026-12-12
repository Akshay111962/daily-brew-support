from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable, Sequence
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import TypeVar

from daily_brew.business.models import (
    AvailabilityStatus,
    OfferEligibilityResult,
    OfferRecord,
    OutletAvailabilityView,
    OutletRecord,
    ProductRecord,
)

DEFAULT_BUSINESS_DB_PATH = Path("data/business.sqlite3")
LOW_STOCK_THRESHOLD = 5
_T = TypeVar("_T")

_MIGRATIONS: tuple[tuple[int, str, str], ...] = (
    (
        1,
        "initial_business_catalogue_schema",
        """
        CREATE TABLE IF NOT EXISTS products (
            id TEXT PRIMARY KEY,
            sku TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            description TEXT NOT NULL,
            price_inr REAL NOT NULL CHECK (price_inr >= 0),
            original_price_inr REAL NOT NULL CHECK (original_price_inr >= 0),
            size TEXT NOT NULL,
            caffeine_mg INTEGER NULL CHECK (caffeine_mg IS NULL OR caffeine_mg >= 0),
            caffeine_serving_size TEXT NULL,
            ingredients TEXT NOT NULL,
            preparation_method TEXT NOT NULL,
            storage_instructions TEXT NOT NULL,
            stock_quantity INTEGER NOT NULL CHECK (stock_quantity >= 0),
            availability TEXT NOT NULL CHECK (
                availability IN ('available', 'low_stock', 'out_of_stock')
            ),
            popularity_score REAL NOT NULL CHECK (popularity_score >= 0),
            monthly_demo_sales INTEGER NOT NULL CHECK (monthly_demo_sales >= 0),
            rating REAL NOT NULL CHECK (rating >= 0 AND rating <= 5),
            review_count INTEGER NOT NULL CHECK (review_count >= 0),
            is_demo_data INTEGER NOT NULL DEFAULT 1,
            data_source TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS outlets (
            outlet_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            city TEXT NOT NULL,
            locality TEXT NOT NULL,
            demo_address TEXT NOT NULL,
            opening_hours TEXT NOT NULL,
            contact_placeholder TEXT NOT NULL,
            outlet_status TEXT NOT NULL CHECK (
                outlet_status IN ('open', 'temporarily_closed')
            ),
            is_demo_data INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS outlet_inventory (
            outlet_id TEXT NOT NULL REFERENCES outlets(outlet_id) ON DELETE CASCADE,
            product_id TEXT NOT NULL REFERENCES products(id) ON DELETE CASCADE,
            stock_quantity INTEGER NOT NULL CHECK (stock_quantity >= 0),
            availability TEXT NOT NULL CHECK (
                availability IN ('available', 'low_stock', 'out_of_stock')
            ),
            updated_at TEXT NOT NULL,
            PRIMARY KEY (outlet_id, product_id)
        );

        CREATE TABLE IF NOT EXISTS offers (
            offer_id TEXT PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            discount_type TEXT NOT NULL CHECK (discount_type IN ('percent', 'flat')),
            discount_value REAL NOT NULL CHECK (discount_value > 0),
            applicable_product_ids TEXT NOT NULL,
            min_purchase_inr REAL NOT NULL CHECK (min_purchase_inr >= 0),
            valid_from TEXT NOT NULL,
            valid_until TEXT NOT NULL,
            eligibility TEXT NOT NULL,
            is_demo_data INTEGER NOT NULL DEFAULT 1
        );

        CREATE INDEX IF NOT EXISTS idx_products_category_price
            ON products(category, price_inr ASC);

        CREATE INDEX IF NOT EXISTS idx_products_popularity
            ON products(popularity_score DESC, monthly_demo_sales DESC);

        CREATE INDEX IF NOT EXISTS idx_outlets_city
            ON outlets(city, outlet_id);

        CREATE INDEX IF NOT EXISTS idx_inventory_product_outlet
            ON outlet_inventory(product_id, outlet_id);

        CREATE INDEX IF NOT EXISTS idx_offers_valid_until
            ON offers(valid_until);
        """,
    ),
)

_SEED_TS = "2026-12-12T00:00:00Z"

_DEMO_PRODUCTS: tuple[dict[str, object], ...] = (
    {
        "id": "original_cold_brew",
        "sku": "DB-CB-200",
        "name": "Original Cold Brew",
        "category": "cold_brew",
        "description": (
            "Synthetic demo catalogue SKU aligning with Daily Brew Original bottled "
            "cold brew: smooth, ready-to-drink coffee steeped cold."
        ),
        "price_inr": 149.0,
        "original_price_inr": 179.0,
        "size": "200 ml",
        "caffeine_mg": 150,
        "caffeine_serving_size": "200 ml bottle",
        "ingredients": "Coffee and water",
        "preparation_method": (
            "Ready to drink; serve chilled straight or over ice (milk or dilution "
            "optional)."
        ),
        "storage_instructions": (
            "Keep refrigerated at 2–6°C. Once opened, finish within 7 days."
        ),
        "popularity_score": 95.0,
        "monthly_demo_sales": 620,
        "rating": 4.8,
        "review_count": 142,
    },
    {
        "id": "instant_coffee_classic",
        "sku": "DB-IC-100",
        "name": "Instant Coffee Classic",
        "category": "instant_coffee",
        "description": (
            "Synthetic demo catalogue SKU for Daily Brew soluble instant coffee "
            "granules made for quick hot preparation without a filter."
        ),
        "price_inr": 179.0,
        "original_price_inr": 199.0,
        "size": "100 g",
        "caffeine_mg": 60,
        "caffeine_serving_size": "1 cup",
        "ingredients": "100% soluble instant coffee granules (synthetic demo spec)",
        "preparation_method": (
            "Dissolve instant coffee granules in hot water and stir. No filter needed."
        ),
        "storage_instructions": (
            "Keep the jar tightly closed and use a dry spoon to keep moisture out."
        ),
        "popularity_score": 91.0,
        "monthly_demo_sales": 540,
        "rating": 4.7,
        "review_count": 118,
    },
    {
        "id": "whole_coffee_beans",
        "sku": "DB-WB-100",
        "name": "Whole Coffee Beans",
        "category": "coffee_beans",
        "description": (
            "Synthetic demo catalogue SKU for whole coffee beans suited to fresh "
            "grinding for French press or drip brewers."
        ),
        "price_inr": 199.0,
        "original_price_inr": 229.0,
        "size": "100 g",
        "caffeine_mg": None,
        "caffeine_serving_size": None,
        "ingredients": "100% whole coffee beans (synthetic demo spec)",
        "preparation_method": (
            "Grind just before brewing: coarse grind for French press, medium grind "
            "for drip brewer."
        ),
        "storage_instructions": (
            "Store in an airtight container away from sunlight and use within 4 "
            "weeks of opening."
        ),
        "popularity_score": 84.0,
        "monthly_demo_sales": 310,
        "rating": 4.6,
        "review_count": 76,
    },
    {
        "id": "vanilla_cold_brew",
        "sku": "DB-VCB-200",
        "name": "Vanilla Cold Brew",
        "category": "cold_brew",
        "description": (
            "Synthetic demo catalogue SKU: chilled 200 ml ready-to-drink cold brew "
            "with vanilla notes for sweet iced pours."
        ),
        "price_inr": 169.0,
        "original_price_inr": 199.0,
        "size": "200 ml",
        "caffeine_mg": 145,
        "caffeine_serving_size": "200 ml bottle",
        "ingredients": (
            "Cold brewed coffee, water, vanilla extract (synthetic demo spec)"
        ),
        "preparation_method": "Ready to drink; serve chilled or over ice.",
        "storage_instructions": "Keep refrigerated at 2–6°C (synthetic demo SKU).",
        "popularity_score": 88.0,
        "monthly_demo_sales": 410,
        "rating": 4.7,
        "review_count": 89,
    },
    {
        "id": "dark_roast_instant_coffee",
        "sku": "DB-DRI-100",
        "name": "Dark Roast Instant Coffee",
        "category": "instant_coffee",
        "description": (
            "Synthetic demo catalogue SKU: bold dark-roast instant granules for a "
            "stronger quick cup without equipment."
        ),
        "price_inr": 189.0,
        "original_price_inr": 219.0,
        "size": "100 g",
        "caffeine_mg": 75,
        "caffeine_serving_size": "1 cup",
        "ingredients": "Dark roasted soluble coffee granules (synthetic demo spec)",
        "preparation_method": "Dissolve in hot water and stir; no filter required.",
        "storage_instructions": "Keep jar tightly closed with a dry spoon.",
        "popularity_score": 79.0,
        "monthly_demo_sales": 220,
        "rating": 4.5,
        "review_count": 54,
    },
)

_DEMO_OUTLETS: tuple[dict[str, object], ...] = (
    {
        "outlet_id": "daily-brew-ahmedabad-central",
        "name": "Daily Brew Ahmedabad Central",
        "city": "Ahmedabad",
        "locality": "Navrangpura / C.G. Road",
        "demo_address": (
            "Fictional Demo Address: Shop 4, Navrangpura Hub, C.G. Road, Ahmedabad"
        ),
        "opening_hours": "8:00 AM – 10:00 PM daily",
        "contact_placeholder": "demo-central@dailybrew.example",
        "outlet_status": "open",
    },
    {
        "outlet_id": "daily-brew-ahmedabad-satellite",
        "name": "Daily Brew Ahmedabad Satellite",
        "city": "Ahmedabad",
        "locality": "Satellite / Prahlad Nagar",
        "demo_address": ("Fictional Demo Address: Unit 12, Satellite Plaza, Ahmedabad"),
        "opening_hours": "8:30 AM – 10:30 PM daily",
        "contact_placeholder": "demo-satellite@dailybrew.example",
        "outlet_status": "open",
    },
    {
        "outlet_id": "daily-brew-gandhinagar",
        "name": "Daily Brew Gandhinagar",
        "city": "Gandhinagar",
        "locality": "Sector 11 / Infocity",
        "demo_address": (
            "Fictional Demo Address: Kiosk 2, Sector 11 Arcade, Gandhinagar"
        ),
        "opening_hours": "9:00 AM – 9:30 PM daily",
        "contact_placeholder": "demo-gandhinagar@dailybrew.example",
        "outlet_status": "open",
    },
)

_DEMO_INVENTORY: tuple[tuple[str, str, int], ...] = (
    ("daily-brew-ahmedabad-central", "original_cold_brew", 22),
    ("daily-brew-ahmedabad-satellite", "original_cold_brew", 16),
    ("daily-brew-gandhinagar", "original_cold_brew", 10),
    ("daily-brew-ahmedabad-central", "instant_coffee_classic", 14),
    ("daily-brew-ahmedabad-satellite", "instant_coffee_classic", 12),
    ("daily-brew-gandhinagar", "instant_coffee_classic", 9),
    ("daily-brew-ahmedabad-central", "whole_coffee_beans", 8),
    ("daily-brew-ahmedabad-satellite", "whole_coffee_beans", 6),
    ("daily-brew-gandhinagar", "whole_coffee_beans", 4),
    ("daily-brew-ahmedabad-central", "vanilla_cold_brew", 3),
    ("daily-brew-ahmedabad-satellite", "vanilla_cold_brew", 2),
    ("daily-brew-gandhinagar", "vanilla_cold_brew", 0),
    ("daily-brew-ahmedabad-central", "dark_roast_instant_coffee", 0),
    ("daily-brew-ahmedabad-satellite", "dark_roast_instant_coffee", 0),
    ("daily-brew-gandhinagar", "dark_roast_instant_coffee", 0),
)

_DEMO_OFFERS: tuple[dict[str, object], ...] = (
    {
        "offer_id": "OFF-BREW15",
        "code": "BREW15",
        "title": "15% Off Chilled Cold Brew",
        "description": (
            "Fictional demo offer: 15% off cold brew bottles on orders of ₹250 or more."
        ),
        "discount_type": "percent",
        "discount_value": 15.0,
        "applicable_product_ids": ["original_cold_brew", "vanilla_cold_brew"],
        "min_purchase_inr": 250.0,
        "valid_from": "2026-01-01T00:00:00Z",
        "valid_until": "2027-12-31T23:59:59Z",
        "eligibility": "Cold brew SKUs with minimum order ₹250",
    },
    {
        "offer_id": "OFF-COMBO20",
        "code": "COMBO20",
        "title": "₹30 Off Coffee Combo",
        "description": (
            "Fictional demo combo offer: ₹30 off when combining coffee SKUs over ₹300."
        ),
        "discount_type": "flat",
        "discount_value": 30.0,
        "applicable_product_ids": [
            "original_cold_brew",
            "instant_coffee_classic",
            "whole_coffee_beans",
            "vanilla_cold_brew",
        ],
        "min_purchase_inr": 300.0,
        "valid_from": "2026-01-01T00:00:00Z",
        "valid_until": "2027-12-31T23:59:59Z",
        "eligibility": "Orders ≥ ₹300 across eligible demo SKUs",
    },
    {
        "offer_id": "OFF-OLDFEST25",
        "code": "OLDFEST25",
        "title": "Expired Festive 25% Promo",
        "description": "Expired fictional demo offer retained for expiry validation.",
        "discount_type": "percent",
        "discount_value": 25.0,
        "applicable_product_ids": ["original_cold_brew"],
        "min_purchase_inr": 100.0,
        "valid_from": "2025-10-01T00:00:00Z",
        "valid_until": "2025-12-31T23:59:59Z",
        "eligibility": "Expired — must not be offered as active",
    },
)


def derive_availability(stock_quantity: int) -> AvailabilityStatus:
    if stock_quantity <= 0:
        return "out_of_stock"
    if stock_quantity <= LOW_STOCK_THRESHOLD:
        return "low_stock"
    return "available"


def _parse_iso(ts: str) -> datetime:
    normalized = ts.replace("Z", "+00:00")
    dt = datetime.fromisoformat(normalized)
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


class BusinessRepository:
    """SQLite repository for fictional Daily Brew demo products, outlets, and offers."""

    def __init__(self, db_path: Path = DEFAULT_BUSINESS_DB_PATH) -> None:
        self.db_path = Path(db_path)

    def _connect(self) -> sqlite3.Connection:
        if self.db_path.parent:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path, timeout=5.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 5000")
        return conn

    def initialize(self, *, seed: bool = True) -> None:
        with closing(self._connect()) as conn:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    applied_at TEXT NOT NULL
                )
                """
            )
            applied = {
                row["version"]
                for row in conn.execute(
                    "SELECT version FROM schema_migrations"
                ).fetchall()
            }
            for version, name, ddl in _MIGRATIONS:
                if version in applied:
                    continue
                conn.execute("BEGIN IMMEDIATE")
                try:
                    for stmt in (s.strip() for s in ddl.split(";") if s.strip()):
                        conn.execute(stmt)
                    conn.execute(
                        "INSERT INTO schema_migrations(version, name, applied_at) "
                        "VALUES (?, ?, ?)",
                        (version, name, _SEED_TS),
                    )
                    conn.execute("COMMIT")
                except Exception:
                    if conn.in_transaction:
                        conn.execute("ROLLBACK")
                    raise
        if seed:
            self.seed_demo_data()

    def seed_demo_data(self) -> None:
        totals: dict[str, int] = {}
        for _, prod_id, qty in _DEMO_INVENTORY:
            totals[prod_id] = totals.get(prod_id, 0) + qty

        with closing(self._connect()) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                for prod in _DEMO_PRODUCTS:
                    pid = str(prod["id"])
                    qty = totals.get(pid, 0)
                    avail = derive_availability(qty)
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO products (
                            id, sku, name, category, description, price_inr,
                            original_price_inr, size, caffeine_mg,
                            caffeine_serving_size, ingredients, preparation_method,
                            storage_instructions, stock_quantity, availability,
                            popularity_score, monthly_demo_sales, rating,
                            review_count, is_demo_data, data_source, created_at,
                            updated_at
                        ) VALUES (
                            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                            1, 'synthetic_demo_catalogue', ?, ?
                        )
                        """,
                        (
                            pid,
                            prod["sku"],
                            prod["name"],
                            prod["category"],
                            prod["description"],
                            prod["price_inr"],
                            prod["original_price_inr"],
                            prod["size"],
                            prod["caffeine_mg"],
                            prod["caffeine_serving_size"],
                            prod["ingredients"],
                            prod["preparation_method"],
                            prod["storage_instructions"],
                            qty,
                            avail,
                            prod["popularity_score"],
                            prod["monthly_demo_sales"],
                            prod["rating"],
                            prod["review_count"],
                            _SEED_TS,
                            _SEED_TS,
                        ),
                    )
                for outlet in _DEMO_OUTLETS:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO outlets (
                            outlet_id, name, city, locality, demo_address,
                            opening_hours, contact_placeholder, outlet_status,
                            is_demo_data
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)
                        """,
                        (
                            outlet["outlet_id"],
                            outlet["name"],
                            outlet["city"],
                            outlet["locality"],
                            outlet["demo_address"],
                            outlet["opening_hours"],
                            outlet["contact_placeholder"],
                            outlet["outlet_status"],
                        ),
                    )
                for outlet_id, prod_id, qty in _DEMO_INVENTORY:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO outlet_inventory (
                            outlet_id, product_id, stock_quantity, availability,
                            updated_at
                        ) VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            outlet_id,
                            prod_id,
                            qty,
                            derive_availability(qty),
                            _SEED_TS,
                        ),
                    )
                for offer in _DEMO_OFFERS:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO offers (
                            offer_id, code, title, description, discount_type,
                            discount_value, applicable_product_ids, min_purchase_inr,
                            valid_from, valid_until, eligibility, is_demo_data
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                        """,
                        (
                            offer["offer_id"],
                            offer["code"],
                            offer["title"],
                            offer["description"],
                            offer["discount_type"],
                            offer["discount_value"],
                            json.dumps(offer["applicable_product_ids"]),
                            offer["min_purchase_inr"],
                            offer["valid_from"],
                            offer["valid_until"],
                            offer["eligibility"],
                        ),
                    )
                conn.execute("COMMIT")
            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise

    def applied_migrations(self) -> list[int]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT version FROM schema_migrations ORDER BY version ASC"
            ).fetchall()
            return [int(r["version"]) for r in rows]

    @staticmethod
    def _row_to_product(row: sqlite3.Row) -> ProductRecord:
        return ProductRecord(
            id=row["id"],
            sku=row["sku"],
            name=row["name"],
            category=row["category"],
            description=row["description"],
            price_inr=float(row["price_inr"]),
            original_price_inr=float(row["original_price_inr"]),
            size=row["size"],
            caffeine_mg=row["caffeine_mg"],
            caffeine_serving_size=row["caffeine_serving_size"],
            ingredients=row["ingredients"],
            preparation_method=row["preparation_method"],
            storage_instructions=row["storage_instructions"],
            stock_quantity=int(row["stock_quantity"]),
            availability=row["availability"],
            popularity_score=float(row["popularity_score"]),
            monthly_demo_sales=int(row["monthly_demo_sales"]),
            rating=float(row["rating"]),
            review_count=int(row["review_count"]),
            is_demo_data=bool(row["is_demo_data"]),
            data_source=row["data_source"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def _run_read(self, fn: Callable[[sqlite3.Connection], _T]) -> _T:
        with closing(self._connect()) as conn:
            return fn(conn)

    def list_products(
        self,
        *,
        category: str | None = None,
        max_price_inr: float | None = None,
        in_stock_only: bool = False,
        order_by_popularity: bool = False,
    ) -> list[ProductRecord]:
        clauses: list[str] = []
        params: list[object] = []
        if category is not None:
            clauses.append("category = ?")
            params.append(category)
        if max_price_inr is not None:
            clauses.append("price_inr <= ?")
            params.append(max_price_inr)
        if in_stock_only:
            clauses.append("stock_quantity > 0")
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        order_sql = (
            "ORDER BY popularity_score DESC, monthly_demo_sales DESC"
            if order_by_popularity
            else "ORDER BY price_inr ASC, id ASC"
        )
        rows = self._run_read(
            lambda conn: conn.execute(
                f"SELECT * FROM products {where_sql} {order_sql}",
                params,
            ).fetchall()
        )
        return [self._row_to_product(r) for r in rows]

    def get_product(self, identifier: str) -> ProductRecord | None:
        cleaned = identifier.strip()
        if not cleaned:
            return None
        lowered = cleaned.lower()
        row = self._run_read(
            lambda conn: conn.execute(
                """
                SELECT * FROM products
                WHERE lower(id) = ? OR lower(sku) = ? OR lower(name) = ?
                LIMIT 1
                """,
                (lowered, lowered, lowered),
            ).fetchone()
        )
        return self._row_to_product(row) if row else None

    def _outlet_products_map(self, conn: sqlite3.Connection) -> dict[str, list[str]]:
        rows = conn.execute(
            """
            SELECT outlet_id, product_id
            FROM outlet_inventory
            WHERE stock_quantity > 0
            ORDER BY outlet_id, product_id
            """
        ).fetchall()
        mapping: dict[str, list[str]] = {}
        for r in rows:
            mapping.setdefault(r["outlet_id"], []).append(r["product_id"])
        return mapping

    def list_outlets(self, *, city: str | None = None) -> list[OutletRecord]:
        def _query(conn: sqlite3.Connection) -> list[OutletRecord]:
            products_map = self._outlet_products_map(conn)
            if city:
                rows = conn.execute(
                    "SELECT * FROM outlets WHERE lower(city) = ? ORDER BY outlet_id",
                    (city.strip().lower(),),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM outlets ORDER BY outlet_id"
                ).fetchall()
            return [
                OutletRecord(
                    outlet_id=r["outlet_id"],
                    name=r["name"],
                    city=r["city"],
                    locality=r["locality"],
                    demo_address=r["demo_address"],
                    opening_hours=r["opening_hours"],
                    contact_placeholder=r["contact_placeholder"],
                    available_products=products_map.get(r["outlet_id"], []),
                    outlet_status=r["outlet_status"],
                    is_demo_data=bool(r["is_demo_data"]),
                )
                for r in rows
            ]

        return self._run_read(_query)

    def get_outlet(self, identifier: str) -> OutletRecord | None:
        key = identifier.strip().lower()
        if not key:
            return None
        for outlet in self.list_outlets():
            if (
                key == outlet.outlet_id.lower()
                or key == outlet.name.lower()
                or key in outlet.outlet_id.lower()
                or key in outlet.locality.lower()
            ):
                return outlet
        return None

    def get_product_outlet_availability(
        self,
        product_id: str,
        *,
        outlet_id: str | None = None,
    ) -> list[OutletAvailabilityView]:
        def _query(conn: sqlite3.Connection) -> list[OutletAvailabilityView]:
            products_map = self._outlet_products_map(conn)
            sql = """
                SELECT o.*, oi.product_id, oi.stock_quantity, oi.availability,
                       p.name AS product_name
                FROM outlet_inventory oi
                JOIN outlets o ON o.outlet_id = oi.outlet_id
                JOIN products p ON p.id = oi.product_id
                WHERE oi.product_id = ?
            """
            params: list[object] = [product_id]
            if outlet_id is not None:
                sql += " AND oi.outlet_id = ?"
                params.append(outlet_id)
            sql += " ORDER BY o.outlet_id"
            rows = conn.execute(sql, params).fetchall()
            return [
                OutletAvailabilityView(
                    outlet=OutletRecord(
                        outlet_id=r["outlet_id"],
                        name=r["name"],
                        city=r["city"],
                        locality=r["locality"],
                        demo_address=r["demo_address"],
                        opening_hours=r["opening_hours"],
                        contact_placeholder=r["contact_placeholder"],
                        available_products=products_map.get(r["outlet_id"], []),
                        outlet_status=r["outlet_status"],
                        is_demo_data=bool(r["is_demo_data"]),
                    ),
                    product_id=r["product_id"],
                    product_name=r["product_name"],
                    stock_quantity=int(r["stock_quantity"]),
                    availability=r["availability"],
                )
                for r in rows
            ]

        return self._run_read(_query)

    def adjust_outlet_inventory(
        self,
        outlet_id: str,
        product_id: str,
        delta: int,
    ) -> int:
        """Atomically update outlet inventory and recompute parent product totals."""
        now_iso = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        with closing(self._connect()) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute(
                    """
                    SELECT stock_quantity FROM outlet_inventory
                    WHERE outlet_id = ? AND product_id = ?
                    """,
                    (outlet_id, product_id),
                ).fetchone()
                if row is None:
                    raise LookupError("Outlet inventory record not found")
                new_qty = int(row["stock_quantity"]) + delta
                if new_qty < 0:
                    raise ValueError("Insufficient stock for inventory adjustment")
                conn.execute(
                    """
                    UPDATE outlet_inventory
                    SET stock_quantity = ?, availability = ?, updated_at = ?
                    WHERE outlet_id = ? AND product_id = ?
                    """,
                    (
                        new_qty,
                        derive_availability(new_qty),
                        now_iso,
                        outlet_id,
                        product_id,
                    ),
                )
                total_row = conn.execute(
                    """
                    SELECT COALESCE(SUM(stock_quantity), 0) AS total_qty
                    FROM outlet_inventory
                    WHERE product_id = ?
                    """,
                    (product_id,),
                ).fetchone()
                total_qty = int(total_row["total_qty"])
                conn.execute(
                    """
                    UPDATE products
                    SET stock_quantity = ?, availability = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (total_qty, derive_availability(total_qty), now_iso, product_id),
                )
                conn.execute("COMMIT")
                return new_qty
            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise

    def list_offers(
        self,
        *,
        include_expired: bool = False,
        as_of: datetime | None = None,
    ) -> list[OfferRecord]:
        now = as_of or datetime.now(UTC)
        rows = self._run_read(
            lambda conn: conn.execute(
                "SELECT * FROM offers ORDER BY offer_id"
            ).fetchall()
        )
        offers: list[OfferRecord] = []
        for r in rows:
            offer = OfferRecord(
                offer_id=r["offer_id"],
                code=r["code"],
                title=r["title"],
                description=r["description"],
                discount_type=r["discount_type"],
                discount_value=float(r["discount_value"]),
                applicable_product_ids=list(json.loads(r["applicable_product_ids"])),
                min_purchase_inr=float(r["min_purchase_inr"]),
                valid_from=r["valid_from"],
                valid_until=r["valid_until"],
                eligibility=r["eligibility"],
                is_demo_data=bool(r["is_demo_data"]),
            )
            valid_from = _parse_iso(offer.valid_from)
            valid_until = _parse_iso(offer.valid_until)
            is_active = valid_from <= now <= valid_until
            if include_expired or is_active:
                offers.append(offer)
        return offers

    def evaluate_offer(
        self,
        code: str,
        *,
        product_ids: Sequence[str] = (),
        subtotal_inr: float = 0.0,
        as_of: datetime | None = None,
    ) -> OfferEligibilityResult | None:
        now = as_of or datetime.now(UTC)
        cleaned = code.strip().upper()
        matches = [
            o
            for o in self.list_offers(include_expired=True, as_of=now)
            if o.code.upper() == cleaned
        ]
        if not matches:
            return None
        offer = matches[0]
        valid_from = _parse_iso(offer.valid_from)
        valid_until = _parse_iso(offer.valid_until)
        if not (valid_from <= now <= valid_until):
            return OfferEligibilityResult(
                offer=offer,
                eligible=False,
                expired=True,
                reason=f"Offer {offer.code} expired on {offer.valid_until}.",
            )
        if product_ids and not (set(product_ids) & set(offer.applicable_product_ids)):
            return OfferEligibilityResult(
                offer=offer,
                eligible=False,
                expired=False,
                reason=f"Offer {offer.code} does not apply to the selected product(s).",
            )
        if subtotal_inr < offer.min_purchase_inr:
            return OfferEligibilityResult(
                offer=offer,
                eligible=False,
                expired=False,
                reason=(
                    f"Offer {offer.code} requires a minimum order of "
                    f"₹{int(offer.min_purchase_inr)}."
                ),
            )
        discount = (
            round(subtotal_inr * (offer.discount_value / 100.0), 2)
            if offer.discount_type == "percent"
            else min(subtotal_inr, offer.discount_value)
        )
        return OfferEligibilityResult(
            offer=offer,
            eligible=True,
            expired=False,
            discount_inr=discount,
            final_total_inr=max(0.0, round(subtotal_inr - discount, 2)),
            reason=f"Offer {offer.code} is active and eligible.",
        )
