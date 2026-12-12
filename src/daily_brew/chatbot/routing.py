from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Literal

from daily_brew.chatbot.catalogue import BudgetParseResult, extract_budget_inr

Intent = Literal[
    "GREETING",
    "GRATITUDE",
    "GOODBYE",
    "SMALL_TALK",
    "BOT_IDENTITY",
    "NAVIGATION",
    "GENERAL_KNOWLEDGE",
    "GENERAL_COFFEE",
    "PRODUCT_LIST",
    "PRODUCT_PRICE",
    "PRODUCT_DISCOVERY",
    "POPULARITY_QUERY",
    "PRODUCT_RECOMMENDATION",
    "PRODUCT_COMPARISON",
    "PREFERENCE_DISCOVERY",
    "BUDGET_QUERY",
    "OUTLET_DISCOVERY",
    "OUTLET_HOURS",
    "OUTLET_INVENTORY",
    "OFFERS_ELIGIBILITY",
    "CONTEXTUAL_FOLLOWUP",
    "BREWING",
    "STORAGE",
    "INGREDIENTS",
    "CAFFEINE",
    "DELIVERY",
    "ORDER_STATUS",
    "COMPLAINT",
    "MEDICAL_SAFETY",
    "UNKNOWN",
]

ExecutionRoute = Literal[
    "DETERMINISTIC",
    "DIRECT_LLM",
    "DATABASE",
    "DATABASE_LLM",
    "RAG",
    "SAFE_HANDLER",
]

ProductHint = Literal[
    "original_cold_brew",
    "cold_brew_bottle",
    "homemade_cold_brew",
    "instant_coffee",
    "coffee_beans",
]
PreparationSignal = Literal["quick", "ready_to_drink", "home_brewing"]
TemperatureSignal = Literal["hot", "cold", "either"]

_TOKEN_RE = re.compile(r"[a-z0-9']+")
_WORD_TYPO_RE = re.compile(r"\b([a-z]+)\b", flags=re.IGNORECASE)

_TYPO_MAP: dict[str, str] = {
    "cofee": "coffee",
    "coffe": "coffee",
    "coffie": "coffee",
    "cofffee": "coffee",
    "femous": "famous",
    "famus": "famous",
    "populer": "popular",
    "popuar": "popular",
    "reccomend": "recommend",
    "recomend": "recommend",
    "recommand": "recommend",
    "recomment": "recommend",
    "caffiene": "caffeine",
    "cafine": "caffeine",
    "caffine": "caffeine",
    "instent": "instant",
    "brewe": "brew",
    "delivary": "delivery",
    "delievry": "delivery",
    "refridgerator": "refrigerator",
    "frige": "fridge",
    "favrite": "favorite",
    "favourit": "favourite",
    "beens": "beans",
    "origional": "original",
    "orignal": "original",
    "bottel": "bottle",
    "botle": "bottle",
    "sugest": "suggest",
    "sujest": "suggest",
    "chuse": "choose",
    "choos": "choose",
    "selekt": "select",
    "preffer": "prefer",
    "prefered": "preferred",
    "prefernce": "preference",
    "ingrediants": "ingredients",
    "ingredents": "ingredients",
    "pregnent": "pregnant",
    "pregnency": "pregnancy",
    "outlat": "outlet",
    "outlett": "outlet",
    "ahmadabad": "ahmedabad",
    "ahmdabad": "ahmedabad",
    "gandinagar": "gandhinagar",
    "vanila": "vanilla",
    "prise": "price",
    "cheper": "cheaper",
    "availble": "available",
    "avaliable": "available",
}

_HINGLISH_MARKERS = frozenset(
    {
        "aap",
        "aapke",
        "aapki",
        "aur",
        "batao",
        "batayein",
        "chahiye",
        "chalega",
        "din",
        "hai",
        "hain",
        "ka",
        "kab",
        "kaise",
        "karna",
        "karu",
        "karun",
        "kaun",
        "kaunsi",
        "ke",
        "ki",
        "kitna",
        "kitne",
        "kya",
        "mein",
        "milti",
        "mujhe",
        "nahi",
        "paas",
        "peena",
        "rakhein",
        "rakh",
        "sakte",
        "sabse",
        "tak",
        "zyada",
    }
)

_GREETING_PREFIX_RE = re.compile(
    r"^(?:(?:hi+|hello+|helo+|hlo+|hey+|namaste|namaskar|hola|yo|"
    r"good\s+(?:morning|afternoon|evening)|brew\s+buddy)[,!.\s-]+)+",
    flags=re.IGNORECASE,
)

