from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, TypeAdapter

from daily_brew.chatbot.knowledge import Entry

ProductCategory = Literal["cold_brew", "instant_coffee", "coffee_beans"]
DEFAULT_KB_PATH = Path("kb/entries.json")

_BUDGET_CUES_RE = re.compile(
    r"(?:\b(?:under|below|within|budget|upto|up\s+to|max(?:imum)?|less\s+than|"
    r"cheap(?:est)?|affordable|rs\.?|inr|rupees?)\b|₹|"
    r"\b(?:ke\s+(?:andar|neeche|niche)|se\s+kam|tak)\b)",
    flags=re.IGNORECASE,
)
_NEGATIVE_AMOUNT_RE = re.compile(
    r"(?:₹|rs\.?|inr|under|below|within|budget(?:\s+of)?)\s*-\s*\d+",
    flags=re.IGNORECASE,
)
_RANGE_BUDGET_RE = re.compile(
    r"(?:\bbetween\s+(?:₹|rs\.?|inr)?\s*\d+(?:\.\d+)?\s+(?:and|to)\s+"
    r"(?:₹|rs\.?|inr)?\s*\d+|"
    r"\b\d+(?:\.\d+)?\s*(?:-|to|or)\s*(?:₹|rs\.?|inr)?\s*\d+\b)",
    flags=re.IGNORECASE,
)
_AMOUNT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"(?:under|below|within|less\s+than|upto|up\s+to|max(?:imum)?(?:\s+of)?|"
        r"budget(?:\s+of)?)\s*(?:rs\.?|inr|₹)?\s*(\d+(?:\.\d+)?)\b",
        flags=re.IGNORECASE,
    ),
    re.compile(
        r"(?:₹|rs\.?|inr)\s*(\d+(?:\.\d+)?)\b",
        flags=re.IGNORECASE,
    ),
    re.compile(
        r"\b(\d+(?:\.\d+)?)\s*(?:rupees?|rs\.?|inr)\b",
        flags=re.IGNORECASE,
    ),
    re.compile(
        r"\b(\d+(?:\.\d+)?)\s*(?:₹|rs\.?|inr|rupees?)?\s*"
        r"(?:ke\s+(?:andar|neeche|niche)|tak|se\s+kam|or\s+less|or\s+under)\b",
        flags=re.IGNORECASE,
    ),
)


class ProductCatalogEntry(BaseModel):
    sku: str = Field(min_length=1)
    name: str = Field(min_length=1)
    category: ProductCategory
    short_description: str = Field(min_length=1)
    price_inr: float | None = Field(default=None, ge=0)
    caffeine_note: str | None = None
    serving_size: str | None = None
    product_url: str | None = None
    source: Literal["kb", "catalogue"] = "kb"


class BudgetParseResult(BaseModel):
    status: Literal["none", "parsed", "ambiguous", "invalid"]
    amount_inr: float | None = None
    reason: str | None = None


def format_inr(amount: float) -> str:
    if amount.is_integer():
        return f"₹{int(amount)}"
    return f"₹{amount:.2f}"


def extract_budget_inr(text: str) -> BudgetParseResult:
    """Extract and normalize an INR customer budget without inventing numbers."""
    stripped = text.strip()
    if not stripped:
        return BudgetParseResult(status="none")

    has_budget_cue = bool(_BUDGET_CUES_RE.search(stripped))
    if not has_budget_cue:
        return BudgetParseResult(status="none")

    if _NEGATIVE_AMOUNT_RE.search(stripped):
        return BudgetParseResult(
            status="invalid",
            reason="Budget must be a positive INR amount.",
        )

    if _RANGE_BUDGET_RE.search(stripped):
        return BudgetParseResult(
            status="ambiguous",
            reason="Budget range or multiple candidate amounts require clarification.",
        )

    matches: list[float] = []
    seen_strings: set[str] = set()
    for pattern in _AMOUNT_PATTERNS:
        for m in pattern.finditer(stripped):
            raw_num = m.group(1)
            val = float(raw_num)
            if raw_num not in seen_strings:
                seen_strings.add(raw_num)
                matches.append(val)

    if not matches:
        return BudgetParseResult(
            status="ambiguous",
            reason="Budget query does not specify a numeric INR amount.",
        )
    if len(set(matches)) > 1:
        return BudgetParseResult(
            status="ambiguous",
            reason="Multiple candidate budget amounts provided.",
        )

    amount = matches[0]
    if amount <= 0:
        return BudgetParseResult(
            status="invalid",
            reason="Budget must be greater than zero.",
        )
    return BudgetParseResult(status="parsed", amount_inr=amount)


