from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from daily_brew.chatbot.routing import (
    Intent,
    ProductHint,
    RouteDecision,
    classify_intent,
    detect_product_hint,
    detect_product_id,
    normalize_customer_text,
)

if TYPE_CHECKING:
    from daily_brew.chatbot.memory import ConversationMemory

MAX_HISTORY_TURNS = 10
MAX_TURN_CHARS = 1000

PreparationPreference = Literal["quick", "ready_to_drink", "home_brewing", "unknown"]
TemperaturePreference = Literal["hot", "cold", "either", "unknown"]
ProductPreference = Literal["instant_coffee", "cold_brew", "coffee_beans", "unknown"]
ActiveTask = Literal[
    "none", "browsing_products", "recommendation_journey", "product_detail"
]
PendingQuestion = Literal[
    "none", "preparation", "temperature", "product_choice", "clarify_product"
]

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
    active_task: ActiveTask = "none"
    preparation_preference: PreparationPreference = "unknown"
    temperature_preference: TemperaturePreference = "unknown"
    product_preference: ProductPreference = "unknown"
    budget_inr: float | None = None
    pending_question: PendingQuestion = "none"
    offered_categories: bool = False
    active_product_id: str | None = None
    preferred_outlet: str | None = None
    active_topic: str | None = None


@dataclass(frozen=True)
class ContextResolution:
    route: RouteDecision
    resolved_question: str
    active_product: ProductHint | None
    recent_products: tuple[ProductHint, ...]
    resolved_from_context: bool = False
    preparation_preference: PreparationPreference = "unknown"
    temperature_preference: TemperaturePreference = "unknown"
    product_preference: ProductPreference = "unknown"
    active_task: ActiveTask = "none"
    pending_question: PendingQuestion = "none"
    offered_categories: bool = False
    active_product_id: str | None = None
    preferred_outlet: str | None = None
    active_topic: str | None = None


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


def _hint_to_product_pref(hint: ProductHint | None) -> ProductPreference:
    if hint in {"original_cold_brew", "cold_brew_bottle", "homemade_cold_brew"}:
        return "cold_brew"
    if hint == "instant_coffee":
        return "instant_coffee"
    if hint == "coffee_beans":
        return "coffee_beans"
    return "unknown"


def _other_product_from(
    recent: Sequence[ProductHint], active: ProductHint | None
) -> ProductHint | None:
    seen_prefs = {_hint_to_product_pref(item) for item in recent}
    if active is not None:
        seen_prefs.add(_hint_to_product_pref(active))
    candidates: tuple[tuple[ProductPreference, ProductHint], ...] = (
        ("instant_coffee", "instant_coffee"),
        ("cold_brew", "original_cold_brew"),
        ("coffee_beans", "coffee_beans"),
    )
    for pref, hint in candidates:
        if pref not in seen_prefs:
            return hint
    return None


def _product_id_to_hint(product_id: str | None) -> ProductHint | None:
    if product_id in {"original_cold_brew", "vanilla_cold_brew"}:
        return "original_cold_brew"
    if product_id in {"instant_coffee_classic", "dark_roast_instant_coffee"}:
        return "instant_coffee"
    if product_id == "whole_coffee_beans":
        return "coffee_beans"
    return None


@dataclass
class _MutableState:
    active_product: ProductHint | None = None
    recent_products: list[ProductHint] = None  # type: ignore[assignment]
    last_intent: Intent | None = None
    active_task: ActiveTask = "none"
    preparation_preference: PreparationPreference = "unknown"
    temperature_preference: TemperaturePreference = "unknown"
    product_preference: ProductPreference = "unknown"
    budget_inr: float | None = None
    pending_question: PendingQuestion = "none"
    offered_categories: bool = False
    active_product_id: str | None = None
    preferred_outlet: str | None = None
    active_topic: str | None = None

    def __post_init__(self) -> None:
        if self.recent_products is None:
            self.recent_products = []

    def add_recent(self, hint: ProductHint) -> None:
        self.active_product = hint
        if hint not in self.recent_products:
            self.recent_products.append(hint)