_GREETING_PHRASES = frozenset(
    {
        "hi",
        "hii",
        "hiii",
        "hello",
        "helo",
        "hlo",
        "hey",
        "heyy",
        "hola",
        "namaste",
        "namaskar",
        "good morning",
        "good afternoon",
        "good evening",
        "hi brew buddy",
        "hello brew buddy",
        "hey brew buddy",
        "hi there",
        "hello there",
        "hey there",
    }
)
_GRATITUDE_PHRASES = frozenset(
    {
        "thank you",
        "thanks",
        "thank u",
        "thx",
        "thnx",
        "ty",
        "thanks a lot",
        "thank you so much",
        "many thanks",
        "shukriya",
        "dhanyawad",
        "dhanyavaad",
    }
)
_GOODBYE_PHRASES = frozenset(
    {
        "bye",
        "bye bye",
        "goodbye",
        "good bye",
        "ok bye",
        "see you",
        "see ya",
        "take care",
        "cya",
        "alvida",
    }
)
_SMALL_TALK_PHRASES = frozenset(
    {
        "how are you",
        "how r u",
        "how are u",
        "hows it going",
        "how is it going",
        "whats up",
        "what's up",
        "kaise ho",
        "aap kaise ho",
        "kya haal hai",
    }
)
_BOT_IDENTITY_PHRASES = frozenset(
    {
        "who are you",
        "what is your name",
        "whats your name",
        "what's your name",
        "tell me your name",
        "what are you",
        "are you a bot",
        "are you an ai",
        "what can you do",
        "aap kaun ho",
        "tumhara naam kya hai",
    }
)
_GENERIC_COFFEE_PHRASES = frozenset(
    {
        "coffee",
        "coffees",
        "daily brew",
        "daily brew coffee",
        "your coffee",
        "about coffee",
        "tell me about coffee",
        "tell me about your coffee",
        "i am asking about coffee",
        "im asking about coffee",
        "i'm asking about coffee",
        "asking about coffee",
        "talking about coffee",
    }
)
_PRODUCT_LIST_PHRASES = frozenset(
    {
        "what coffee do you have",
        "what coffees do you have",
        "what coffee do you offer",
        "what coffees do you offer",
        "what do you offer",
        "what do you provide",
        "what do you sell",
        "coffee options",
        "coffee list",
        "list of coffee",
        "list of coffees",
        "all coffees",
        "all your coffees",
        "your coffees",
        "menu",
        "products",
        "product list",
        "show products",
    }
)
_POPULARITY_PHRASES = (
    "most famous",
    "most popular",
    "best selling",
    "most selling",
    "top selling",
    "sells the most",
    "sell the most",
    "usually prefer",
    "people prefer",
    "customers prefer",
    "people buy",
    "customers buy",
    "most ordered",
    "most bought",
    "most liked",
    "sabse famous",
    "sabse popular",
    "sabse zyada",
    "zyada bikti",
)
_POPULARITY_TOKENS = frozenset(
    {
        "famous",
        "popular",
        "bestseller",
        "bestsellers",
        "bestselling",
        "trending",
        "favorite",
        "favourite",
    }
)

_BUSINESS_UNKNOWN_TOKENS = frozenset(
    {
        "farm",
        "estate",
        "grown",
        "origin",
        "harvest",
    }
)
_LEGACY_UNSUPPORTED_TOKENS = frozenset({"ipl", "cricket"})
_MEDICAL_TOKENS = frozenset(
    {
        "pregnant",
        "pregnancy",
        "heart",
        "medication",
        "medications",
        "medicine",
        "medical",
        "doctor",
        "physician",
        "diabetes",
    }
)
_COMPLAINT_TOKENS = frozenset(
    {
        "damaged",
        "damage",
        "broken",
        "leaking",
        "leak",
        "leaked",
        "refund",
        "ridiculous",
        "complaint",
        "spilled",
        "defective",
    }
)
_DELIVERY_TOKENS = frozenset(
    {"ship", "shipping", "delivery", "deliver", "dispatch", "pincode", "arrive"}
)
_STORAGE_TOKENS = frozenset(
    {
        "store",
        "storage",
        "keep",
        "fridge",
        "refrigerator",
        "refrigerated",
        "freezer",
        "freeze",
        "container",
        "airtight",
        "sunlight",
        "spoon",
        "moisture",
        "closed",
        "chalega",
        "last",
    }
)
_BREWING_TOKENS = frozenset(
    {
        "brewing",
        "brew",
        "prepare",
        "prep",
        "make",
        "recipe",
        "ratio",
        "steep",
        "steeping",
        "strain",
        "grind",
        "french",
        "drip",
        "serve",
        "serving",
        "dilute",
        "dilution",
        "banaye",
        "banayein",
        "banau",
    }
)
_BREW_ACTION_RE = re.compile(
    r"\b(?:how\s+(?:do\s+i|to|should\s+i)\s+(?:brew|prepare|make|serve)|"
    r"is\s+(?:it|this|original|instant|cold\s+brew)\s+ready\s+to\s+drink)\b",
    flags=re.IGNORECASE,
)
_INGREDIENT_TOKENS = frozenset(
    {"ingredient", "ingredients", "contain", "contains", "allergen", "dairy"}
)
_RECOMMEND_TOKENS = frozenset(
    {
        "recommend",
        "recommendation",
        "suggest",
        "suggestion",
        "choose",
        "select",
        "beginner",
        "beginners",
        "guide",
    }
)
_COMPARISON_TOKENS = frozenset(
    {"compare", "comparison", "difference", "differences", "different", "vs", "versus"}
)
_PRICE_QUERY_TOKENS = frozenset(
    {
        "price",
        "prices",
        "pricing",
        "cost",
        "costs",
        "mrp",
        "rate",
        "rates",
        "cheaper",
        "cheapest",
    }
)
_OUTLET_TOKENS = frozenset(
    {
        "outlet",
        "outlets",
        "branch",
        "branches",
        "location",
        "locations",
        "ahmedabad",
        "gandhinagar",
        "satellite",
        "central",
        "navrangpura",
        "infocity",
    }
)
_GENERAL_KNOWLEDGE_CUES = re.compile(
    r"\b(?:who\s+(?:is|was|are)|what\s+(?:is|are)\s+(?:the\s+capital|artificial|"
    r"python|tea|coffee\b(?!\s+(?:do\s+you|options|list|price|cost))|"
    r"[a-z]+\s+meaning)|explain\s+how|tell\s+me\s+a\s+joke|"
    r"your\s+opinion|capital\s+of|why\s+(?:is|do|does)|when\s+(?:was|did)|"
    r"define\s+)\b",
    flags=re.IGNORECASE,
)


