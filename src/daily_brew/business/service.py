from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime

from daily_brew.business.models import (
    OutletAvailabilityView,
    OutletRecord,
    ProductRecord,
)
from daily_brew.business.repository import BusinessRepository
from daily_brew.chatbot.catalogue import format_inr

_AVAILABILITY_LABELS: dict[str, str] = {
    "available": "In stock",
    "low_stock": "Low stock",
    "out_of_stock": "Out of stock",
}

_PRODUCT_ALIASES: dict[str, str] = {
    "original_cold_brew": "original_cold_brew",
    "cold_brew_bottle": "original_cold_brew",
    "cold_brew": "original_cold_brew",
    "vanilla_cold_brew": "vanilla_cold_brew",
    "instant_coffee": "instant_coffee_classic",
    "instant_coffee_classic": "instant_coffee_classic",
    "dark_roast_instant_coffee": "dark_roast_instant_coffee",
    "dark_roast": "dark_roast_instant_coffee",
    "coffee_beans": "whole_coffee_beans",
    "whole_coffee_beans": "whole_coffee_beans",
}

_OUTLET_ALIASES: dict[str, str] = {
    "ahmedabad_central": "daily-brew-ahmedabad-central",
    "daily-brew-ahmedabad-central": "daily-brew-ahmedabad-central",
    "central": "daily-brew-ahmedabad-central",
    "ahmedabad_satellite": "daily-brew-ahmedabad-satellite",
    "daily-brew-ahmedabad-satellite": "daily-brew-ahmedabad-satellite",
    "satellite": "daily-brew-ahmedabad-satellite",
    "gandhinagar": "daily-brew-gandhinagar",
    "daily-brew-gandhinagar": "daily-brew-gandhinagar",
}


def resolve_product_id(identifier: str | None) -> str | None:
    if not identifier:
        return None
    key = identifier.strip().lower().replace(" ", "_").replace("-", "_")
    if key in _PRODUCT_ALIASES:
        return _PRODUCT_ALIASES[key]
    if "vanilla" in key:
        return "vanilla_cold_brew"
    if "dark" in key and "instant" in key:
        return "dark_roast_instant_coffee"
    if "instant" in key:
        return "instant_coffee_classic"
    if "bean" in key:
        return "whole_coffee_beans"
    if "cold_brew" in key or "original" in key:
        return "original_cold_brew"
    return identifier.strip()


def resolve_outlet_id(identifier: str | None) -> str | None:
    if not identifier:
        return None
    key = identifier.strip().lower().replace(" ", "_").replace("-", "_")
    for alias, outlet_id in _OUTLET_ALIASES.items():
        if alias in key:
            return outlet_id
    return None


@dataclass(frozen=True)
class BusinessQueryResponse:
    answer: str
    products: tuple[ProductRecord, ...] = ()
    outlets: tuple[OutletRecord, ...] = ()
    suggested_followups: tuple[str, ...] = ()
    active_product_id: str | None = None
    active_outlet_id: str | None = None
    pending_question: str | None = None
    grounding_facts: tuple[str, ...] = field(default_factory=tuple)