def _advance_state(
    state: _MutableState,
    raw_text: str,
    decision: RouteDecision,
) -> RouteDecision:
    lowered = normalize_customer_text(raw_text).lower()
    hint = decision.product_hint or detect_product_hint(raw_text)
    pid = decision.product_id or detect_product_id(raw_text)

    if pid is not None and not decision.is_other_product:
        state.active_product_id = pid
    if decision.outlet is not None:
        state.preferred_outlet = decision.outlet

    if hint is not None and not decision.is_other_product:
        state.add_recent(hint)
    elif decision.is_other_product:
        switched = _other_product_from(state.recent_products, state.active_product)
        if switched is not None:
            state.add_recent(switched)
            hint = switched
            if switched == "instant_coffee":
                state.active_product_id = "instant_coffee_classic"
            elif switched == "original_cold_brew":
                state.active_product_id = "original_cold_brew"
            elif switched == "coffee_beans":
                state.active_product_id = "whole_coffee_beans"

    if decision.budget.status == "parsed" and decision.budget.amount_inr is not None:
        state.budget_inr = decision.budget.amount_inr

    # In an active recommendation journey, "What about cold coffee?" shifts temp.
    if (
        state.active_task == "recommendation_journey"
        and decision.intent == "PRODUCT_DISCOVERY"
        and (
            decision.temperature_signal is not None
            or decision.preparation_signal is not None
        )
        and not any(
            marker in lowered for marker in ("tell me about", "details", "info")
        )
    ):
        decision = RouteDecision(
            intent="PREFERENCE_DISCOVERY",
            product_hint=decision.product_hint,
            budget=decision.budget,
            stripped_greeting=decision.stripped_greeting,
            is_comparative_caffeine=decision.is_comparative_caffeine,
            needs_clarification=False,
            is_followup_reference=decision.is_followup_reference,
            is_other_product=decision.is_other_product,
            preparation_signal=decision.preparation_signal,
            temperature_signal=decision.temperature_signal,
            product_switch=decision.product_switch,
            is_hinglish=decision.is_hinglish,
            execution_route="DATABASE",
            entities=decision.entities,
            product_id=decision.product_id,
            outlet=decision.outlet,
            conversation_reference=decision.conversation_reference,
        )

    if decision.intent == "PRODUCT_LIST":
        state.active_task = "browsing_products"
        state.active_topic = "catalogue"
        state.offered_categories = True
        state.pending_question = "none"
    elif decision.intent == "GENERAL_COFFEE":
        if state.active_task == "none":
            state.active_task = "browsing_products"
        state.active_topic = "coffee"
    elif decision.intent == "GENERAL_KNOWLEDGE":
        state.active_topic = "general_knowledge"
    elif decision.intent == "POPULARITY_QUERY":
        state.active_task = "recommendation_journey"
        state.active_topic = "popularity"
        state.pending_question = (
            "preparation"
            if state.preparation_preference == "unknown"
            and state.temperature_preference == "unknown"
            and state.product_preference == "unknown"
            else "none"
        )
    elif decision.intent in {"PRODUCT_RECOMMENDATION", "PREFERENCE_DISCOVERY"}:
        state.active_task = "recommendation_journey"
        state.active_topic = "recommendation"
        if decision.product_switch and (hint is not None or pid is not None):
            state.product_preference = _hint_to_product_pref(hint)
            if state.product_preference == "coffee_beans":
                state.preparation_preference = "home_brewing"
                state.temperature_preference = "unknown"
                state.active_product_id = pid or "whole_coffee_beans"
            elif state.product_preference == "cold_brew":
                state.preparation_preference = "ready_to_drink"
                state.temperature_preference = "cold"
                state.active_product_id = pid or "original_cold_brew"
            elif state.product_preference == "instant_coffee":
                state.preparation_preference = "quick"
                state.temperature_preference = "hot"
                state.active_product_id = pid or "instant_coffee_classic"
            state.pending_question = "none"
        else:
            if decision.preparation_signal is not None:
                state.preparation_preference = decision.preparation_signal
                if decision.preparation_signal == "ready_to_drink":
                    state.product_preference = "cold_brew"
                    state.add_recent("original_cold_brew")
                    state.active_product_id = "original_cold_brew"
                elif (
                    decision.preparation_signal == "home_brewing"
                    and hint == "coffee_beans"
                ):
                    state.product_preference = "coffee_beans"
                    state.add_recent("coffee_beans")
                    state.active_product_id = "whole_coffee_beans"
            if decision.temperature_signal is not None:
                state.temperature_preference = decision.temperature_signal
                if decision.temperature_signal == "hot":
                    state.product_preference = "instant_coffee"
                    state.add_recent("instant_coffee")
                    state.active_product_id = "instant_coffee_classic"
                elif decision.temperature_signal == "cold":
                    state.product_preference = "cold_brew"
                    state.add_recent("original_cold_brew")
                    state.active_product_id = "original_cold_brew"
                elif decision.temperature_signal == "either":
                    state.product_preference = "unknown"
            if state.product_preference != "unknown":
                state.pending_question = "none"
            elif state.preparation_preference in {"quick", "home_brewing"}:
                state.pending_question = "temperature"
            else:
                state.pending_question = "preparation"
    elif decision.intent == "CONTEXTUAL_FOLLOWUP":
        if decision.product_switch:
            state.active_task = "recommendation_journey"
            state.preparation_preference = "unknown"
            state.temperature_preference = "unknown"
            state.product_preference = "unknown"
            state.pending_question = "preparation"
        else:
            switched = _other_product_from(state.recent_products, state.active_product)
            if switched is not None:
                state.add_recent(switched)
                state.active_product_id = (
                    "instant_coffee_classic"
                    if switched == "instant_coffee"
                    else "whole_coffee_beans"
                    if switched == "coffee_beans"
                    else "original_cold_brew"
                )
    elif decision.intent in {
        "PRODUCT_DISCOVERY",
        "PRODUCT_COMPARISON",
        "PRODUCT_PRICE",
        "OUTLET_DISCOVERY",
        "OUTLET_HOURS",
        "OUTLET_INVENTORY",
        "OFFERS_ELIGIBILITY",
        "BREWING",
        "STORAGE",
        "INGREDIENTS",
        "CAFFEINE",
    }:
        state.active_task = "product_detail"
        state.active_topic = decision.intent.lower()
        state.pending_question = "none"

    state.last_intent = decision.intent
    return decision


