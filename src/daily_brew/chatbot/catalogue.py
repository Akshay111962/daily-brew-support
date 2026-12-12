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
    r"\b(?:ke\s+(?:andar|neeche|niche)|se\s+kam)\b|"
    r"\b\d+(?:\.\d+)?\s*(?:₹|rs\.?|inr|rupees?)?\s*\btak\b)",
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
                "Our current catalogue doesn't include verified prices; please "
                "contact our support team for current pricing."
            )
        return (
            "Please share a valid positive budget in INR (for example, ₹200) so I can "
            "check matching Daily Brew options for you."
        )

    if parsed.status == "ambiguous" or parsed.amount_inr is None:
        if not catalogue.has_verified_prices:
            if parsed.reason == "missing_price_query":
                return (
                    "Our current catalogue doesn't include verified prices. I can "
                    "still explain the differences between our documented coffee "
                    "options, or you can contact our support team for current pricing."
                )
            return (
                "Our current catalogue doesn't include verified prices. I can still "
                "explain the differences between our documented coffee options—please "
                "share your INR budget or contact our support team for current pricing."
            )
        return (
            "Sure! Please share your maximum budget in INR (for example, under ₹200) "
            "and I can list matching verified Daily Brew options."
        )

    budget_label = format_inr(parsed.amount_inr)
    if not catalogue.has_verified_prices:
        return (
            f"I'd love to help you find coffee under {budget_label}! However, our "
            "current catalogue doesn't include verified prices, so I don't want to "
            "recommend a price inaccurately. I can still explain the differences "
            "between our documented coffee options, or you can contact our support "
            "team for current pricing."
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


def build_product_list_response(
    catalogue: ProductCatalogue,
    *,
    hinglish: bool = False,
) -> str:
    """Return a concise overview of Daily Brew's 3 documented coffee categories."""
    _ = catalogue
    if hinglish:
        return (
            "Daily Brew ke paas teen documented coffee options hain:\n\n"
            "1. Original bottled cold brew — Ready to drink hai; chilled serve "
            "karein (seedha ya ice ke saath, milk ya dilution optional) aur ismein "
            "lagbhag 150 mg caffeine per 200 ml bottle hoti hai.\n"
            "2. Instant coffee — Granules ko hot water mein dissolve karke stir "
            "karein (filter ki zaroorat nahi), aur ek cup mein lagbhag 60 mg "
            "caffeine hoti hai.\n"
            "3. Whole coffee beans — Brewing se pehle fresh grind karein (French "
            "press ke liye coarse grind, drip brewing ke liye medium grind).\n\n"
            "Kya aap inmein se kisi ek ke baare mein jaanna chahte hain, ya main "
            "aapki preference ke hisaab se choose karne mein madad karun?"
        )
    return (
        "Here are Daily Brew's three documented coffee options:\n\n"
        "- Original bottled cold brew: Ready to drink. Serve chilled, straight or "
        "over ice, with optional milk or dilution (about 150 mg caffeine per 200 ml "
        "bottle).\n"
        "- Instant coffee: Dissolve the granules in hot water and stir (no filter "
        "needed; about 60 mg caffeine per cup).\n"
        "- Whole coffee beans: Grind fresh before brewing (coarse grind for a French "
        "press and medium grind for a drip brewer).\n\n"
        "Verified prices, package sizes, and flavor variants aren't documented here. "
        "Would you like more details on one of these, or help choosing based on how "
        "you prefer your coffee?"
    )


def build_product_comparison_response(
    catalogue: ProductCatalogue,
    *,
    hinglish: bool = False,
) -> str:
    """Compare Daily Brew's documented coffee options along verified dimensions."""
    _ = catalogue
    if hinglish:
        return (
            "Daily Brew ke teen documented options ka comparison:\n\n"
            "- Original bottled cold brew: Ready to drink, chilled (seedha ya ice ke "
            "saath, milk/dilution optional), coffee aur water se bana, lagbhag 150 mg "
            "caffeine per 200 ml bottle, 2–6°C fridge mein rakhein aur kholne ke 7 "
            "din ke andar finish karein.\n"
            "- Instant coffee: Hot water mein dissolve karke stir karein (no filter "
            "needed), lagbhag 60 mg caffeine per cup, aur jar ko tightly closed "
            "rakhein with a dry spoon.\n"
            "- Whole coffee beans: Brewing se pehle fresh grind karein (French press "
            "coarse, drip medium), airtight container mein sunlight se door rakhein "
            "aur opening ke 4 weeks mein use karein (beans ka caffeine per serving "
            "documented nahi hai).\n\n"
            "Agar aap batayein ki aapko quick prep, ready-to-drink, ya home brewing "
            "pasand hai, toh main aapko best match suggest kar sakta hoon."
        )
    return (
        "Here is an objective comparison of Daily Brew's documented coffee options:\n\n"
        "- Original bottled cold brew: Ready to drink, served chilled straight or "
        "over ice (optional milk or dilution); coffee and water; about 150 mg "
        "caffeine per 200 ml bottle; keep refrigerated at 2–6°C and finish within "
        "7 days of opening.\n"
        "- Instant coffee: Dissolve granules in hot water and stir (no filter "
        "needed); about 60 mg caffeine per cup; keep the jar tightly closed using a "
        "dry spoon.\n"
        "- Whole coffee beans: Grind fresh before brewing (coarse for French press, "
        "medium for drip); store in an airtight container away from sunlight and use "
        "within 4 weeks of opening (caffeine per serving is not documented here).\n\n"
        "Do you prefer quick preparation, ready-to-drink coffee, or brewing at home?"
    )


def build_popularity_response(
    catalogue: ProductCatalogue,
    *,
    preparation_preference: str = "unknown",
    temperature_preference: str = "unknown",
    product_preference: str = "unknown",
    hinglish: bool = False,
) -> str:
    """Respond honestly when popularity/sales data is unavailable and guide choice."""
    _ = catalogue
    if (
        preparation_preference != "unknown"
        or temperature_preference != "unknown"
        or product_preference != "unknown"
    ):
        rec = build_guided_recommendation_response(
            catalogue,
            preparation_preference=preparation_preference,
            temperature_preference=temperature_preference,
            product_preference=product_preference,
            hinglish=hinglish,
        )
        prefix = (
            "We don't currently track verified popularity or sales data, so I can't "
            "name a most famous option. Based on the preference you shared:\n\n"
        )
        return prefix + rec

    if hinglish:
        return (
            "Humare paas verified popularity ya sales data abhi available nahi hai, "
            "isliye main sabse famous option nahi bata sakta. Lekin main aapki "
            "preference ke hisaab se choose karne mein madad kar sakta hoon!\n\n"
            "Aapke liye kya sabse zaroori hai?\n"
            "- Quick preparation\n"
            "- Ready-to-drink coffee\n"
            "- Brewing coffee at home"
        )
    return (
        "We don't currently track verified popularity information, so I can't name "
        "a most famous coffee, but I can help you choose based on how you prefer "
        "your coffee.\n\n"
        "What matters most to you?\n"
        "- Quick preparation\n"
        "- Ready-to-drink coffee\n"
        "- Brewing coffee at home"
    )


def build_guided_recommendation_response(
    catalogue: ProductCatalogue,
    *,
    preparation_preference: str = "unknown",
    temperature_preference: str = "unknown",
    product_preference: str = "unknown",
    is_switch: bool = False,
    hinglish: bool = False,
) -> str:
    """Interactive one-question-at-a-time recommendation strictly grounded in KB."""
    _ = catalogue
    if product_preference == "coffee_beans":
        intro = "Got it—let's focus on Whole coffee beans. " if is_switch else ""
        return (
            f"{intro}Whole coffee beans are our documented option for brewing fresh "
            "at home: grind them just before brewing (coarse grind for a French press, "
            "medium grind for a drip brewer). Store them in an airtight container "
            "away from sunlight and use within 4 weeks of opening."
        )

    if preparation_preference == "home_brewing" and temperature_preference == "cold":
        return (
            "For cold coffee brewed at home, Daily Brew documents making cold brew by "
            "mixing 1 part coarse-ground coffee with 8 parts cold water, steeping in "
            "the fridge for 12–16 hours, then straining. With whole coffee beans, use "
            "a coarse grind for French press or medium for drip, and store beans "
            "airtight away from sunlight for up to 4 weeks."
        )

    if preparation_preference == "home_brewing" and temperature_preference == "unknown":
        return (
            "For brewing at home, Whole coffee beans let you grind fresh before "
            "brewing (coarse for French press, medium for drip), stored in an "
            "airtight container away from sunlight for up to 4 weeks. For homemade "
            "cold brew, mix 1 part coarse-ground coffee with 8 parts cold water, "
            "steep in the fridge for 12–16 hours, and strain.\n\n"
            "Would you prefer hot brewing or homemade cold brew?"
        )

    if (
        temperature_preference == "cold"
        or preparation_preference == "ready_to_drink"
        or product_preference == "cold_brew"
    ):
        intro = "Got it—switching to Original bottled cold brew. " if is_switch else ""
        return (
            f"{intro}Original bottled cold brew would be the documented match for "
            "you. It's ready to drink (coffee and water): serve chilled, straight "
            "or over ice, with milk or dilution optional, and has about 150 mg "
            "caffeine per 200 ml bottle. Keep it refrigerated at 2–6°C and finish "
            "within 7 days of opening."
        )

    if temperature_preference == "hot" or product_preference == "instant_coffee":
        intro = "Got it—switching to Instant coffee. " if is_switch else ""
        return (
            f"{intro}Instant coffee would be the documented option that matches your "
            "preference. You can prepare it easily by dissolving the granules in hot "
            "water and stirring, without a filter (about 60 mg caffeine per cup). "
            "Keep the jar tightly closed and use a dry spoon."
        )

    if preparation_preference == "quick":
        if hinglish:
            return (
                "Great! Agar aap quick preparation chahte hain, toh Instant coffee "
                "aasaan hai: bas granules ko hot water mein dissolve karke stir "
                "karein (filter ki zaroorat nahi). Aur agar aapko pehle se ready "
                "option chahiye, toh Original bottled cold brew ready to drink hai.\n\n"
                "Kya aap hot coffee prefer karenge ya ready-to-drink cold coffee?"
            )
        return (
            "Great! If you prefer quick preparation, instant coffee is easy: just "
            "dissolve the granules in hot water and stir (no filter needed). If you "
            "prefer something already prepared, Original bottled cold brew is ready "
            "to drink.\n\n"
            "Would you prefer hot coffee or ready-to-drink cold coffee?"
        )

    if temperature_preference == "either":
        return (
            "Since you're open to hot or cold, here are the two ready/quick "
            "documented options:\n"
            "- Instant coffee: dissolve granules in hot water (no filter needed; "
            "about 60 mg caffeine per cup).\n"
            "- Original bottled cold brew: ready to drink chilled, straight or over "
            "ice (optional milk or dilution; about 150 mg caffeine per 200 ml "
            "bottle).\n"
            "Or, if you enjoy brewing fresh, Whole coffee beans work for French "
            "press (coarse) or drip (medium).\n\n"
            "Would you rather have quick preparation or something ready to drink?"
        )

    if hinglish:
        return (
            "Main aapki preference ke hisaab se choose karne mein madad kar sakta "
            "hoon! Daily Brew ke documented options alag-alag needs ke liye hain:\n"
            "- Quick hot coffee: Instant coffee (hot water mein dissolve karein, "
            "no filter needed)\n"
            "- Ready-to-drink chilled: Original bottled cold brew (straight ya ice "
            "ke saath)\n"
            "- Home brewing: Whole coffee beans (French press ke liye coarse, drip "
            "ke liye medium grind)\n\n"
            "Aapko quick preparation, ready-to-drink coffee, ya home brewing "
            "mein se kya zyada pasand hai?"
        )
    return (
        "I can help you choose based on what matters most to you:\n"
        "- Quick preparation: Instant coffee (dissolve granules in hot water, no "
        "filter needed)\n"
        "- Ready-to-drink coffee: Original bottled cold brew (serve chilled, "
        "straight or over ice)\n"
        "- Brewing coffee at home: Whole coffee beans (coarse grind for French "
        "press, medium for drip)\n\n"
        "Which of those sounds closest to what you're looking for?"
    )