class BusinessService:
    """Grounded query & recommendation engine backed by the demo SQLite database."""

    def __init__(self, repository: BusinessRepository) -> None:
        self.repository = repository

    def _product_by_any(self, identifier: str | None) -> ProductRecord | None:
        canonical = resolve_product_id(identifier)
        if canonical:
            found = self.repository.get_product(canonical)
            if found is not None:
                return found
        if identifier:
            return self.repository.get_product(identifier)
        return None

    def _outlet_by_any(self, identifier: str | None) -> OutletRecord | None:
        canonical = resolve_outlet_id(identifier)
        if canonical:
            found = self.repository.get_outlet(canonical)
            if found is not None:
                return found
        if identifier:
            return self.repository.get_outlet(identifier)
        return None

    def handle_product_list(self, *, hinglish: bool = False) -> BusinessQueryResponse:
        products = self.repository.list_products()
        lines = [
            "Daily Brew ke synthetic demo catalogue mein yeh coffee products hain:"
            if hinglish
            else "Here is our synthetic demo coffee catalogue at Daily Brew:"
        ]
        facts: list[str] = []
        for p in products:
            avail = _AVAILABILITY_LABELS[p.availability]
            caff = (
                f", ~{p.caffeine_mg} mg/{p.caffeine_serving_size}"
                if p.caffeine_mg is not None and p.caffeine_serving_size
                else ""
            )
            line = f"- {p.name} ({p.size}) — {format_inr(p.price_inr)} [{avail}{caff}]"
            lines.append(line)
            facts.append(f"{p.name} {p.size} is {format_inr(p.price_inr)} ({avail}).")
        lines.append(
            "\nNote: Prices, stock, and metrics shown are fictional demo data. "
            "Ask me for prices under a budget, outlet stock, or help choosing!"
        )
        return BusinessQueryResponse(
            answer="\n".join(lines),
            products=tuple(products),
            suggested_followups=(
                "Best coffee under ₹200",
                "Which coffee is most popular?",
                "Where are your outlets?",
            ),
            grounding_facts=tuple(facts),
        )

    def handle_product_price(
        self,
        *,
        product_id: str | None = None,
        cheaper_than: bool = False,
    ) -> BusinessQueryResponse:
        all_products = self.repository.list_products()
        target = self._product_by_any(product_id)

        if cheaper_than:
            if target is not None:
                cheaper = [
                    p
                    for p in all_products
                    if p.price_inr < target.price_inr
                    and p.availability != "out_of_stock"
                ]
                if not cheaper:
                    next_up = [
                        p
                        for p in all_products
                        if p.id != target.id and p.availability != "out_of_stock"
                    ][:2]
                    other_str = ", ".join(
                        f"{p.name} ({format_inr(p.price_inr)})" for p in next_up
                    )
                    answer = (
                        f"Our {target.name} ({target.size}) at "
                        f"{format_inr(target.price_inr)} is already our lowest-priced "
                        "coffee in the demo catalogue"
                        + (f" (compared with {other_str})." if other_str else ".")
                    )
                    shown = tuple([target, *next_up])
                    return BusinessQueryResponse(
                        answer=answer,
                        products=shown,
                        active_product_id=target.id,
                        suggested_followups=(
                            f"Which outlet has {target.name}?",
                            "Compare cold brew and instant coffee",
                        ),
                    )
                cheaper_str = ", ".join(
                    f"{p.name} ({p.size}) at {format_inr(p.price_inr)}" for p in cheaper
                )
                return BusinessQueryResponse(
                    answer=(
                        f"Yes—lower-priced demo options than {target.name} "
                        f"({format_inr(target.price_inr)}) include: {cheaper_str}."
                    ),
                    products=tuple(cheaper),
                    active_product_id=cheaper[0].id,
                    suggested_followups=(
                        f"Tell me more about {cheaper[0].name}",
                        f"Which outlet has {cheaper[0].name}?",
                    ),
                )
            lowest = all_products[0]
            return BusinessQueryResponse(
                answer=(
                    "Our lowest-priced coffee in the demo catalogue is "
                    f"{lowest.name} ({lowest.size}) at {format_inr(lowest.price_inr)}, "
                    f"followed by {all_products[1].name} "
                    f"({format_inr(all_products[1].price_inr)})."
                ),
                products=tuple(all_products[:2]),
                active_product_id=lowest.id,
            )

        if target is not None:
            avail = _AVAILABILITY_LABELS[target.availability]
            stock_note = (
                f"Currently {avail.lower()} ({target.stock_quantity} demo units)."
                if target.stock_quantity > 0
                else "Currently out of stock across demo outlets."
            )
            return BusinessQueryResponse(
                answer=(
                    f"Our {target.name} ({target.size}) is "
                    f"{format_inr(target.price_inr)} "
                    f"(demo MRP {format_inr(target.original_price_inr)}). {stock_note}"
                ),
                products=(target,),
                active_product_id=target.id,
                suggested_followups=(
                    "Do you have anything cheaper?",
                    "Which outlet has it?",
                ),
            )

        summary = ", ".join(
            f"{p.name} ({p.size}): {format_inr(p.price_inr)}" for p in all_products
        )
        return BusinessQueryResponse(
            answer=f"Demo catalogue prices: {summary}.",
            products=tuple(all_products),
            suggested_followups=(
                "Best coffee under ₹200",
                "Which one should I buy?",
            ),
        )

    def handle_budget_query(
        self,
        *,
        max_price_inr: float | None,
        budget_status: str,
        category: str | None = None,
    ) -> BusinessQueryResponse:
        if budget_status == "invalid":
            return BusinessQueryResponse(
                answer=(
                    "Please share a valid positive budget in INR (for example, ₹200) "
                    "so I can filter matching demo catalogue coffees."
                )
            )
        if max_price_inr is None or budget_status == "ambiguous":
            all_products = self.repository.list_products(category=category)
            summary = ", ".join(
                f"{p.name} ({format_inr(p.price_inr)})" for p in all_products
            )
            return BusinessQueryResponse(
                answer=(
                    "Share your maximum INR budget (for example, under ₹180) and I'll "
                    f"filter our demo options. Current range: {summary}."
                ),
                products=tuple(all_products),
            )

        matches = self.repository.list_products(
            category=category,
            max_price_inr=max_price_inr,
            in_stock_only=True,
        )
        if not matches:
            lowest = min(self.repository.list_products(), key=lambda p: p.price_inr)
            return BusinessQueryResponse(
                answer=(
                    "No in-stock demo products are priced at or under "
                    f"{format_inr(max_price_inr)}. Our lowest in-stock starts at "
                    f"{lowest.name} ({format_inr(lowest.price_inr)})."
                ),
                products=(lowest,),
                active_product_id=lowest.id,
            )

        budget_str = format_inr(max_price_inr)
        lines = [f"In-stock demo coffees priced at or under {budget_str}:"]
        for p in matches:
            avail = _AVAILABILITY_LABELS[p.availability]
            caff = (
                f", ~{p.caffeine_mg} mg/{p.caffeine_serving_size}"
                if p.caffeine_mg is not None and p.caffeine_serving_size
                else ""
            )
            lines.append(
                f"- {p.name} ({p.size}) — {format_inr(p.price_inr)} "
                f"[{avail}, rating {p.rating}/5{caff}]: {p.preparation_method}"
            )
        top = max(matches, key=lambda p: p.popularity_score)
        lines.append(
            f"\nTop demo match by popularity & value: {top.name} at "
            f"{format_inr(top.price_inr)}."
        )
        return BusinessQueryResponse(
            answer="\n".join(lines),
            products=tuple(matches),
            active_product_id=top.id,
            suggested_followups=(
                f"Which outlet has {top.name}?",
                "Compare their caffeine levels",
            ),
        )

    def handle_popularity_query(self) -> BusinessQueryResponse:
        ranked = self.repository.list_products(
            in_stock_only=True, order_by_popularity=True
        )
        top = ranked[0]
        runner_up = ranked[1] if len(ranked) > 1 else None
        lines = [
            "Based on our synthetic demo sales and ratings:",
            (
                f"- #1: {top.name} ({top.size}) — {format_inr(top.price_inr)}, "
                f"rating {top.rating}/5 ({top.review_count} demo reviews, "
                f"{top.monthly_demo_sales} monthly demo units)"
            ),
        ]
        if runner_up is not None:
            lines.append(
                f"- #2: {runner_up.name} ({runner_up.size}) — "
                f"{format_inr(runner_up.price_inr)}, rating {runner_up.rating}/5 "
                f"({runner_up.monthly_demo_sales} monthly demo units)"
            )
        lines.append(
            "\nNote: Popularity figures are synthetic demo metrics, not live sales."
        )
        return BusinessQueryResponse(
            answer="\n".join(lines),
            products=tuple(ranked[:3]),
            active_product_id=top.id,
            suggested_followups=(
                f"What is the price of {top.name}?",
                "Which outlet has it?",
            ),
        )

    def handle_comparison(
        self,
        *,
        product_ids: tuple[str, ...] = (),
    ) -> BusinessQueryResponse:
        all_products = self.repository.list_products()
        selected = [
            p for pid in product_ids if (p := self._product_by_any(pid)) is not None
        ]
        if len(selected) < 2:
            selected = [
                p
                for p in all_products
                if p.id
                in {
                    "original_cold_brew",
                    "instant_coffee_classic",
                    "whole_coffee_beans",
                }
            ]
        lines = ["Comparison across Daily Brew's synthetic demo catalogue:"]
        for p in selected:
            caff = (
                f"~{p.caffeine_mg} mg per {p.caffeine_serving_size}"
                if p.caffeine_mg is not None and p.caffeine_serving_size
                else "caffeine unlisted"
            )
            lines.append(
                f"- {p.name} ({p.size}) — {format_inr(p.price_inr)}, "
                f"{_AVAILABILITY_LABELS[p.availability]}, {caff}, rating "
                f"{p.rating}/5. Prep: {p.preparation_method}"
            )
        return BusinessQueryResponse(
            answer="\n".join(lines),
            products=tuple(selected),
            suggested_followups=(
                "Best coffee under ₹200",
                "Which one should I buy?",
            ),
        )

    def handle_recommendation(
        self,
        *,
        preparation_preference: str = "unknown",
        temperature_preference: str = "unknown",
        budget_inr: float | None = None,
        product_id: str | None = None,
        beginner: bool = False,
    ) -> BusinessQueryResponse:
        target = self._product_by_any(product_id)
        if (
            target is not None
            and preparation_preference == "unknown"
            and (temperature_preference == "unknown")
        ):
            if target.availability == "out_of_stock":
                alts = self.repository.list_products(
                    category=target.category, in_stock_only=True
                )
                alt = (
                    alts[0]
                    if alts
                    else self.repository.list_products(in_stock_only=True)[0]
                )
                return BusinessQueryResponse(
                    answer=(
                        f"{target.name} ({format_inr(target.price_inr)}) is currently "
                        f"out of stock in our demo inventory. Closest in-stock option: "
                        f"{alt.name} ({alt.size}) at {format_inr(alt.price_inr)}."
                    ),
                    products=(target, alt),
                    active_product_id=alt.id,
                )
            avail = _AVAILABILITY_LABELS[target.availability]
            return BusinessQueryResponse(
                answer=(
                    f"Based on our demo catalogue, {target.name} ({target.size}) is "
                    f"{format_inr(target.price_inr)} ({avail}, "
                    f"rating {target.rating}/5): {target.preparation_method}"
                ),
                products=(target,),
                active_product_id=target.id,
                suggested_followups=(
                    "What is its price?",
                    "Which outlet has it?",
                ),
            )

        # Follow guided cold-coffee flow if temp is cold without prep.
        if temperature_preference == "cold" and preparation_preference == "unknown":
            return BusinessQueryResponse(
                answer=(
                    "Great! Do you prefer ready-to-drink cold brew or making cold "
                    "brew at home?"
                ),
                pending_question="preparation",
                suggested_followups=("Ready to drink", "Making it at home"),
            )

        if preparation_preference == "ready_to_drink" or (
            temperature_preference == "cold"
            and preparation_preference == "ready_to_drink"
        ):
            candidates = self.repository.list_products(
                category="cold_brew",
                max_price_inr=budget_inr,
                in_stock_only=True,
                order_by_popularity=True,
            )
            chosen = (
                candidates[0]
                if candidates
                else self.repository.get_product("original_cold_brew")
            )
            assert chosen is not None
            avail = _AVAILABILITY_LABELS[chosen.availability].lower()
            return BusinessQueryResponse(
                answer=(
                    f"Our {chosen.name} ({chosen.size}, "
                    f"{format_inr(chosen.price_inr)}) is ready to drink—"
                    f"{avail} and rated {chosen.rating}/5 in demo data. "
                    f"{chosen.preparation_method}"
                ),
                products=(chosen,),
                active_product_id=chosen.id,
                suggested_followups=(
                    "What is its price?",
                    "Which outlet has it?",
                ),
            )

        if preparation_preference == "home_brewing":
            beans = self.repository.get_product("whole_coffee_beans")
            assert beans is not None
            return BusinessQueryResponse(
                answer=(
                    f"For brewing at home, {beans.name} ({beans.size}, "
                    f"{format_inr(beans.price_inr)}) lets you grind fresh for French "
                    "press (coarse) or drip (medium). Or for homemade cold brew, mix "
                    "1 part coarse-ground coffee with 8 parts cold water for "
                    "12–16 hours."
                ),
                products=(beans,),
                active_product_id=beans.id,
                suggested_followups=("Where can I buy Whole Coffee Beans?",),
            )

        if temperature_preference == "hot" or preparation_preference == "quick":
            if (
                preparation_preference == "quick"
                and temperature_preference == "unknown"
            ):
                instant = self.repository.get_product("instant_coffee_classic")
                cb = self.repository.get_product("original_cold_brew")
                assert instant is not None and cb is not None
                if beginner:
                    cb_price = format_inr(cb.price_inr)
                    return BusinessQueryResponse(
                        answer=(
                            f"For beginners wanting easy prep, {instant.name} "
                            f"({format_inr(instant.price_inr)}) dissolves in hot water "
                            f"without a filter, while {cb.name} ({cb_price}) "
                            "is ready to drink chilled. Which do you prefer—"
                            "hot or cold?"
                        ),
                        products=(instant, cb),
                        pending_question="temperature",
                        suggested_followups=("Hot coffee", "Cold coffee"),
                    )
                cb_price = format_inr(cb.price_inr)
                return BusinessQueryResponse(
                    answer=(
                        f"For quick, hassle-free coffee, {instant.name} "
                        f"({format_inr(instant.price_inr)}) dissolves in hot water "
                        f"with no filter needed, and {cb.name} ({cb_price}) "
                        "is ready to drink chilled.\n\nWould you prefer hot or cold?"
                    ),
                    products=(instant, cb),
                    pending_question="temperature",
                    suggested_followups=("Hot coffee", "Cold coffee"),
                )
            instant = self.repository.get_product("instant_coffee_classic")
            assert instant is not None
            return BusinessQueryResponse(
                answer=(
                    f"For quick hot coffee, {instant.name} ({instant.size}) at "
                    f"{format_inr(instant.price_inr)} is in stock—dissolve granules in "
                    "hot water and stir, no filter required (~60 mg caffeine per cup)."
                ),
                products=(instant,),
                active_product_id=instant.id,
                suggested_followups=(
                    "Do you have anything cheaper?",
                    "Which outlet has it?",
                ),
            )

        # Open-ended recommendation ("Which coffee is best?" / "Which should I buy?")
        top_available = self.repository.list_products(
            max_price_inr=budget_inr, in_stock_only=True, order_by_popularity=True
        )
        top = top_available[0]
        second = top_available[1] if len(top_available) > 1 else None
        return BusinessQueryResponse(
            answer=(
                f"In our demo catalogue, {top.name} ({top.size}, "
                f"{format_inr(top.price_inr)}, rating {top.rating}/5) is top-rated for "
                "ready-to-drink chilled coffee"
                + (
                    f", while {second.name} ({format_inr(second.price_inr)}) is great "
                    "for quick hot cups"
                    if second
                    else ""
                )
                + ". Do you prefer quick hot coffee, ready-to-drink cold brew, "
                "or home brewing?"
            ),
            products=tuple(top_available[:3]),
            pending_question="preparation",
            suggested_followups=("Ready to drink cold brew", "Quick hot coffee"),
        )

    def handle_outlet_query(
        self,
        *,
        outlet_id: str | None = None,
        product_id: str | None = None,
        city: str | None = None,
        asking_hours: bool = False,
        asking_inventory: bool = False,
    ) -> BusinessQueryResponse:
        resolved_outlet = self._outlet_by_any(outlet_id)
        resolved_product = self._product_by_any(product_id)

        if city and not resolved_outlet:
            city_outlets = self.repository.list_outlets(city=city)
            if city_outlets:
                names = ", ".join(f"{o.name} ({o.opening_hours})" for o in city_outlets)
                return BusinessQueryResponse(
                    answer=(
                        f"Demo outlets in {city.title()}: {names}. "
                        "Note: these are fictional demo locations."
                    ),
                    outlets=tuple(city_outlets),
                )

        if resolved_outlet is not None and resolved_product is not None:
            avail_list = self.repository.get_product_outlet_availability(
                resolved_product.id, outlet_id=resolved_outlet.outlet_id
            )
            if avail_list:
                v: OutletAvailabilityView = avail_list[0]
                if v.stock_quantity > 0:
                    prod_price = format_inr(resolved_product.price_inr)
                    avail = _AVAILABILITY_LABELS[v.availability]
                    msg = (
                        f"{resolved_outlet.name} has {resolved_product.name} "
                        f"({resolved_product.size}, {prod_price}) "
                        f"in our demo inventory ({avail}: {v.stock_quantity} units; "
                        f"hours: {resolved_outlet.opening_hours})."
                    )
                else:
                    other_stocked = [
                        item
                        for item in self.repository.get_product_outlet_availability(
                            resolved_product.id
                        )
                        if item.stock_quantity > 0
                    ]
                    other_note = (
                        " Available at: "
                        + ", ".join(
                            f"{item.outlet.name} ({item.stock_quantity})"
                            for item in other_stocked
                        )
                        + "."
                        if other_stocked
                        else " It is currently out of stock across all demo outlets."
                    )
                    msg = (
                        f"{resolved_product.name} is currently out of stock at "
                        f"{resolved_outlet.name} (demo inventory).{other_note}"
                    )
                return BusinessQueryResponse(
                    answer=msg,
                    products=(resolved_product,),
                    outlets=(resolved_outlet,),
                    active_product_id=resolved_product.id,
                    active_outlet_id=resolved_outlet.outlet_id,
                )

        if (
            asking_inventory
            and resolved_product is not None
            and resolved_outlet is None
        ):
            views = self.repository.get_product_outlet_availability(resolved_product.id)
            in_stock = [v.outlet for v in views if v.stock_quantity > 0]
            if not in_stock:
                return BusinessQueryResponse(
                    answer=(
                        f"{resolved_product.name} is currently out of stock across all "
                        "three fictional demo outlets (Ahmedabad Central, Ahmedabad "
                        "Satellite, and Gandhinagar)."
                    ),
                    products=(resolved_product,),
                    active_product_id=resolved_product.id,
                )
            return BusinessQueryResponse(
                answer=(
                    "Which Ahmedabad or Gandhinagar outlet would you prefer—Daily Brew "
                    "Ahmedabad Central, Daily Brew Ahmedabad Satellite, or Daily Brew "
                    "Gandhinagar?"
                ),
                products=(resolved_product,),
                outlets=tuple(in_stock),
                active_product_id=resolved_product.id,
                pending_question="outlet",
                suggested_followups=(
                    "Daily Brew Ahmedabad Central",
                    "Daily Brew Ahmedabad Satellite",
                    "Daily Brew Gandhinagar",
                ),
            )

        if resolved_outlet is not None:
            msg = (
                f"{resolved_outlet.name} ({resolved_outlet.locality}) is open "
                f"{resolved_outlet.opening_hours}. {resolved_outlet.demo_address}."
                if asking_hours
                else f"{resolved_outlet.name} — {resolved_outlet.demo_address}. "
                f"Hours: {resolved_outlet.opening_hours}."
            )
            return BusinessQueryResponse(
                answer=msg,
                outlets=(resolved_outlet,),
                active_outlet_id=resolved_outlet.outlet_id,
            )

        outlets = self.repository.list_outlets()
        lines = [
            "Daily Brew's three fictional demonstration outlets "
            "(not real retail stores):"
        ]
        for o in outlets:
            lines.append(
                f"- {o.name} ({o.locality}): {o.opening_hours} · {o.demo_address}"
            )
        return BusinessQueryResponse(
            answer="\n".join(lines),
            outlets=tuple(outlets),
            suggested_followups=(
                "Ahmedabad Central hours",
                "Check Original Cold Brew stock at Central",
            ),
        )

    def handle_offers_query(
        self,
        question: str,
        *,
        product_id: str | None = None,
        as_of: datetime | None = None,
    ) -> BusinessQueryResponse:
        active_offers = self.repository.list_offers(include_expired=False, as_of=as_of)
        code_match = re.search(r"\b([A-Z]{3,12}\d{1,4})\b", question.upper())
        target_product = self._product_by_any(product_id)

        if code_match:
            code = code_match.group(1)
            qty_match = re.search(r"\b(\d+)\b", question)
            qty = (
                int(qty_match.group(1))
                if qty_match and int(qty_match.group(1)) <= 10
                else 2
            )
            subtotal = (
                target_product.price_inr * qty if target_product is not None else 300.0
            )
            pids = [target_product.id] if target_product else []
            ev = self.repository.evaluate_offer(
                code, product_ids=pids, subtotal_inr=subtotal, as_of=as_of
            )
            if ev is None:
                return BusinessQueryResponse(
                    answer=(
                        f"Promo code {code} was not found in our active demo offers."
                    )
                )
            if ev.expired or not ev.eligible:
                active_codes = ", ".join(o.code for o in active_offers)
                return BusinessQueryResponse(
                    answer=(
                        f"{ev.reason} Currently active demo offers: {active_codes}."
                    )
                )
            return BusinessQueryResponse(
                answer=(
                    f"{ev.reason} On an example subtotal of {format_inr(subtotal)}, "
                    f"it saves {format_inr(ev.discount_inr)} (estimated total "
                    f"{format_inr(ev.final_total_inr)})."
                ),
                products=(target_product,) if target_product else (),
            )

        if not active_offers:
            return BusinessQueryResponse(
                answer="No active demo promotional offers are currently available."
            )
        lines = ["Active fictional demo offers at Daily Brew:"]
        for o in active_offers:
            lines.append(
                f"- Code {o.code}: {o.title} — {o.description} ({o.eligibility})"
            )
        return BusinessQueryResponse(
            answer="\n".join(lines),
            suggested_followups=("Check BREW15 eligibility",),
        )