def context_from_memory(memory: ConversationMemory) -> ConversationContext:
    """Reconstruct structured ConversationContext safely from persisted Redis memory."""
    recent_hints: list[ProductHint] = []
    for item in memory.recent_products:
        maybe = _product_id_to_hint(item) or (
            item
            if item
            in {
                "original_cold_brew",
                "cold_brew_bottle",
                "homemade_cold_brew",
                "instant_coffee",
                "coffee_beans",
            }
            else None
        )
        if maybe is not None and maybe not in recent_hints:
            recent_hints.append(maybe)  # type: ignore[arg-type]

    active_hint = _product_id_to_hint(memory.active_product)
    if active_hint is None and memory.active_product in {
        "original_cold_brew",
        "cold_brew_bottle",
        "homemade_cold_brew",
        "instant_coffee",
        "coffee_beans",
    }:
        active_hint = memory.active_product  # type: ignore[assignment]

    prep = (
        memory.preparation_preference
        if memory.preparation_preference
        in {"quick", "ready_to_drink", "home_brewing", "unknown"}
        else "unknown"
    )
    temp = (
        memory.temperature_preference
        if memory.temperature_preference in {"hot", "cold", "either", "unknown"}
        else "unknown"
    )
    prod_pref = (
        memory.preferred_coffee
        if memory.preferred_coffee
        in {"instant_coffee", "cold_brew", "coffee_beans", "unknown"}
        else "unknown"
    )
    last_int: Intent | None = None
    if memory.last_intent:
        last_int = memory.last_intent  # type: ignore[assignment]

    return ConversationContext(
        active_product=active_hint,
        recent_products=tuple(recent_hints),
        last_intent=last_int,
        turn_count=len(memory.recent_messages),
        active_task=(
            "recommendation_journey"
            if last_int
            in {"POPULARITY_QUERY", "PRODUCT_RECOMMENDATION", "PREFERENCE_DISCOVERY"}
            or memory.pending_question in {"preparation", "temperature"}
            else "product_detail"
            if active_hint or memory.active_product
            else "none"
        ),
        preparation_preference=prep,  # type: ignore[arg-type]
        temperature_preference=temp,  # type: ignore[arg-type]
        product_preference=prod_pref,  # type: ignore[arg-type]
        budget_inr=memory.budget_inr,
        pending_question=(
            memory.pending_question
            if memory.pending_question
            in {
                "none",
                "preparation",
                "temperature",
                "product_choice",
                "clarify_product",
            }
            else "none"
        ),  # type: ignore[arg-type]
        offered_categories=last_int == "PRODUCT_LIST",
        active_product_id=memory.active_product,
        preferred_outlet=memory.preferred_outlet,
        active_topic=memory.active_topic,
    )