class ProductCatalogue:
    """Ground-truth catalogue interface distinguishing KB info from priced SKUs."""

    def __init__(
        self, entries: tuple[ProductCatalogEntry, ...] | list[ProductCatalogEntry]
    ):
        self.entries: tuple[ProductCatalogEntry, ...] = tuple(entries)

    @property
    def has_verified_prices(self) -> bool:
        return any(entry.price_inr is not None for entry in self.entries)

    @classmethod
    def from_kb(cls, kb_path: Path = DEFAULT_KB_PATH) -> ProductCatalogue:
        """Build the unpriced 3-product catalogue strictly from kb/entries.json."""
        kb_entries = TypeAdapter(list[Entry]).validate_json(kb_path.read_bytes())
        by_id = {entry.id: entry for entry in kb_entries}
        items: list[ProductCatalogEntry] = []

        if "KB-008" in by_id and "KB-009" in by_id:
            items.append(
                ProductCatalogEntry(
                    sku="DB-KB-COLD-BREW",
                    name="Original bottled cold brew",
                    category="cold_brew",
                    short_description=(
                        "Ready-to-drink coffee and water. Serve chilled, straight or "
                        "over ice, with optional milk or dilution. Keep at 2–6°C and "
                        "finish within 7 days of opening."
                    ),
                    price_inr=None,
                    caffeine_note="About 150 mg caffeine per 200 ml bottle",
                    serving_size="200 ml bottle",
                    source="kb",
                )
            )
        if "KB-006" in by_id or "KB-001" in by_id:
            items.append(
                ProductCatalogEntry(
                    sku="DB-KB-BEANS",
                    name="Whole coffee beans",
                    category="coffee_beans",
                    short_description=(
                        "Grind fresh (coarse for French press, medium for drip). Store "
                        "in an airtight container away from sunlight and use within 4 "
                        "weeks of opening."
                    ),
                    price_inr=None,
                    caffeine_note=None,
                    source="kb",
                )
            )
        if "KB-007" in by_id or "KB-011" in by_id:
            items.append(
                ProductCatalogEntry(
                    sku="DB-KB-INSTANT",
                    name="Instant coffee",
                    category="instant_coffee",
                    short_description=(
                        "Dissolve granules in hot water and stir (no filter needed). "
                        "Keep the jar tightly closed and use a dry spoon."
                    ),
                    price_inr=None,
                    caffeine_note="About 60 mg caffeine per cup",
                    serving_size="1 cup",
                    source="kb",
                )
            )
        return cls(items)

    @classmethod
    def from_json(cls, path: Path) -> ProductCatalogue:
        raw = json.loads(path.read_text(encoding="utf-8"))
        entries = TypeAdapter(list[ProductCatalogEntry]).validate_python(raw)
        return cls(entries)

    def filter_by_budget(
        self,
        max_price_inr: float,
        *,
        category: ProductCategory | None = None,
    ) -> list[ProductCatalogEntry]:
        matches = [
            entry
            for entry in self.entries
            if entry.price_inr is not None
            and entry.price_inr <= max_price_inr
            and (category is None or entry.category == category)
        ]
        matches.sort(key=lambda item: (item.price_inr or 0.0, item.name.lower()))
        return matches

    def by_category(self, category: ProductCategory) -> list[ProductCatalogEntry]:
        return [entry for entry in self.entries if entry.category == category]


