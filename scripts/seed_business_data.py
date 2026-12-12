"""Seed the synthetic Daily Brew business catalogue SQLite database."""

from __future__ import annotations

from pathlib import Path

from daily_brew.business.repository import DEFAULT_BUSINESS_DB_PATH, BusinessRepository


def main(db_path: Path = DEFAULT_BUSINESS_DB_PATH) -> None:
    repo = BusinessRepository(db_path)
    repo.initialize(seed=True)
    products = repo.list_products()
    outlets = repo.list_outlets()
    offers = repo.list_offers(include_expired=True)
    print(
        f"Seeded {len(products)} demo products, {len(outlets)} demo outlets, "
        f"{len(offers)} offers at {db_path}"
    )


if __name__ == "__main__":
    main()