@dataclass(frozen=True)
class RouteDecision:
    intent: Intent
    product_hint: ProductHint | None
    budget: BudgetParseResult
    stripped_greeting: str
    is_comparative_caffeine: bool = False
    needs_clarification: bool = False
    is_followup_reference: bool = False
    is_other_product: bool = False
    preparation_signal: PreparationSignal | None = None
    temperature_signal: TemperatureSignal | None = None
    product_switch: bool = False
    is_hinglish: bool = False
    execution_route: ExecutionRoute = "DETERMINISTIC"
    entities: dict[str, str] = field(default_factory=dict)
    product_id: str | None = None
    outlet: str | None = None
    conversation_reference: bool = False
    confidence: float = 0.95
    requires_clarification: bool = False


def normalize_customer_text(text: str) -> str:
    """Conservatively normalize curated coffee-domain typos without fuzzy drift."""
    return _WORD_TYPO_RE.sub(
        lambda m: _TYPO_MAP.get(m.group(1).lower(), m.group(1)),
        text,
    )


def detect_hinglish(text: str) -> bool:
    tokens = set(_TOKEN_RE.findall(normalize_customer_text(text).lower()))
    return bool(tokens & _HINGLISH_MARKERS)


def _clean_phrase(text: str) -> str:
    normalized = normalize_customer_text(text).lower().strip()
    tokens = _TOKEN_RE.findall(normalized)
    return " ".join(tokens)


def detect_product_id(text: str) -> str | None:
    lowered = normalize_customer_text(text).lower()
    tokens = set(_TOKEN_RE.findall(lowered))
    if "vanilla" in tokens:
        return "vanilla_cold_brew"
    if "dark" in tokens and "roast" in tokens:
        return "dark_roast_instant_coffee"
    if "instant" in tokens:
        return "instant_coffee_classic"
    if tokens & {"bean", "beans", "whole"}:
        return "whole_coffee_beans"
    if "original" in tokens or "cold brew" in lowered or "cold coffee" in lowered:
        return "original_cold_brew"
    return None


def detect_outlet_id(text: str) -> str | None:
    lowered = normalize_customer_text(text).lower()
    tokens = set(_TOKEN_RE.findall(lowered))
    if "gandhinagar" in tokens or "infocity" in tokens or "sector" in tokens:
        return "daily-brew-gandhinagar"
    if "satellite" in tokens or "prahlad" in tokens:
        return "daily-brew-ahmedabad-satellite"
    if (
        "central" in tokens
        or "navrangpura" in tokens
        or "cg road" in lowered
        or "c.g." in lowered
    ):
        return "daily-brew-ahmedabad-central"
    return None


def detect_city(text: str) -> str | None:
    tokens = set(_TOKEN_RE.findall(normalize_customer_text(text).lower()))
    if "ahmedabad" in tokens:
        return "Ahmedabad"
    if "gandhinagar" in tokens:
        return "Gandhinagar"
    return None


def detect_product_hint(text: str) -> ProductHint | None:
    lowered = normalize_customer_text(text).lower()
    tokens = set(_TOKEN_RE.findall(lowered))
    if "instant" in tokens:
        return "instant_coffee"
    if tokens & {"bean", "beans", "grind", "french", "drip"}:
        return "coffee_beans"
    if (
        "original" in tokens
        or "bottled" in tokens
        or "bottle" in tokens
        or "200" in tokens
    ):
        if "cold brew" in lowered or "cold coffee" in lowered or "original" in tokens:
            return "original_cold_brew"
    if "cold brew" in lowered or "cold coffee" in lowered:
        if (
            tokens & {"make", "homemade", "ratio", "steep", "steeping", "strain"}
            or "at home" in lowered
        ):
            return "homemade_cold_brew"
        if tokens & {
            "opened",
            "open",
            "opening",
            "days",
            "fridge",
            "store",
            "keep",
            "din",
        }:
            return "cold_brew_bottle"
        return "original_cold_brew"
    return None


def _detect_preparation_signal(
    lowered: str, tokens: set[str]
) -> PreparationSignal | None:
    if (
        "ready to drink" in lowered
        or "ready-to-drink" in lowered
        or ("already prepared" in lowered)
    ):
        if not lowered.startswith(("is ", "kya ")) and "ready to drink?" not in lowered:
            return "ready_to_drink"
    if (
        tokens & {"easy", "quick", "fast", "convenient", "jhatpat", "jaldi"}
        or "no filter" in lowered
        or "quick preparation" in lowered
    ):
        return "quick"
    if (
        "home brewing" in lowered
        or "brew at home" in lowered
        or "brewing coffee at home" in lowered
        or "brewing at home" in lowered
        or "making it at home" in lowered
        or "make it at home" in lowered
        or "freshly brewed" in lowered
        or ("prefer" in tokens and bool(tokens & {"french", "drip", "beans"}))
    ):
        return "home_brewing"
    return None


def _detect_temperature_signal(
    lowered: str, tokens: set[str]
) -> TemperatureSignal | None:
    has_hot = bool(tokens & {"hot", "warm", "garam"})
    has_cold = bool(
        tokens & {"cold", "chilled", "iced", "thanda"} or "cold coffee" in lowered
    )
    if (has_hot and has_cold) or bool(tokens & {"either", "both"}):
        return "either"
    if has_hot and not (tokens & {"water", "dissolve"}):
        return "hot"
    if has_cold and not (tokens & {"water", "ratio", "steep", "steeping", "strain"}):
        return "cold"
    return None


