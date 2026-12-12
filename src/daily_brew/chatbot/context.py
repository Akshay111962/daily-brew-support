from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from daily_brew.chatbot.routing import (
    Intent,
    ProductHint,
    RouteDecision,
    classify_intent,
    detect_product_hint,
)

MAX_HISTORY_TURNS = 10
MAX_TURN_CHARS = 1000

_PRODUCT_LABELS: dict[ProductHint, str] = {
    "original_cold_brew": "Original bottled cold brew",
    "cold_brew_bottle": "cold brew bottle",
    "homemade_cold_brew": "homemade cold brew",
    "instant_coffee": "instant coffee",
    "coffee_beans": "coffee beans",
}


class ChatHistoryTurn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=MAX_TURN_CHARS)


_HISTORY_ADAPTER = TypeAdapter(list[ChatHistoryTurn])


@dataclass(frozen=True)
class ConversationContext:
    active_product: ProductHint | None = None
    recent_products: tuple[ProductHint, ...] = ()
    last_intent: Intent | None = None
    turn_count: int = 0


@dataclass(frozen=True)
class ContextResolution:
    route: RouteDecision
    resolved_question: str
    active_product: ProductHint | None
    recent_products: tuple[ProductHint, ...]
    resolved_from_context: bool = False


def validate_history(
    history: Sequence[ChatHistoryTurn | dict[str, str]] | None,
) -> tuple[ChatHistoryTurn, ...]:
    """Validate and bound untrusted client-supplied conversation turns."""
    if not history:
        return ()
    if len(history) > MAX_HISTORY_TURNS:
        raise ValueError(f"history supports at most {MAX_HISTORY_TURNS} turns")
    parsed = _HISTORY_ADAPTER.validate_python(list(history))
    return tuple(parsed)


def extract_conversation_context(
    history: Sequence[ChatHistoryTurn | dict[str, str]] | None,
) -> ConversationContext:
    """Build structured allowlisted context from user turns without prompt leakage."""
    turns = validate_history(history)
    active_product: ProductHint | None = None
    recent_products: list[ProductHint] = []
    last_intent: Intent | None = None

    for turn in turns:
        if turn.role != "user":
            continue
        decision = classify_intent(turn.content)
        last_intent = decision.intent
        hint = decision.product_hint or detect_product_hint(turn.content)
        if hint is not None:
            active_product = hint
            if hint not in recent_products:
                recent_products.append(hint)

    return ConversationContext(
        active_product=active_product,
        recent_products=tuple(recent_products),
        last_intent=last_intent,
        turn_count=len(turns),
    )


def _contextual_retrieval_query(
    intent: Intent, product: ProductHint, raw_question: str
) -> str:
    if intent == "CAFFEINE":
        if product in {"original_cold_brew", "cold_brew_bottle", "homemade_cold_brew"}:
            return "How much caffeine is in a 200 ml cold brew bottle?"
        if product == "instant_coffee":
            return "How much caffeine is in instant coffee?"
        return f"How much caffeine is in {_PRODUCT_LABELS[product]}?"

    if intent == "STORAGE":
        if product in {"original_cold_brew", "cold_brew_bottle", "homemade_cold_brew"}:
            return "Once opened, how should I store cold brew?"
        if product == "instant_coffee":
            return "How should I store instant coffee?"
        if product == "coffee_beans":
            if any(
                w in raw_question.lower() for w in ("fridge", "refrigerat", "freez")
            ):
                return "Can I keep my coffee beans in the fridge or freezer?"
            return "How should I store coffee beans?"

    if intent == "INGREDIENTS":
        if product in {"original_cold_brew", "cold_brew_bottle", "homemade_cold_brew"}:
            return "Does Original bottled cold brew contain coffee and water?"
        return f"What ingredients are in {_PRODUCT_LABELS[product]}?"

    if intent == "BREWING":
        if product == "instant_coffee":
            return "How do I prepare instant coffee?"
        if product == "coffee_beans":
            return "What grind size should I use for coffee beans?"
        if product == "homemade_cold_brew":
            return "How do I make cold brew at home?"
        if product in {"original_cold_brew", "cold_brew_bottle"}:
            return "How do you suggest serving bottled Original cold brew?"

    return f"{raw_question.strip()} ({_PRODUCT_LABELS[product]})"


def resolve_with_context(
    question: str,
    route: RouteDecision,
    context: ConversationContext,
) -> ContextResolution:
    """Resolve product switches and follow-ups using allowlisted labels only."""
    recent = list(context.recent_products)
    active = context.active_product

    if route.product_hint is not None:
        active = route.product_hint
        if active not in recent:
            recent.append(active)
        return ContextResolution(
            route=route,
            resolved_question=question,
            active_product=active,
            recent_products=tuple(recent),
            resolved_from_context=False,
        )

    should_bind_context = (
        active is not None
        and not route.is_comparative_caffeine
        and route.intent
        in {"CAFFEINE", "BREWING", "STORAGE", "INGREDIENTS", "PRODUCT_DISCOVERY"}
        and (route.is_followup_reference or route.needs_clarification)
    )
    if should_bind_context and active is not None:
        resolved_query = _contextual_retrieval_query(route.intent, active, question)
        updated_route = RouteDecision(
            intent=route.intent,
            product_hint=active,
            budget=route.budget,
            stripped_greeting=route.stripped_greeting,
            is_comparative_caffeine=route.is_comparative_caffeine,
            needs_clarification=False,
            is_followup_reference=route.is_followup_reference,
        )
        return ContextResolution(
            route=updated_route,
            resolved_question=resolved_query,
            active_product=active,
            recent_products=tuple(recent),
            resolved_from_context=True,
        )

    return ContextResolution(
        route=route,
        resolved_question=question,
        active_product=active,
        recent_products=tuple(recent),
        resolved_from_context=False,
    )
