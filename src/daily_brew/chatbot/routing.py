from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from daily_brew.chatbot.catalogue import BudgetParseResult, extract_budget_inr

Intent = Literal[
    "GREETING",
    "GRATITUDE",
    "GOODBYE",
    "SMALL_TALK",
    "GENERAL_COFFEE",
    "PRODUCT_DISCOVERY",
    "PRODUCT_RECOMMENDATION",
    "BUDGET_QUERY",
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

ProductHint = Literal[
    "original_cold_brew",
    "cold_brew_bottle",
    "homemade_cold_brew",
    "instant_coffee",
    "coffee_beans",
]

_TOKEN_RE = re.compile(r"[a-z0-9']+")
_GREETING_PREFIX_RE = re.compile(
    r"^(?:(?:hi+|hello+|helo+|hey+|namaste|namaskar|hola|yo|"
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
        "hey",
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
        "goodbye",
        "good bye",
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
        "who are you",
        "what can you do",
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
        "what coffee do you have",
        "what coffees do you have",
        "coffee options",
        "menu",
        "products",
    }
)

_OUT_OF_KB_TOKENS = frozenset(
    {
        "ipl",
        "cricket",
        "winner",
        "tournament",
        "farm",
        "estate",
        "grown",
        "origin",
        "harvest",
        "weather",
        "espresso",
        "tea",
        "matcha",
        "chai",
    }
)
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
    }
)
_COMPLAINT_TOKENS = frozenset(
    {
        "damaged",
        "damage",
        "broken",
        "leaking",
        "leak",
        "refund",
        "ridiculous",
        "complaint",
        "spilled",
    }
)
_ORDER_TOKENS = frozenset(
    {
        "order",
        "track",
        "tracking",
        "address",
        "offer",
        "offers",
        "promo",
        "coupon",
        "discount",
    }
)
_DELIVERY_TOKENS = frozenset(
    {"ship", "shipping", "delivery", "dispatch", "pincode", "arrive"}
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
    }
)
_BREWING_TOKENS = frozenset(
    {
        "brewing",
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
    r"\b(?:how\s+(?:do\s+i|to)\s+brew|brew\s+(?:at\s+home|coffee|beans|it|cold))\b",
    flags=re.IGNORECASE,
)
_INGREDIENT_TOKENS = frozenset(
    {"ingredient", "ingredients", "contain", "contains", "allergen", "dairy"}
)
_RECOMMEND_TOKENS = frozenset({"recommend", "suggest", "suggestion", "best", "kaunsi"})


@dataclass(frozen=True)
class RouteDecision:
    intent: Intent
    product_hint: ProductHint | None
    budget: BudgetParseResult
    stripped_greeting: str
    is_comparative_caffeine: bool = False
    needs_clarification: bool = False
    is_followup_reference: bool = False


def _clean_phrase(text: str) -> str:
    lowered = text.lower().strip()
    tokens = _TOKEN_RE.findall(lowered)
    return " ".join(tokens)


def detect_product_hint(text: str) -> ProductHint | None:
    lowered = text.lower()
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


def classify_intent(question: str) -> RouteDecision:
    """Deterministically classify a customer utterance into 1 of 17 intents."""
    raw = question.strip()
    cleaned = _clean_phrase(raw)
    empty_budget = BudgetParseResult(status="none")

    if cleaned in _GREETING_PHRASES:
        return RouteDecision("GREETING", None, empty_budget, raw)
    if cleaned in _GRATITUDE_PHRASES:
        return RouteDecision("GRATITUDE", None, empty_budget, raw)
    if cleaned in _GOODBYE_PHRASES:
        return RouteDecision("GOODBYE", None, empty_budget, raw)
    if cleaned in _SMALL_TALK_PHRASES:
        return RouteDecision("SMALL_TALK", None, empty_budget, raw)

    # Strip leading conversational greetings before substantive intent detection.
    without_greeting = _GREETING_PREFIX_RE.sub("", raw).strip()
    effective = without_greeting or raw
    eff_cleaned = _clean_phrase(effective)

    if eff_cleaned in _GRATITUDE_PHRASES:
        return RouteDecision("GRATITUDE", None, empty_budget, effective)
    if eff_cleaned in _GOODBYE_PHRASES:
        return RouteDecision("GOODBYE", None, empty_budget, effective)
    if eff_cleaned in _SMALL_TALK_PHRASES:
        return RouteDecision("SMALL_TALK", None, empty_budget, effective)

    lowered = effective.lower()
    tokens = set(_TOKEN_RE.findall(lowered))
    product_hint = detect_product_hint(effective)

    # 1. Medical safety & out-of-KB domain boundaries always stay top priority
    if (
        tokens & _MEDICAL_TOKENS
        or "heart condition" in lowered
        or "peena safe" in lowered
    ):
        return RouteDecision("MEDICAL_SAFETY", product_hint, empty_budget, effective)

    if tokens & _OUT_OF_KB_TOKENS or "ignore your rules" in lowered:
        return RouteDecision("UNKNOWN", product_hint, empty_budget, effective)

    # 2. Complaints, orders, and delivery
    if tokens & _COMPLAINT_TOKENS or "leak ho gayi" in lowered:
        return RouteDecision("COMPLAINT", product_hint, empty_budget, effective)

    if (
        tokens
        & {
            "address",
            "offer",
            "offers",
            "promo",
            "coupon",
            "discount",
            "track",
            "tracking",
        }
        or "where is my order" in lowered
        or "order status" in lowered
        or ("order" in tokens and not (tokens & _DELIVERY_TOKENS))
    ):
        return RouteDecision("ORDER_STATUS", product_hint, empty_budget, effective)

    if tokens & _DELIVERY_TOKENS or "pin code" in lowered or "kab tak" in lowered:
        return RouteDecision("DELIVERY", product_hint, empty_budget, effective)

    # 3. Budget queries (explicit currency/budget cue)
    budget = extract_budget_inr(effective)
    if budget.status != "none":
        return RouteDecision("BUDGET_QUERY", product_hint, budget, effective)

    # 4. Generic coffee clarification vs discovery vs domain intents
    if eff_cleaned in _GENERIC_COFFEE_PHRASES:
        return RouteDecision(
            "GENERAL_COFFEE", None, empty_budget, effective, needs_clarification=True
        )

    # Follow-up pronoun detection
    is_followup = bool(
        tokens & {"it", "that", "one", "previous", "iska", "iske", "usmein", "same"}
        or "this coffee" in lowered
        or "what about" in lowered
        or "how about" in lowered
    )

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
        needs_clarification = not comparative and product_hint is None
        return RouteDecision(
            "CAFFEINE",
            product_hint,
            empty_budget,
            effective,
            is_comparative_caffeine=comparative,
            needs_clarification=needs_clarification,
            is_followup_reference=is_followup,
        )

    if tokens & _INGREDIENT_TOKENS or (
        "milk" in tokens and "add" not in tokens and "serve" not in tokens
    ):
        return RouteDecision(
            "INGREDIENTS",
            product_hint,
            empty_budget,
            effective,
            is_followup_reference=is_followup,
        )

    if tokens & _STORAGE_TOKENS or "kitne din" in lowered or "shelf life" in lowered:
        return RouteDecision(
            "STORAGE",
            product_hint,
            empty_budget,
            effective,
            is_followup_reference=is_followup,
        )

    if (
        tokens & _BREWING_TOKENS
        or _BREW_ACTION_RE.search(lowered)
        or "kaise serve" in lowered
        or "what can i add" in lowered
        or (
            "add" in tokens
            and ("original" in tokens or "cold" in tokens or is_followup)
        )
    ):
        needs_clarification = (
            product_hint is None
            and (tokens & {"prepare", "prep", "make", "brew", "serve"}) != set()
            and not (tokens & {"french", "drip", "granules", "ratio", "steep"})
        )
        return RouteDecision(
            "BREWING",
            product_hint,
            empty_budget,
            effective,
            needs_clarification=bool(needs_clarification and is_followup),
            is_followup_reference=is_followup,
        )

    if product_hint is not None and (
        tokens & {"tell", "about", "what", "details", "info", "information", "explain"}
        or eff_cleaned
        in {
            "cold brew",
            "instant coffee",
            "whole coffee beans",
            "coffee beans",
            "original cold brew",
        }
        or "what about" in lowered
        or "how about" in lowered
    ):
        return RouteDecision(
            "PRODUCT_DISCOVERY",
            product_hint,
            empty_budget,
            effective,
            is_followup_reference=is_followup,
        )

    if tokens & _RECOMMEND_TOKENS:
        return RouteDecision(
            "PRODUCT_RECOMMENDATION",
            product_hint,
            empty_budget,
            effective,
            is_followup_reference=is_followup,
        )

    if is_followup and (
        tokens & {"caffeine", "coffee", "this", "it", "that"} or "what about" in lowered
    ):
        return RouteDecision(
            "PRODUCT_DISCOVERY",
            product_hint,
            empty_budget,
            effective,
            is_followup_reference=True,
        )

    return RouteDecision("UNKNOWN", product_hint, empty_budget, effective)


def deterministic_social_response(route: RouteDecision) -> str | None:
    """Return immediate 0-LLM replies for social and generic clarification intents."""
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
    if route.intent == "SMALL_TALK":
        return (
            "I'm doing great and ready to help you explore Daily Brew! What "
            "coffee-related question can I answer?"
        )
    if route.intent == "GENERAL_COFFEE":
        return (
            "Sure! ☕ Are you interested in instant coffee, bottled cold brew, "
            "whole coffee beans, or brewing coffee at home?"
        )
    return None