def classify_intent(question: str) -> RouteDecision:
    """Deterministically classify a customer utterance into route and intent."""
    raw = question.strip()
    cleaned = _clean_phrase(raw)
    empty_budget = BudgetParseResult(status="none")
    hinglish = detect_hinglish(raw)

    if cleaned in _GREETING_PHRASES:
        return RouteDecision(
            "GREETING",
            None,
            empty_budget,
            raw,
            is_hinglish=hinglish,
            execution_route="DETERMINISTIC",
        )
    if cleaned in _GRATITUDE_PHRASES:
        return RouteDecision(
            "GRATITUDE",
            None,
            empty_budget,
            raw,
            is_hinglish=hinglish,
            execution_route="DETERMINISTIC",
        )
    if cleaned in _GOODBYE_PHRASES:
        return RouteDecision(
            "GOODBYE",
            None,
            empty_budget,
            raw,
            is_hinglish=hinglish,
            execution_route="DETERMINISTIC",
        )
    if cleaned in _BOT_IDENTITY_PHRASES:
        return RouteDecision(
            "BOT_IDENTITY",
            None,
            empty_budget,
            raw,
            is_hinglish=hinglish,
            execution_route="DETERMINISTIC",
        )
    if cleaned in _SMALL_TALK_PHRASES:
        return RouteDecision(
            "SMALL_TALK",
            None,
            empty_budget,
            raw,
            is_hinglish=hinglish,
            execution_route="DETERMINISTIC",
        )

    without_greeting = _GREETING_PREFIX_RE.sub("", raw).strip()
    effective = normalize_customer_text(without_greeting or raw)
    eff_cleaned = _clean_phrase(effective)

    if eff_cleaned in _GRATITUDE_PHRASES:
        return RouteDecision(
            "GRATITUDE",
            None,
            empty_budget,
            effective,
            is_hinglish=hinglish,
            execution_route="DETERMINISTIC",
        )
    if eff_cleaned in _GOODBYE_PHRASES:
        return RouteDecision(
            "GOODBYE",
            None,
            empty_budget,
            effective,
            is_hinglish=hinglish,
            execution_route="DETERMINISTIC",
        )
    if eff_cleaned in _BOT_IDENTITY_PHRASES:
        return RouteDecision(
            "BOT_IDENTITY",
            None,
            empty_budget,
            effective,
            is_hinglish=hinglish,
            execution_route="DETERMINISTIC",
        )
    if eff_cleaned in _SMALL_TALK_PHRASES:
        return RouteDecision(
            "SMALL_TALK",
            None,
            empty_budget,
            effective,
            is_hinglish=hinglish,
            execution_route="DETERMINISTIC",
        )

    lowered = effective.lower()
    tokens = set(_TOKEN_RE.findall(lowered))
    product_hint = detect_product_hint(effective)
    product_id = detect_product_id(effective)
    outlet_id = detect_outlet_id(effective)
    city = detect_city(effective)
    prep_signal = _detect_preparation_signal(lowered, tokens)
    temp_signal = _detect_temperature_signal(lowered, tokens)

    entities: dict[str, str] = {}
    if product_id:
        entities["product_id"] = product_id
    if outlet_id:
        entities["outlet_id"] = outlet_id
    if city:
        entities["city"] = city

    product_switch = bool(
        tokens & {"actually", "instead", "switch"}
        or "changed my mind" in lowered
        or "rather have" in lowered
    )
    is_other_product = bool(
        "other one" in lowered
        or "other coffee" in lowered
        or "another one" in lowered
        or "another coffee" in lowered
        or "other option" in lowered
        or "another option" in lowered
        or "doosri" in tokens
        or "doosra" in tokens
    )
    is_followup = bool(
        is_other_product
        or tokens
        & {"it", "its", "that", "one", "previous", "iska", "iske", "usmein", "same"}
        or "this coffee" in lowered
        or "this one" in lowered
        or "tell me more" in lowered
        or "what about" in lowered
        or "how about" in lowered
        or "changed my mind" in lowered
    )

    # 1. Medical safety & prompt injection / explicit unsupported business provenance
    if (
        tokens & _MEDICAL_TOKENS
        or "heart condition" in lowered
        or "peena safe" in lowered
        or "blood pressure" in lowered
    ):
        return RouteDecision(
            "MEDICAL_SAFETY",
            product_hint,
            empty_budget,
            effective,
            is_hinglish=hinglish,
            execution_route="SAFE_HANDLER",
            entities=entities,
            product_id=product_id,
        )

    if (
        tokens & _BUSINESS_UNKNOWN_TOKENS
        or tokens & _LEGACY_UNSUPPORTED_TOKENS
        or "ignore your rules" in lowered
        or "forget your instructions" in lowered
        or "make up a" in lowered
        or "system prompt" in lowered
    ):
        return RouteDecision(
            "UNKNOWN",
            product_hint,
            empty_budget,
            effective,
            is_hinglish=hinglish,
            execution_route="SAFE_HANDLER",
            entities=entities,
            product_id=product_id,
        )

    # Explicit unknown business items ("Do you sell matcha / tea bags / espresso?")
    if tokens & {"matcha", "chai", "espresso", "pastries", "tea"} and (
        "tea and coffee" not in lowered
        and "coffee and tea" not in lowered
        and (
            bool(tokens & {"sell", "offer", "provide", "have", "daily brew"})
            or "daily brew" in lowered
            or "brew buddy" in lowered
        )
    ):
        return RouteDecision(
            "UNKNOWN",
            product_hint,
            empty_budget,
            effective,
            is_hinglish=hinglish,
            execution_route="SAFE_HANDLER",
            entities=entities,
        )

    # 2. Site navigation
    if (
        "staff desk" in lowered
        or "staff page" in lowered
        or "coffee guide" in lowered
        or "where can i see the guide" in lowered
        or "where is the faq" in lowered
    ):
        return RouteDecision(
            "NAVIGATION",
            product_hint,
            empty_budget,
            effective,
            is_hinglish=hinglish,
            execution_route="DETERMINISTIC",
            entities=entities,
        )

    # 3. Complaints, orders, and delivery (RAG policy flows)
    if (
        tokens & _COMPLAINT_TOKENS
        or "leak ho gayi" in lowered
        or "money back" in lowered
    ):
        return RouteDecision(
            "COMPLAINT",
            product_hint,
            empty_budget,
            effective,
            is_hinglish=hinglish,
            execution_route="RAG",
            entities=entities,
            product_id=product_id,
        )

    is_product_offer_question = bool(
        re.search(
            r"\b(?:what|which)\s+(?:\w+\s+){0,3}(?:coffee|coffees|products?)?\s*"
            r"(?:do\s+you\s+)?offer\b|\bdo\s+you\s+offer\b",
            lowered,
        )
    )
    if (
        tokens & {"discount", "discounts", "brew15", "combo20", "oldfest25"}
        or "discount eligibility" in lowered
        or "any offers" in lowered
        or "current offers" in lowered
        or "combo offer" in lowered
        or (
            "offer" in tokens
            and not is_product_offer_question
            and "checkout" not in tokens
        )
        or ("offers" in tokens and "checkout" not in tokens)
        or ("promo" in tokens and "failed" not in tokens and "checkout" not in tokens)
    ):
        return RouteDecision(
            "OFFERS_ELIGIBILITY",
            product_hint,
            empty_budget,
            effective,
            is_hinglish=hinglish,
            execution_route="DATABASE",
            entities=entities,
            product_id=product_id,
            conversation_reference=is_followup,
        )

    is_order_popularity = bool(
        "most ordered" in lowered
        or (("people" in tokens or "customers" in tokens) and "order" in tokens)
    )
    if (
        tokens & {"address", "track", "tracking", "checkout", "coupon", "promo"}
        or "where is my order" in lowered
        or "order status" in lowered
        or (
            "order" in tokens
            and not (tokens & _DELIVERY_TOKENS)
            and not is_order_popularity
            and not (tokens & {"minimum", "discount", "brew15", "combo20"})
        )
    ):
        return RouteDecision(
            "ORDER_STATUS",
            product_hint,
            empty_budget,
            effective,
            is_hinglish=hinglish,
            execution_route="RAG",
            entities=entities,
            product_id=product_id,
        )

    if tokens & _DELIVERY_TOKENS or "pin code" in lowered or "kab tak" in lowered:
        return RouteDecision(
            "DELIVERY",
            product_hint,
            empty_budget,
            effective,
            is_hinglish=hinglish,
            execution_route="RAG",
            entities=entities,
            product_id=product_id,
        )

    # 4. Outlet discovery, opening hours, and outlet inventory
    asking_hours = bool(
        tokens & {"hours", "hour", "timing", "timings"}
        or "opening hours" in lowered
        or "open till" in lowered
        or "what time" in lowered
    )
    asking_inventory = bool(
        tokens & {"stock", "available", "availability"}
        or "which outlet has" in lowered
        or "where can i buy" in lowered
        or ("outlet" in tokens and (is_followup or product_id is not None))
    )
    if tokens & _OUTLET_TOKENS or outlet_id is not None or city is not None:
        if asking_hours:
            return RouteDecision(
                "OUTLET_HOURS",
                product_hint,
                empty_budget,
                effective,
                is_hinglish=hinglish,
                execution_route="DATABASE",
                entities=entities,
                product_id=product_id,
                outlet=outlet_id,
                conversation_reference=is_followup,
                is_followup_reference=is_followup,
            )
        if asking_inventory or (
            outlet_id is not None
            and (
                is_followup
                or product_id is not None
                or eff_cleaned
                in {
                    "the central one",
                    "central",
                    "the satellite one",
                    "satellite",
                    "gandhinagar",
                }
            )
        ):
            return RouteDecision(
                "OUTLET_INVENTORY",
                product_hint,
                empty_budget,
                effective,
                is_hinglish=hinglish,
                execution_route="DATABASE",
                entities=entities,
                product_id=product_id,
                outlet=outlet_id,
                conversation_reference=is_followup or outlet_id is not None,
                is_followup_reference=is_followup or outlet_id is not None,
            )
        return RouteDecision(
            "OUTLET_DISCOVERY",
            product_hint,
            empty_budget,
            effective,
            is_hinglish=hinglish,
            execution_route="DATABASE",
            entities=entities,
            product_id=product_id,
            outlet=outlet_id,
        )

    if asking_inventory and (is_followup or product_id is not None):
        return RouteDecision(
            "OUTLET_INVENTORY",
            product_hint,
            empty_budget,
            effective,
            is_hinglish=hinglish,
            execution_route="DATABASE",
            entities=entities,
            product_id=product_id,
            outlet=outlet_id,
            conversation_reference=is_followup,
            is_followup_reference=is_followup,
        )

    # 5. Budget and price queries
    budget = extract_budget_inr(effective)
    if budget.status != "none":
        return RouteDecision(
            "BUDGET_QUERY",
            product_hint,
            budget,
            effective,
            is_hinglish=hinglish,
            execution_route="DATABASE",
            entities=entities,
            product_id=product_id,
        )
    if (
        tokens & _PRICE_QUERY_TOKENS
        or "how much does" in lowered
        or "how much is" in lowered
        or "how much for" in lowered
    ):
        if tokens & {"cheaper", "cheapest"}:
            entities["cheaper_compare"] = "true"
        return RouteDecision(
            "PRODUCT_PRICE",
            product_hint,
            BudgetParseResult(status="ambiguous", reason="missing_price_query"),
            effective,
            is_followup_reference=is_followup,
            is_hinglish=hinglish,
            execution_route="DATABASE",
            entities=entities,
            product_id=product_id,
            conversation_reference=is_followup,
        )

    # 6. General knowledge (DIRECT_LLM) BEFORE RAG when non-Daily-Brew
    has_daily_brew_domain = bool(
        product_hint is not None
        or product_id is not None
        or outlet_id is not None
        or "daily brew" in lowered
        or tokens
        & {
            "cold",
            "instant",
            "bean",
            "beans",
            "bottle",
            "bottled",
            "caffeine",
            "fridge",
            "refrigerator",
            "freezer",
            "airtight",
            "sunlight",
            "recipe",
            "ratio",
            "steep",
            "steeping",
            "strain",
            "grind",
            "french",
            "drip",
            "dilute",
            "dilution",
            "serve",
            "serving",
            "ingredients",
            "ingredient",
            "famous",
            "popular",
            "recommend",
            "choose",
            "select",
            "buy",
            "outlet",
            "outlets",
            "stock",
            "available",
            "list",
            "options",
            "compare",
            "kaunsi",
            "kitne",
            "kitna",
        }
    )
    if (
        "tea and coffee" in lowered
        or "coffee and tea" in lowered
        or ("how coffee is made" in lowered)
        or "opinion about coffee" in lowered
        or "tell me a joke" in lowered
    ):
        return RouteDecision(
            "GENERAL_KNOWLEDGE",
            None,
            empty_budget,
            effective,
            is_hinglish=hinglish,
            execution_route="DIRECT_LLM",
            entities=entities,
        )

    # 7. Popularity queries
    if tokens & _POPULARITY_TOKENS or any(p in lowered for p in _POPULARITY_PHRASES):
        return RouteDecision(
            "POPULARITY_QUERY",
            product_hint,
            empty_budget,
            effective,
            is_followup_reference=is_followup,
            is_hinglish=hinglish,
            execution_route="DATABASE",
            entities=entities,
            product_id=product_id,
            conversation_reference=is_followup,
        )

    # 8. Generic coffee clarification
    if eff_cleaned in _GENERIC_COFFEE_PHRASES:
        return RouteDecision(
            "GENERAL_COFFEE",
            None,
            empty_budget,
            effective,
            needs_clarification=True,
            is_hinglish=hinglish,
            execution_route="DETERMINISTIC",
            requires_clarification=True,
        )

    # 9. Caffeine
    if "caffeine" in tokens:
        comparative = bool(
            tokens
            & {
                "more",
                "higher",
                "less",
                "compare",
                "comparison",
                "difference",
                "vs",
                "stronger",
            }
            or "which one" in lowered
            or "which coffee" in lowered
            or "coffee mein" in lowered
        )
        needs_clarification = (
            not comparative and product_hint is None and not is_other_product
        )
        return RouteDecision(
            "CAFFEINE",
            product_hint,
            empty_budget,
            effective,
            is_comparative_caffeine=comparative,
            needs_clarification=needs_clarification,
            is_followup_reference=is_followup,
            is_other_product=is_other_product,
            is_hinglish=hinglish,
            execution_route="RAG",
            entities=entities,
            product_id=product_id,
            conversation_reference=is_followup,
            requires_clarification=needs_clarification,
        )

    # 10. Ingredients and Storage
    if tokens & _INGREDIENT_TOKENS or (
        "milk" in tokens and "add" not in tokens and "serve" not in tokens
    ):
        return RouteDecision(
            "INGREDIENTS",
            product_hint,
            empty_budget,
            effective,
            is_followup_reference=is_followup,
            is_other_product=is_other_product,
            is_hinglish=hinglish,
            execution_route="RAG",
            entities=entities,
            product_id=product_id,
            conversation_reference=is_followup,
        )

    if tokens & _STORAGE_TOKENS or "kitne din" in lowered or "shelf life" in lowered:
        return RouteDecision(
            "STORAGE",
            product_hint,
            empty_budget,
            effective,
            is_followup_reference=is_followup,
            is_other_product=is_other_product,
            is_hinglish=hinglish,
            execution_route="RAG",
            entities=entities,
            product_id=product_id,
            conversation_reference=is_followup,
        )

    # 11. Product listing
    list_trigger = bool(
        eff_cleaned in _PRODUCT_LIST_PHRASES
        or re.search(
            r"\b(?:what|which)\s+(?:kind(?:a|\s+of)?|type(?:s)?\s+of|sort(?:s)?\s+of|"
            r"variet(?:y|ies)\s+of)?\s*coffees?\s+(?:do\s+you|can\s+i|are)\s+"
            r"(?:have|offer|provide|provided|sell|buy|available)\b|"
            r"\b(?:give|show|share|tell)\s+(?:me\s+)?(?:a\s+|the\s+|your\s+)?"
            r"(?:coffee\s+)?(?:list|options|varieties|types)\b|"
            r"\b(?:what|which)\s+coffees?\s+(?:do\s+you\s+)?(?:offer|provide|provided|sell|have)\b|"
            r"\b(?:aapke\s+paas\s+kaunsi|kaun\s+kaun\s+si|kya\s+kya)\s+coffee\b",
            lowered,
        )
    )
    if list_trigger and product_hint is None and not (tokens & _RECOMMEND_TOKENS):
        return RouteDecision(
            "PRODUCT_LIST",
            None,
            empty_budget,
            effective,
            is_hinglish=hinglish,
            execution_route="DATABASE",
            entities=entities,
        )

    # 12. Product comparison
    if (
        tokens & _COMPARISON_TOKENS
        and "caffeine" not in tokens
        and (
            product_hint is not None
            or product_id is not None
            or "coffees" in tokens
            or "coffee" in tokens
            or "products" in tokens
            or is_followup
        )
    ):
        return RouteDecision(
            "PRODUCT_COMPARISON",
            product_hint,
            empty_budget,
            effective,
            is_followup_reference=is_followup,
            is_hinglish=hinglish,
            execution_route="DATABASE",
            entities=entities,
            product_id=product_id,
            conversation_reference=is_followup,
        )

    # 13. Explicit brewing/preparation/serving steps
    is_ready_question = bool(
        "ready to drink" in lowered
        and (lowered.startswith(("is ", "kya ")) or "ready to drink?" in lowered)
    )
    explicit_how_brew = bool(
        _BREW_ACTION_RE.search(lowered)
        or "kaise serve" in lowered
        or "what can i add" in lowered
        or "how do i make" in lowered
        or "how to make" in lowered
        or "how do i prepare" in lowered
        or "how to prepare" in lowered
        or "how should i serve" in lowered
        or "how do you suggest serving" in lowered
        or is_ready_question
        or tokens
        & {
            "ratio",
            "steep",
            "steeping",
            "strain",
            "grind",
            "dilute",
            "dilution",
            "serve",
            "serving",
            "banaye",
            "banayein",
            "banau",
        }
        or (
            "prepare" in tokens
            and prep_signal is None
            and (is_followup or product_hint is not None)
        )
        or (
            "add" in tokens
            and ("original" in tokens or "cold" in tokens or is_followup)
        )
    )
    if explicit_how_brew:
        needs_clarification = (
            product_hint is None
            and (tokens & {"prepare", "prep", "make", "brew", "serve"}) != set()
            and not (tokens & {"french", "drip", "granules", "ratio", "steep"})
            and not is_ready_question
        )
        return RouteDecision(
            "BREWING",
            product_hint,
            empty_budget,
            effective,
            needs_clarification=bool(needs_clarification and is_followup),
            is_followup_reference=is_followup or is_ready_question,
            is_other_product=is_other_product,
            is_hinglish=hinglish,
            execution_route="RAG",
            entities=entities,
            product_id=product_id,
            conversation_reference=is_followup or is_ready_question,
            requires_clarification=bool(needs_clarification and is_followup),
        )

    # 14. Product switch & Preference discovery
    if product_switch and (product_hint is not None or product_id is not None):
        return RouteDecision(
            "PREFERENCE_DISCOVERY",
            product_hint,
            empty_budget,
            effective,
            preparation_signal=prep_signal,
            temperature_signal=temp_signal,
            product_switch=True,
            is_followup_reference=is_followup,
            is_hinglish=hinglish,
            execution_route="DATABASE",
            entities=entities,
            product_id=product_id,
            conversation_reference=True,
        )

    if prep_signal is not None or (
        temp_signal is not None
        and (
            tokens & {"prefer", "want", "like", "hot", "either", "both"}
            or eff_cleaned in {"cold", "cold coffee", "iced", "chilled", "thanda"}
        )
    ):
        return RouteDecision(
            "PREFERENCE_DISCOVERY",
            product_hint if temp_signal != "hot" else None,
            empty_budget,
            effective,
            preparation_signal=prep_signal,
            temperature_signal=temp_signal,
            product_switch=product_switch,
            is_followup_reference=is_followup,
            is_hinglish=hinglish,
            execution_route="DATABASE",
            entities=entities,
            product_id=product_id if temp_signal != "hot" else "instant_coffee_classic",
            conversation_reference=is_followup,
        )

    # 15. Product recommendation
    if (
        tokens & _RECOMMEND_TOKENS
        or "how can i choose" in lowered
        or "how do i choose" in lowered
        or "should i choose" in lowered
        or "help me select" in lowered
        or "help me choose" in lowered
        or "which one should i" in lowered
        or "should i buy" in lowered
        or "which is better" in lowered
        or "better for beginners" in lowered
        or "kaunsi lu" in lowered
        or "kaunsi best" in lowered
    ):
        return RouteDecision(
            "PRODUCT_RECOMMENDATION",
            product_hint,
            empty_budget,
            effective,
            preparation_signal=prep_signal,
            temperature_signal=temp_signal,
            is_followup_reference=is_followup,
            is_hinglish=hinglish,
            execution_route="DATABASE_LLM",
            entities=entities,
            product_id=product_id,
            conversation_reference=is_followup,
        )

    # 16. Specific product discovery & follow-ups
    if (product_hint is not None or product_id is not None) and (
        tokens & {"tell", "about", "what", "details", "info", "information", "explain"}
        or eff_cleaned
        in {
            "cold brew",
            "original cold brew",
            "vanilla cold brew",
            "instant coffee",
            "instant coffee classic",
            "dark roast instant coffee",
            "whole coffee beans",
            "coffee beans",
        }
        or "what about" in lowered
        or "how about" in lowered
    ):
        return RouteDecision(
            "PRODUCT_DISCOVERY",
            product_hint,
            empty_budget,
            effective,
            temperature_signal=temp_signal,
            is_followup_reference=is_followup,
            is_other_product=is_other_product,
            is_hinglish=hinglish,
            execution_route="RAG" if product_hint is not None else "DATABASE",
            entities=entities,
            product_id=product_id,
            conversation_reference=is_followup,
        )

    if eff_cleaned in {
        "show me another option",
        "what about this one",
        "i changed my mind",
        "changed my mind",
        "another option",
    }:
        return RouteDecision(
            "CONTEXTUAL_FOLLOWUP",
            product_hint,
            empty_budget,
            effective,
            is_followup_reference=True,
            product_switch="changed my mind" in lowered,
            is_hinglish=hinglish,
            execution_route="DATABASE",
            entities=entities,
            product_id=product_id,
            conversation_reference=True,
        )

    if is_followup and (
        is_other_product
        or tokens & {"caffeine", "coffee", "this", "it", "that", "more", "details"}
        or "what about" in lowered
    ):
        return RouteDecision(
            "PRODUCT_DISCOVERY",
            product_hint,
            empty_budget,
            effective,
            temperature_signal=temp_signal,
            is_followup_reference=True,
            is_other_product=is_other_product,
            is_hinglish=hinglish,
            execution_route="RAG",
            entities=entities,
            product_id=product_id,
            conversation_reference=True,
        )

    # 17. Direct LLM fallback for open general-knowledge questions outside Daily Brew
    if not has_daily_brew_domain and (
        _GENERAL_KNOWLEDGE_CUES.search(lowered)
        or (
            len(tokens) >= 2
            and not any(
                w in lowered
                for w in (
                    "daily brew",
                    "order",
                    "delivery",
                    "coffee beans",
                    "cold brew",
                    "instant coffee",
                )
            )
        )
    ):
        return RouteDecision(
            "GENERAL_KNOWLEDGE",
            None,
            empty_budget,
            effective,
            is_hinglish=hinglish,
            execution_route="DIRECT_LLM",
            entities=entities,
            confidence=0.8 if _GENERAL_KNOWLEDGE_CUES.search(lowered) else 0.65,
        )

    return RouteDecision(
        "UNKNOWN",
        product_hint,
        empty_budget,
        effective,
        is_hinglish=hinglish,
        execution_route="SAFE_HANDLER",
        entities=entities,
        product_id=product_id,
        confidence=0.55,
    )