def extract_conversation_context(
    history: Sequence[ChatHistoryTurn | dict[str, str]] | None,
) -> ConversationContext:
    """Build structured allowlisted state from user turns without prompt leakage."""
    turns = validate_history(history)
    state = _MutableState()

    for turn in turns:
        if turn.role != "user":
            continue
        decision = classify_intent(turn.content)
        _advance_state(state, turn.content, decision)

    return ConversationContext(
        active_product=state.active_product,
        recent_products=tuple(state.recent_products),
        last_intent=state.last_intent,
        turn_count=len(turns),
        active_task=state.active_task,
        preparation_preference=state.preparation_preference,
        temperature_preference=state.temperature_preference,
        product_preference=state.product_preference,
        budget_inr=state.budget_inr,
        pending_question=state.pending_question,
        offered_categories=state.offered_categories,
        active_product_id=state.active_product_id,
        preferred_outlet=state.preferred_outlet,
        active_topic=state.active_topic,
    )


def _contextual_retrieval_query(
    intent: Intent, product: ProductHint, raw_question: str
) -> str:
    lowered = normalize_customer_text(raw_question).lower()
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
            if any(w in lowered for w in ("fridge", "refrigerat", "freez")):
                return "Can I keep my coffee beans in the fridge or freezer?"
            return "How should I store coffee beans?"

    if intent == "INGREDIENTS":
        if product in {"original_cold_brew", "cold_brew_bottle", "homemade_cold_brew"}:
            return "Does Original bottled cold brew contain coffee and water?"
        return f"What ingredients are in {_PRODUCT_LABELS[product]}?"

    if intent == "BREWING":
        if "ready to drink" in lowered:
            if product in {"original_cold_brew", "cold_brew_bottle"}:
                return "Is Original bottled cold brew ready to drink?"
            if product == "instant_coffee":
                return "How do I prepare instant coffee?"
        if product == "instant_coffee":
            return "How do I prepare instant coffee?"
        if product == "coffee_beans":
            return "What grind size should I use for coffee beans?"
        if product == "homemade_cold_brew":
            return "How do I make cold brew at home?"
        if product in {"original_cold_brew", "cold_brew_bottle"}:
            return "How do you suggest serving bottled Original cold brew?"

    if intent == "PRODUCT_DISCOVERY":
        return f"Tell me about {_PRODUCT_LABELS[product]}."

    return f"{raw_question.strip()} ({_PRODUCT_LABELS[product]})"