def build_budget_response(
    catalogue: ProductCatalogue,
    parsed: BudgetParseResult,
    *,
    category: ProductCategory | None = None,
) -> str:
    """Format an honest, grounded response for a budget query."""
    if parsed.status == "invalid":
        if not catalogue.has_verified_prices:
            return (
                "Please share a valid positive budget in INR (for example, ₹200). "
                "Note that our current product information does not include verified "
                "prices, so please contact our support team for current pricing."
            )
        return (
            "Please share a valid positive budget in INR (for example, ₹200) so I can "
            "check matching Daily Brew options for you."
        )

    if parsed.status == "ambiguous" or parsed.amount_inr is None:
        if not catalogue.has_verified_prices:
            return (
                "I'd love to help with coffee options in your budget! However, our "
                "current product information doesn't include verified prices, so I "
                "don't want to recommend something inaccurately. Please share your INR "
                "budget or contact our support team for current pricing."
            )
        return (
            "Sure! Please share your maximum budget in INR (for example, under ₹200) "
            "and I can list matching verified Daily Brew options."
        )

    budget_label = format_inr(parsed.amount_inr)
    if not catalogue.has_verified_prices:
        return (
            f"I'd love to help you find coffee under {budget_label}! However, our "
            "current product information doesn't include verified prices, so I don't "
            "want to recommend something inaccurately. Please contact our support team "
            "for current pricing."
        )

    matches = catalogue.filter_by_budget(parsed.amount_inr, category=category)
    if not matches:
        priced = [e.price_inr for e in catalogue.entries if e.price_inr is not None]
        lowest = format_inr(min(priced)) if priced else None
        extra = (
            f" Verified catalogue options currently start at {lowest}."
            if lowest is not None
            else ""
        )
        return (
            f"We don't have a verified product priced at or under {budget_label} in "
            f"our current catalogue.{extra} Please contact our support team if you'd "
            "like help exploring available options."
        )

    lines = [f"Here are Daily Brew options priced at or under {budget_label}:"]
    for item in matches:
        assert item.price_inr is not None
        price_str = format_inr(item.price_inr)
        parts = [f"- {item.name} ({price_str}): {item.short_description}"]
        if item.caffeine_note:
            parts.append(f"Caffeine: {item.caffeine_note}.")
        parts.append(
            f"Why it fits: Within your {budget_label} budget based on verified pricing."
        )
        if item.product_url:
            parts.append(f"Link: {item.product_url}")
        lines.append(" ".join(parts))

    if len(matches) > 1:
        cheapest = matches[0]
        assert cheapest.price_inr is not None
        caffeine_items = [
            f"{m.name} ({m.caffeine_note})" for m in matches if m.caffeine_note
        ]
        comp = (
            f"Comparison: {cheapest.name} has the lowest verified price at "
            f"{format_inr(cheapest.price_inr)}."
        )
        if caffeine_items:
            comp += f" Documented caffeine: {'; '.join(caffeine_items)}."
        lines.append(comp)
    return "\n".join(lines)


def build_recommendation_response(
    catalogue: ProductCatalogue,
    *,
    category: ProductCategory | None = None,
) -> str:
    """Objective recommendation grounded in KB/catalogue without inventing ratings."""
    candidates = (
        catalogue.by_category(category)
        if category is not None
        else list(catalogue.entries)
    )
    if not candidates:
        return (
            "I can help you choose between Original cold brew, Whole coffee beans, "
            "and Instant coffee. Tell me how you prefer to brew or enjoy your coffee!"
        )

    lines = [
        "Here are Daily Brew's documented coffee options based on how you like to "
        "enjoy coffee:"
    ]
    for item in candidates:
        price_part = (
            f" — {format_inr(item.price_inr)}" if item.price_inr is not None else ""
        )
        caff_part = f" ({item.caffeine_note})" if item.caffeine_note else ""
        url_part = f" Link: {item.product_url}" if item.product_url else ""
        lines.append(
            f"- {item.name}{price_part}: {item.short_description}{caff_part}{url_part}"
        )
    if not catalogue.has_verified_prices:
        lines.append(
            "Verified retail prices are not included in this product summary; contact "
            "support for current pricing."
        )
    return "\n".join(lines)