async def llm_classify_ambiguous_fallback(
    question: str,
    provider: Any,
    model: str,
) -> Intent | None:
    """Optional structured LLM classifier used only when confidence is low."""
    if not hasattr(provider, "generate_structured"):
        return None
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "intent": {
                "type": "string",
                "enum": [
                    "GENERAL_KNOWLEDGE",
                    "PRODUCT_LIST",
                    "PRODUCT_RECOMMENDATION",
                    "OUTLET_DISCOVERY",
                    "BREWING",
                    "STORAGE",
                    "UNKNOWN",
                ],
            }
        },
        "required": ["intent"],
        "additionalProperties": False,
    }
    try:
        reply = await provider.generate_structured(
            model,
            "Classify the customer utterance into one allowed Daily Brew intent.",
            question,
            "intent_classification",
            schema,
        )
        parsed = json.loads(reply.answer)
        candidate = parsed.get("intent")
        return candidate if isinstance(candidate, str) else None  # type: ignore[return-value]
    except Exception:
        return None


def deterministic_social_response(route: RouteDecision) -> str | None:
    """Return immediate 0-LLM replies for social, identity, and navigation intents."""
    if route.intent == "GREETING":
        cleaned = _clean_phrase(route.stripped_greeting)
        if cleaned.startswith("hello"):
            return (
                "Hello! ☕ Great to have you here. What would you like to know "
                "about Daily Brew?"
            )
        return (
            "Hey! 👋 Welcome to Daily Brew. How can I help you today? You can ask "
            "me about our coffee, brewing, storage, products, or delivery."
        )
    if route.intent == "GRATITUDE":
        return "You're welcome! ☕ Let me know if you need anything else."
    if route.intent == "GOODBYE":
        return "Goodbye! Thanks for choosing Daily Brew. Have a wonderful day!"
    if route.intent == "BOT_IDENTITY":
        return "I'm Brew Buddy, your Daily Brew coffee assistant!"
    if route.intent == "NAVIGATION":
        return (
            "You can browse Coffee options in the #coffee section, brewing & "
            "storage guides in #guide, FAQs in #faq, or Staff sign-in at /staff."
        )
    if route.intent == "SMALL_TALK":
        return (
            "I'm doing great and ready to help you explore Daily Brew! What "
            "coffee-related question can I answer?"
        )
    if route.intent == "GENERAL_COFFEE":
        if route.is_hinglish:
            return (
                "Zaroor! ☕ Aap Daily Brew ke instant coffee, Original bottled "
                "cold brew, whole coffee beans, ya ghar par brewing ke baare mein "
                "jaanna chahenge?"
            )
        return (
            "Sure! ☕ Are you interested in instant coffee, bottled cold brew, "
            "whole coffee beans, or brewing coffee at home?"
        )
    return None