def resolve_with_context(
    question: str,
    route: RouteDecision,
    context: ConversationContext,
) -> ContextResolution:
    """Resolve product switches, follow-ups, and preference state deterministically."""
    state = _MutableState(
        active_product=context.active_product,
        recent_products=list(context.recent_products),
        last_intent=context.last_intent,
        active_task=context.active_task,
        preparation_preference=context.preparation_preference,
        temperature_preference=context.temperature_preference,
        product_preference=context.product_preference,
        budget_inr=context.budget_inr,
        pending_question=context.pending_question,
        offered_categories=context.offered_categories,
        active_product_id=context.active_product_id,
        preferred_outlet=context.preferred_outlet,
        active_topic=context.active_topic,
    )
    normalized_q = normalize_customer_text(question)
    effective_route = _advance_state(state, normalized_q, route)
    active = state.active_product

    if effective_route.product_hint is not None:
        return ContextResolution(
            route=effective_route,
            resolved_question=normalized_q,
            active_product=active,
            recent_products=tuple(state.recent_products),
            resolved_from_context=False,
            preparation_preference=state.preparation_preference,
            temperature_preference=state.temperature_preference,
            product_preference=state.product_preference,
            active_task=state.active_task,
            pending_question=state.pending_question,
            offered_categories=state.offered_categories,
            active_product_id=state.active_product_id,
            preferred_outlet=state.preferred_outlet,
            active_topic=state.active_topic,
        )

    should_bind_context = (
        active is not None
        and not effective_route.is_comparative_caffeine
        and effective_route.intent
        in {"CAFFEINE", "BREWING", "STORAGE", "INGREDIENTS", "PRODUCT_DISCOVERY"}
        and (
            effective_route.is_followup_reference
            or effective_route.needs_clarification
            or effective_route.is_other_product
        )
    )
    if should_bind_context and active is not None:
        resolved_query = _contextual_retrieval_query(
            effective_route.intent, active, normalized_q
        )
        updated_route = RouteDecision(
            intent=effective_route.intent,
            product_hint=active,
            budget=effective_route.budget,
            stripped_greeting=effective_route.stripped_greeting,
            is_comparative_caffeine=effective_route.is_comparative_caffeine,
            needs_clarification=False,
            is_followup_reference=effective_route.is_followup_reference,
            is_other_product=effective_route.is_other_product,
            preparation_signal=effective_route.preparation_signal,
            temperature_signal=effective_route.temperature_signal,
            product_switch=effective_route.product_switch,
            is_hinglish=effective_route.is_hinglish,
            execution_route=effective_route.execution_route,
            entities=effective_route.entities,
            product_id=state.active_product_id or effective_route.product_id,
            outlet=state.preferred_outlet or effective_route.outlet,
            conversation_reference=effective_route.conversation_reference,
            confidence=effective_route.confidence,
            requires_clarification=False,
        )
        return ContextResolution(
            route=updated_route,
            resolved_question=resolved_query,
            active_product=active,
            recent_products=tuple(state.recent_products),
            resolved_from_context=True,
            preparation_preference=state.preparation_preference,
            temperature_preference=state.temperature_preference,
            product_preference=state.product_preference,
            active_task=state.active_task,
            pending_question=state.pending_question,
            offered_categories=state.offered_categories,
            active_product_id=state.active_product_id,
            preferred_outlet=state.preferred_outlet,
            active_topic=state.active_topic,
        )

    return ContextResolution(
        route=effective_route,
        resolved_question=normalized_q,
        active_product=active,
        recent_products=tuple(state.recent_products),
        resolved_from_context=False,
        preparation_preference=state.preparation_preference,
        temperature_preference=state.temperature_preference,
        product_preference=state.product_preference,
        active_task=state.active_task,
        pending_question=state.pending_question,
        offered_categories=state.offered_categories,
        active_product_id=state.active_product_id,
        preferred_outlet=state.preferred_outlet,
        active_topic=state.active_topic,
    )
