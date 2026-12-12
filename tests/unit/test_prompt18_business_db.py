from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from daily_brew.business.repository import BusinessRepository
from daily_brew.business.service import (
    BusinessService,
    resolve_outlet_id,
    resolve_product_id,
)


def _repo(tmp_path: Path) -> BusinessRepository:
    repo = BusinessRepository(tmp_path / "business.sqlite3")
    repo.initialize(seed=True)
    return repo


def test_seeded_products_outlets_offers_and_idempotent_migrations(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "business.sqlite3"
    repo = BusinessRepository(db_path)
    repo.initialize(seed=True)
    # Re-initializing must be completely idempotent and preserve migration history.
    repo.initialize(seed=True)

    migrations = repo.applied_migrations()
    assert len(migrations) >= 1

    products = repo.list_products()
    assert len(products) == 5
    by_id = {p.id: p for p in products}
    assert by_id["original_cold_brew"].price_inr == 149.0
    assert by_id["original_cold_brew"].size == "200 ml"
    assert by_id["instant_coffee_classic"].price_inr == 179.0
    assert by_id["instant_coffee_classic"].size == "100 g"
    assert by_id["whole_coffee_beans"].price_inr == 199.0
    assert by_id["vanilla_cold_brew"].price_inr == 169.0
    assert by_id["dark_roast_instant_coffee"].price_inr == 189.0
    assert all(p.is_demo_data for p in products)

    outlets = repo.list_outlets()
    assert len(outlets) == 3
    outlet_ids = {o.outlet_id for o in outlets}
    assert outlet_ids == {
        "daily-brew-ahmedabad-central",
        "daily-brew-ahmedabad-satellite",
        "daily-brew-gandhinagar",
    }
    assert all(o.is_demo_data for o in outlets)

    # Check stock statuses: available, low_stock, out_of_stock.
    assert by_id["original_cold_brew"].availability == "available"
    assert by_id["dark_roast_instant_coffee"].availability == "out_of_stock"
    gandhi_beans = repo.get_product_outlet_availability(
        "whole_coffee_beans", outlet_id="daily-brew-gandhinagar"
    )
    assert len(gandhi_beans) == 1
    assert gandhi_beans[0].availability == "low_stock"


def test_transactional_inventory_adjustment_and_rollback(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    before_views = repo.get_product_outlet_availability(
        "original_cold_brew", outlet_id="daily-brew-ahmedabad-central"
    )
    before_qty = before_views[0].stock_quantity
    before_product = repo.get_product("original_cold_brew")
    assert before_product is not None

    updated = repo.adjust_outlet_inventory(
        "daily-brew-ahmedabad-central", "original_cold_brew", -2
    )
    assert updated == before_qty - 2
    after_product = repo.get_product("original_cold_brew")
    assert after_product is not None
    assert after_product.stock_quantity == before_product.stock_quantity - 2

    # Attempting to decrement below zero must fail and roll back cleanly.
    with pytest.raises(ValueError, match="Insufficient stock"):
        repo.adjust_outlet_inventory(
            "daily-brew-ahmedabad-central", "original_cold_brew", -(before_qty + 50)
        )

    still_views = repo.get_product_outlet_availability(
        "original_cold_brew", outlet_id="daily-brew-ahmedabad-central"
    )
    assert still_views[0].stock_quantity == before_qty - 2


def test_offers_expiry_and_eligibility_enforcement(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    now = datetime(2026, 12, 12, tzinfo=UTC)

    active = repo.list_offers(include_expired=False, as_of=now)
    codes = {o.code for o in active}
    assert "BREW15" in codes
    assert "COMBO20" in codes
    assert "OLDFEST25" not in codes

    expired = repo.evaluate_offer(
        "OLDFEST25",
        product_ids=["original_cold_brew"],
        subtotal_inr=200.0,
        as_of=now,
    )
    assert expired is not None
    assert expired.expired is True
    assert expired.eligible is False

    brew15 = repo.evaluate_offer(
        "BREW15",
        product_ids=["original_cold_brew"],
        subtotal_inr=298.0,
        as_of=now,
    )
    assert brew15 is not None
    assert brew15.eligible is True
    assert brew15.expired is False
    assert brew15.discount_inr > 0

    brew15_low = repo.evaluate_offer(
        "BREW15",
        product_ids=["original_cold_brew"],
        subtotal_inr=149.0,
        as_of=now,
    )
    assert brew15_low is not None
    assert brew15_low.eligible is False

    combo_single = repo.evaluate_offer(
        "COMBO20",
        product_ids=["instant_coffee_classic"],
        subtotal_inr=179.0,
        as_of=now,
    )
    assert combo_single is not None
    assert combo_single.eligible is False


def test_sql_injection_safety_on_identifiers(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    assert repo.get_product("original_cold_brew' OR '1'='1") is None
    assert repo.get_outlet("gandhinagar' OR 1=1--") is None
    assert repo.evaluate_offer("BREW15'; DROP TABLE offers;--") is None
    assert len(repo.list_products()) == 5


def test_business_service_queries_and_resolvers(tmp_path: Path) -> None:
    service = BusinessService(_repo(tmp_path))

    assert resolve_product_id("Tell me about vanilla cold brew") == "vanilla_cold_brew"
    assert resolve_product_id("dark roast instant") == "dark_roast_instant_coffee"
    assert resolve_outlet_id("satellite branch") == "daily-brew-ahmedabad-satellite"

    budget = service.handle_budget_query(max_price_inr=175.0, budget_status="exact")
    names = {p.name for p in budget.products}
    assert names == {"Original Cold Brew", "Vanilla Cold Brew"}

    cheaper = service.handle_product_price(
        product_id="whole_coffee_beans", cheaper_than=True
    )
    assert "Original Cold Brew" in cheaper.answer
    assert "₹149" in cheaper.answer

    outlet_inv = service.handle_outlet_query(
        outlet_id="daily-brew-ahmedabad-central",
        product_id="original_cold_brew",
        asking_inventory=True,
    )
    assert "Daily Brew Ahmedabad Central" in outlet_inv.answer
    assert "In stock" in outlet_inv.answer


def test_cold_preference_and_outlet_followup_use_available_stock(
    tmp_path: Path,
) -> None:
    repo = _repo(tmp_path)
    service = BusinessService(repo)

    cold = service.handle_recommendation(temperature_preference="cold", budget_inr=175)
    assert cold.active_product_id == "original_cold_brew"
    assert "₹149" in cold.answer
    assert cold.pending_question == "preparation"
    assert not service.handle_recommendation(
        temperature_preference="cold", budget_inr=100
    ).products

    product_id = "vanilla_cold_brew"
    stock = repo.get_product_outlet_availability(product_id)
    result = service.handle_outlet_query(product_id=product_id, asking_inventory=True)
    assert "fictional demo" in result.answer
    assert {outlet.outlet_id for outlet in result.outlets} == {
        view.outlet.outlet_id for view in stock if view.stock_quantity
    }
    for view in stock:
        if view.stock_quantity:
            assert f"{view.outlet.name} ({view.stock_quantity} units)" in result.answer
        else:
            assert view.outlet.name not in result.suggested_followups
