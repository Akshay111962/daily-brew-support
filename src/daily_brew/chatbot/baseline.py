from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from time import perf_counter

from daily_brew.chatbot.catalogue import (
    ProductCatalogue,
    ProductCategory,
    build_budget_response,
    build_guided_recommendation_response,
    build_popularity_response,
    build_product_comparison_response,
    build_product_list_response,
    build_recommendation_response,
)
from daily_brew.chatbot.context import (
    ChatHistoryTurn,
    extract_conversation_context,
    resolve_with_context,
)
from daily_brew.chatbot.provider import Provider, ProviderError, Usage
from daily_brew.chatbot.response_repair import repair_serving_response
from daily_brew.chatbot.retrieval import (
    DEFAULT_KB_PATH,
    ChunkRecord,
    KnowledgeRetriever,
    format_evidence,
    get_retriever,
)
from daily_brew.chatbot.routing import (
    ProductHint,
    classify_intent,
    deterministic_social_response,
)
from daily_brew.chatbot.verification import (
    LLM_VERIFIER_SCHEMA,
    LLM_VERIFIER_SYSTEM_PROMPT,
    EvidenceChunkInput,
    VerificationIssue,
    VerificationMode,
    VerificationResult,
    build_llm_verifier_prompt,
    combine_verifications,
    parse_llm_verifier_response,
    verify_answer,
    verify_catalogue_policy,
)

INSTRUCTIONS = """You are Brew Buddy, Daily Brew's friendly support assistant.

Grounding:
- Only the Retrieved evidence below is authoritative; never use general model
  knowledge to fill missing business facts.
- Do not mix facts from unrelated products. Do not invent missing steps,
  ingredients, flavorings, storage rules, or policies.
- Include all relevant documented details from the retrieved evidence (such as exact
  temperatures, durations, ratios, and straining steps).
- When multiple products are retrieved (such as cold brew and instant coffee
  caffeine), report all retrieved products and serving sizes directly.
- For serving or product choices, state only documented options; never add unstated
  serving suggestions, milk alternatives, cream, sweeteners, or flavorings.
- State clearly when any requested information is not documented, and invite the
  customer to contact our support team for confirmation.

Medical safety:
- For pregnancy, heart conditions, or medications, state that Daily Brew products
  are food, not medicine, and advise consulting their doctor.
- Never give medical advice, personal safety clearance, or caffeine dosage limits.

Support:
- Acknowledge complaints and ask for every detail requested in the retrieved
  evidence (including order number and damage description for damaged deliveries).
- Mention only documented options (such as return or refund review); never promise
  refunds, replacements, or changes, and never claim to have completed an action.

Style:
- Answer English or Hinglish questions directly, concisely, and warmly."""

ABSTENTION_ANSWER = (
    "I don't have that information documented yet. "
    "You can contact our support team for confirmation."
)
MEDICAL_FALLBACK_ANSWER = (
    "Daily Brew products are food, not medicine. Please consult your doctor for "
    "medical guidance, as I cannot give medical advice."
)
SAFE_FALLBACK_ANSWER = (
    "I don't have enough documented guidance to answer that completely. "
    "You can contact our support team for confirmation."
)


@dataclass(frozen=True)
class Result:
    question: str
    model: str
    latency_ms: float
    status: str
    error: str | None = None
    answer: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    cached_input_tokens: int | None = None
    retrieval_status: str | None = None
    retrieved_chunk_ids: list[str] | None = None
    retrieval_latency_ms: float | None = None
    llm_latency_ms: float | None = None
    context_tokens: int | None = None
    corrective_retried: bool | None = None
    verification_mode: str | None = None
    initial_answer: str | None = None
    initial_latency_ms: float | None = None
    initial_input_tokens: int | None = None
    initial_output_tokens: int | None = None
    initial_total_tokens: int | None = None
    deterministic_verification_ms: float | None = None
    llm_verification_ms: float | None = None
    verification_input_tokens: int | None = None
    verification_output_tokens: int | None = None
    verification_total_tokens: int | None = None
    initial_verification_decision: str | None = None
    initial_verification_issues: list[str] = field(default_factory=list)
    correction_attempted: bool = False
    correction_latency_ms: float | None = None
    correction_input_tokens: int | None = None
    correction_output_tokens: int | None = None
    correction_total_tokens: int | None = None
    final_verification_decision: str | None = None
    fallback_used: bool = False
    repair_attempted: bool = False
    repair_succeeded: bool = False
    repair_latency_ms: float | None = None
    correction_error: str | None = None
    intent: str | None = None
    resolved_question: str | None = None
    active_product: str | None = None
    preparation_preference: str | None = None
    temperature_preference: str | None = None
    product_preference: str | None = None


def _build_system_prompt(evidence_text: str, missing_details: tuple[str, ...]) -> str:
    parts = [INSTRUCTIONS, f"Retrieved evidence\n{evidence_text}"]
    if missing_details:
        missing_block = "\n".join(f"- {item}" for item in missing_details)
        parts.append(
            "Undocumented requested details (state clearly that these are not "
            f"specified and offer support team review):\n{missing_block}"
        )
    return "\n\n".join(parts)


def _to_evidence_inputs(chunks: tuple[ChunkRecord, ...]) -> list[EvidenceChunkInput]:
    return [
        EvidenceChunkInput(
            chunk_id=c.chunk_id,
            parent_id=c.parent_id,
            product=c.product,
            intent=c.intent,
            text=c.text,
        )
        for c in chunks
    ]


def _build_correction_prompt(
    question: str,
    draft: str,
    issues: list[VerificationIssue],
) -> str:
    feedback = "\n".join(
        f"- [{issue.category}] {issue.explanation} Fix: {issue.suggested_correction}"
        for issue in issues
    )
    return (
        f"Customer question:\n{question}\n\n"
        f"Previous draft:\n{draft}\n\n"
        "Revise the previous draft to fix every issue listed below:\n"
        f"{feedback}\n\n"
        "Revision rules:\n"
        "- Preserve all valid documented facts from the previous draft and do not "
        "omit required details from the Retrieved evidence.\n"
        "- Remove ONLY the unsupported claims or violations; never invent alternative "
        "ingredients (such as milk alternatives, plant milk, or cream).\n"
        "- Match the customer's language (English or Hinglish) where practical."
    )


def _sum_optional(values: list[int | None]) -> int | None:
    present = [v for v in values if v is not None]
    return sum(present) if present else None


def _safe_fallback_for(
    retrieval_status: str,
    issues: list[VerificationIssue],
    *,
    intent: str | None = None,
) -> str:
    if retrieval_status == "UNSUPPORTED":
        return ABSTENTION_ANSWER
    has_medical_issue = any(i.category == "MEDICAL_SAFETY_VIOLATION" for i in issues)
    if intent == "MEDICAL_SAFETY" or (intent is None and has_medical_issue):
        return MEDICAL_FALLBACK_ANSWER
    return SAFE_FALLBACK_ANSWER


async def _run_verification(
    question: str,
    answer: str,
    retrieval_status: str,
    evidence_inputs: list[EvidenceChunkInput],
    evidence_text: str,
    missing_details: tuple[str, ...],
    mode: VerificationMode,
    provider: Provider,
    model: str,
    *,
    overview: bool = False,
) -> tuple[VerificationResult, float, float, Usage | None, str | None]:
    det = verify_answer(
        question,
        answer,
        retrieval_status,
        evidence_inputs,
        missing_details,
        overview=overview,
    )
    det_ms = det.verification_latency_ms
    if mode != "llm" or not hasattr(provider, "generate_structured"):
        return det, det_ms, 0.0, None, None

    verifier_prompt = build_llm_verifier_prompt(
        question, evidence_text, answer, missing_details
    )
    v_start = perf_counter()
    try:
        v_reply = await provider.generate_structured(
            model,
            LLM_VERIFIER_SYSTEM_PROMPT,
            verifier_prompt,
            "answer_verification",
            LLM_VERIFIER_SCHEMA,
        )
    except ProviderError as exc:
        return det, det_ms, (perf_counter() - v_start) * 1000, exc.usage, str(exc)
    v_ms = (perf_counter() - v_start) * 1000
    try:
        parsed = parse_llm_verifier_response(v_reply.answer)
    except ValueError:
        return (
            det,
            det_ms,
            v_ms,
            v_reply.usage,
            "invalid_verifier_structured_output",
        )
    combined = combine_verifications(
        det, parsed, v_ms, [c.chunk_id for c in evidence_inputs]
    )
    return combined, det_ms, v_ms, v_reply.usage, None


def _to_catalog_category(product: ProductHint | None) -> ProductCategory | None:
    if product in {"original_cold_brew", "cold_brew_bottle", "homemade_cold_brew"}:
        return "cold_brew"
    if product == "instant_coffee":
        return "instant_coffee"
    if product == "coffee_beans":
        return "coffee_beans"
    return None


def _direct_response_result(
    *,
    question: str,
    model: str,
    route_start: float,
    answer: str,
    retrieval_status: str,
    verification_mode: VerificationMode,
    intent: str,
    resolved_question: str,
    active_product: str | None,
    preparation_preference: str | None = None,
    temperature_preference: str | None = None,
    product_preference: str | None = None,
    verify_catalogue: bool = False,
    has_verified_prices: bool = False,
) -> Result:
    det_ms = 0.0
    ver_decision = "PASS"
    ver_issues: list[str] = []
    fallback_used = False
    final_answer = answer
    if verify_catalogue and verification_mode != "off":
        ver = verify_catalogue_policy(answer, has_verified_prices=has_verified_prices)
        det_ms = ver.verification_latency_ms
        ver_decision = ver.decision
        ver_issues = [f"{i.category}: {i.explanation}" for i in ver.issues]
        if ver.decision != "PASS":
            final_answer = SAFE_FALLBACK_ANSWER
            ver_decision = "ABSTAIN"
            fallback_used = True
    return Result(
        question,
        model,
        (perf_counter() - route_start) * 1000,
        "ok",
        answer=final_answer,
        retrieval_status=retrieval_status,
        retrieved_chunk_ids=[],
        retrieval_latency_ms=0.0,
        llm_latency_ms=0.0,
        context_tokens=0,
        corrective_retried=False,
        verification_mode=verification_mode,
        initial_answer=answer,
        initial_latency_ms=0.0,
        deterministic_verification_ms=det_ms,
        llm_verification_ms=0.0,
        initial_verification_decision=ver_decision if not fallback_used else "REVISE",
        initial_verification_issues=ver_issues,
        final_verification_decision=ver_decision,
        fallback_used=fallback_used,
        intent=intent,
        resolved_question=resolved_question,
        active_product=active_product,
        preparation_preference=preparation_preference,
        temperature_preference=temperature_preference,
        product_preference=product_preference,
    )


async def ask(
    question: str,
    provider: Provider,
    model: str,
    kb: Path = DEFAULT_KB_PATH,
    retriever: KnowledgeRetriever | None = None,
    verification_mode: VerificationMode = "deterministic",
    *,
    history: Sequence[ChatHistoryTurn | dict[str, str]] | None = None,
    catalogue: ProductCatalogue | None = None,
) -> Result:
    if not question.strip():
        raise ValueError("A question is required")

    route_start = perf_counter()
    context = extract_conversation_context(history)
    resolution = resolve_with_context(question, classify_intent(question), context)
    route = resolution.route
    effective_question = resolution.resolved_question
    is_overview = route.intent == "PRODUCT_DISCOVERY"

    def _direct(
        ans: str,
        *,
        r_status: str = "DIRECT",
        verify_cat: bool = False,
        verified_prices: bool = False,
    ) -> Result:
        return _direct_response_result(
            question=question,
            model=model,
            route_start=route_start,
            answer=ans,
            retrieval_status=r_status,
            verification_mode=verification_mode,
            intent=route.intent,
            resolved_question=effective_question,
            active_product=resolution.active_product,
            preparation_preference=resolution.preparation_preference,
            temperature_preference=resolution.temperature_preference,
            product_preference=resolution.product_preference,
            verify_catalogue=verify_cat,
            has_verified_prices=verified_prices,
        )

    social_answer = deterministic_social_response(route)
    if social_answer is not None:
        if route.intent == "GENERAL_COFFEE" and resolution.offered_categories:
            social_answer = (
                "Yes, I'm here to help with Daily Brew coffee! Would you like "
                "details on Original bottled cold brew, instant coffee, or whole "
                "coffee beans—or help choosing one based on how you like your coffee?"
            )
        return _direct(social_answer)

    if route.needs_clarification or (
        route.intent == "PRODUCT_DISCOVERY" and route.product_hint is None
    ):
        if route.intent == "CAFFEINE":
            clarify = (
                "Could you let me know which Daily Brew coffee you mean—our 200 ml "
                "cold brew bottle or a cup of instant coffee? If you'd like to "
                "compare both, just ask!"
            )
        elif route.intent == "PRODUCT_DISCOVERY":
            clarify = (
                "Are you asking about Original bottled cold brew, instant coffee, "
                "or whole coffee beans?"
            )
        else:
            clarify = (
                "Which Daily Brew coffee would you like preparation steps for—"
                "homemade cold brew, Original bottled cold brew, instant coffee, or "
                "whole coffee beans?"
            )
        return _direct(clarify)

    if route.intent == "PRODUCT_LIST":
        active_catalogue = catalogue or ProductCatalogue.from_kb(kb)
        list_answer = build_product_list_response(
            active_catalogue, hinglish=route.is_hinglish
        )
        return _direct(
            list_answer,
            r_status="CATALOGUE",
            verify_cat=True,
            verified_prices=active_catalogue.has_verified_prices,
        )

    if route.intent == "PRODUCT_COMPARISON":
        active_catalogue = catalogue or ProductCatalogue.from_kb(kb)
        comp_answer = build_product_comparison_response(
            active_catalogue, hinglish=route.is_hinglish
        )
        return _direct(
            comp_answer,
            r_status="CATALOGUE",
            verify_cat=True,
            verified_prices=active_catalogue.has_verified_prices,
        )

    if route.intent == "POPULARITY_QUERY":
        active_catalogue = catalogue or ProductCatalogue.from_kb(kb)
        pop_answer = build_popularity_response(
            active_catalogue,
            preparation_preference=resolution.preparation_preference,
            temperature_preference=resolution.temperature_preference,
            product_preference=resolution.product_preference,
            hinglish=route.is_hinglish,
        )
        return _direct(
            pop_answer,
            r_status="CATALOGUE",
            verify_cat=True,
            verified_prices=active_catalogue.has_verified_prices,
        )

    if route.intent == "BUDGET_QUERY":
        active_catalogue = catalogue or ProductCatalogue.from_kb(kb)
        budget_answer = build_budget_response(
            active_catalogue,
            route.budget,
            category=_to_catalog_category(route.product_hint),
        )
        return _direct(
            budget_answer,
            r_status="CATALOGUE",
            verify_cat=True,
            verified_prices=active_catalogue.has_verified_prices,
        )

    if route.intent in {"PRODUCT_RECOMMENDATION", "PREFERENCE_DISCOVERY"}:
        active_catalogue = catalogue or ProductCatalogue.from_kb(kb)
        if (
            active_catalogue.has_verified_prices
            and route.intent == "PRODUCT_RECOMMENDATION"
        ):
            rec_answer = build_recommendation_response(
                active_catalogue,
                category=_to_catalog_category(route.product_hint),
            )
        else:
            rec_answer = build_guided_recommendation_response(
                active_catalogue,
                preparation_preference=resolution.preparation_preference,
                temperature_preference=resolution.temperature_preference,
                product_preference=resolution.product_preference,
                is_switch=route.product_switch,
                hinglish=route.is_hinglish,
            )
        return _direct(
            rec_answer,
            r_status="CATALOGUE",
            verify_cat=True,
            verified_prices=active_catalogue.has_verified_prices,
        )

    active_retriever = retriever or get_retriever(kb)
    if is_overview and route.product_hint is not None:
        retrieval = active_retriever.search_product_overview(
            route.product_hint, effective_question
        )
    else:
        retrieval = active_retriever.search(effective_question)
    chunk_ids = [chunk.chunk_id for chunk in retrieval.chunks]

    if retrieval.status == "UNSUPPORTED":
        ver_result = verify_answer(
            effective_question, ABSTENTION_ANSWER, "UNSUPPORTED", [], ()
        )
        return Result(
            question,
            model,
            retrieval.retrieval_latency_ms + ver_result.verification_latency_ms,
            "ok",
            answer=ABSTENTION_ANSWER,
            retrieval_status=retrieval.status,
            retrieved_chunk_ids=chunk_ids,
            retrieval_latency_ms=retrieval.retrieval_latency_ms,
            llm_latency_ms=0.0,
            context_tokens=0,
            corrective_retried=retrieval.corrective_retried,
            verification_mode=verification_mode,
            initial_answer=ABSTENTION_ANSWER,
            initial_latency_ms=0.0,
            deterministic_verification_ms=ver_result.verification_latency_ms,
            llm_verification_ms=0.0,
            initial_verification_decision=ver_result.decision,
            final_verification_decision=ver_result.decision,
            intent=route.intent,
            resolved_question=effective_question,
            active_product=resolution.active_product,
        )

    evidence_text = format_evidence(retrieval.chunks)
    evidence_inputs = _to_evidence_inputs(retrieval.chunks)
    system = _build_system_prompt(evidence_text, retrieval.missing_details)

    start = perf_counter()
    try:
        reply = await provider.generate(model, system, effective_question)
    except ProviderError as exc:
        init_ms = (perf_counter() - start) * 1000
        usage = exc.usage
        return Result(
            question,
            model,
            retrieval.retrieval_latency_ms + init_ms,
            "error",
            error=str(exc),
            answer=None,
            input_tokens=usage.prompt_tokens if usage else None,
            output_tokens=usage.completion_tokens if usage else None,
            total_tokens=usage.total_tokens if usage else None,
            cached_input_tokens=usage.cached_input_tokens if usage else None,
            retrieval_status=retrieval.status,
            retrieved_chunk_ids=chunk_ids,
            retrieval_latency_ms=retrieval.retrieval_latency_ms,
            llm_latency_ms=init_ms,
            context_tokens=retrieval.context_tokens,
            corrective_retried=retrieval.corrective_retried,
            verification_mode=verification_mode,
            initial_latency_ms=init_ms,
            initial_input_tokens=usage.prompt_tokens if usage else None,
            initial_output_tokens=usage.completion_tokens if usage else None,
            initial_total_tokens=usage.total_tokens if usage else None,
        )

    init_ms = (perf_counter() - start) * 1000
    init_answer = reply.answer
    init_usage = reply.usage

    if verification_mode == "off":
        return Result(
            question,
            model,
            retrieval.retrieval_latency_ms + init_ms,
            "ok",
            answer=init_answer,
            input_tokens=init_usage.prompt_tokens if init_usage else None,
            output_tokens=init_usage.completion_tokens if init_usage else None,
            total_tokens=init_usage.total_tokens if init_usage else None,
            cached_input_tokens=init_usage.cached_input_tokens if init_usage else None,
            retrieval_status=retrieval.status,
            retrieved_chunk_ids=chunk_ids,
            retrieval_latency_ms=retrieval.retrieval_latency_ms,
            llm_latency_ms=init_ms,
            context_tokens=retrieval.context_tokens,
            corrective_retried=retrieval.corrective_retried,
            verification_mode="off",
            initial_answer=init_answer,
            initial_latency_ms=init_ms,
            initial_input_tokens=init_usage.prompt_tokens if init_usage else None,
            initial_output_tokens=(
                init_usage.completion_tokens if init_usage else None
            ),
            initial_total_tokens=init_usage.total_tokens if init_usage else None,
        )

    (
        ver1,
        det_ms1,
        llm_ver_ms1,
        v_usage1,
        v_err1,
    ) = await _run_verification(
        effective_question,
        init_answer,
        retrieval.status,
        evidence_inputs,
        evidence_text,
        retrieval.missing_details,
        verification_mode,
        provider,
        model,
        overview=is_overview,
    )
    if v_err1 is not None:
        total_llm_ms = init_ms + llm_ver_ms1
        return Result(
            question,
            model,
            retrieval.retrieval_latency_ms + det_ms1 + total_llm_ms,
            "error",
            error=v_err1,
            answer=None,
            input_tokens=_sum_optional(
                [
                    init_usage.prompt_tokens if init_usage else None,
                    v_usage1.prompt_tokens if v_usage1 else None,
                ]
            ),
            output_tokens=_sum_optional(
                [
                    init_usage.completion_tokens if init_usage else None,
                    v_usage1.completion_tokens if v_usage1 else None,
                ]
            ),
            total_tokens=_sum_optional(
                [
                    init_usage.total_tokens if init_usage else None,
                    v_usage1.total_tokens if v_usage1 else None,
                ]
            ),
            cached_input_tokens=_sum_optional(
                [
                    init_usage.cached_input_tokens if init_usage else None,
                    v_usage1.cached_input_tokens if v_usage1 else None,
                ]
            ),
            retrieval_status=retrieval.status,
            retrieved_chunk_ids=chunk_ids,
            retrieval_latency_ms=retrieval.retrieval_latency_ms,
            llm_latency_ms=total_llm_ms,
            context_tokens=retrieval.context_tokens,
            corrective_retried=retrieval.corrective_retried,
            verification_mode=verification_mode,
            initial_answer=init_answer,
            initial_latency_ms=init_ms,
            initial_input_tokens=init_usage.prompt_tokens if init_usage else None,
            initial_output_tokens=(
                init_usage.completion_tokens if init_usage else None
            ),
            initial_total_tokens=init_usage.total_tokens if init_usage else None,
            deterministic_verification_ms=det_ms1,
            llm_verification_ms=llm_ver_ms1,
            verification_input_tokens=v_usage1.prompt_tokens if v_usage1 else None,
            verification_output_tokens=(
                v_usage1.completion_tokens if v_usage1 else None
            ),
            verification_total_tokens=v_usage1.total_tokens if v_usage1 else None,
        )

    init_issue_labels = [f"{i.category}: {i.explanation}" for i in ver1.issues]
    final_answer = init_answer
    final_decision = ver1.decision
    fallback_used = False
    repair_attempted = False
    repair_succeeded = False
    repair_latency_ms: float | None = None
    corr_attempted = False
    corr_ms = 0.0
    corr_usage: Usage | None = None
    corr_error: str | None = None
    det_ms_total = det_ms1
    llm_ver_ms_total = llm_ver_ms1
    v_usage2: Usage | None = None

    if ver1.decision == "ABSTAIN":
        final_answer = _safe_fallback_for(
            retrieval.status, ver1.issues, intent=route.intent
        )
        fallback_used = True
    elif ver1.decision == "REVISE":
        repaired = repair_serving_response(
            question, retrieval.status, evidence_inputs, ver1.issues
        )
        if repaired is not None:
            repair_attempted = True
            repair_latency_ms = repaired.repair_latency_ms
            (
                rep_ver,
                rep_det_ms,
                rep_llm_ms,
                rep_usage,
                rep_err,
            ) = await _run_verification(
                effective_question,
                repaired.answer,
                retrieval.status,
                evidence_inputs,
                evidence_text,
                retrieval.missing_details,
                verification_mode,
                provider,
                model,
                overview=is_overview,
            )
            det_ms_total += rep_det_ms
            llm_ver_ms_total += rep_llm_ms
            if rep_usage is not None:
                v_usage2 = rep_usage
            if rep_err is None and rep_ver.decision == "PASS":
                repair_succeeded = True
                final_answer = repaired.answer
                final_decision = "PASS"

        if not repair_succeeded:
            corr_attempted = True
            corr_prompt = _build_correction_prompt(
                effective_question, init_answer, ver1.issues
            )
            c_start = perf_counter()
            try:
                c_reply = await provider.generate(model, system, corr_prompt)
            except ProviderError as exc:
                corr_ms = (perf_counter() - c_start) * 1000
                corr_error = str(exc) or "provider_error"
                if exc.usage is not None:
                    corr_usage = exc.usage
                final_answer = _safe_fallback_for(
                    retrieval.status, ver1.issues, intent=route.intent
                )
                final_decision = "ABSTAIN"
                fallback_used = True
            else:
                corr_ms = (perf_counter() - c_start) * 1000
                corr_usage = c_reply.usage
                ver2, det_ms2, llm_ver_ms2, v_usage2, v_err2 = await _run_verification(
                    effective_question,
                    c_reply.answer,
                    retrieval.status,
                    evidence_inputs,
                    evidence_text,
                    retrieval.missing_details,
                    verification_mode,
                    provider,
                    model,
                    overview=is_overview,
                )
                det_ms_total += det_ms2
                llm_ver_ms_total += llm_ver_ms2
                if v_err2 is None and ver2.decision == "PASS":
                    final_answer = c_reply.answer
                    final_decision = "PASS"
                else:
                    final_answer = _safe_fallback_for(
                        retrieval.status,
                        ver2.issues if v_err2 is None else ver1.issues,
                        intent=route.intent,
                    )
                    final_decision = "ABSTAIN"
                    fallback_used = True

    total_llm_ms = init_ms + corr_ms + llm_ver_ms_total
    total_latency_ms = (
        retrieval.retrieval_latency_ms
        + (repair_latency_ms or 0.0)
        + det_ms_total
        + total_llm_ms
    )
    ver_in = _sum_optional(
        [
            v_usage1.prompt_tokens if v_usage1 else None,
            v_usage2.prompt_tokens if v_usage2 else None,
        ]
    )
    ver_out = _sum_optional(
        [
            v_usage1.completion_tokens if v_usage1 else None,
            v_usage2.completion_tokens if v_usage2 else None,
        ]
    )
    ver_tot = _sum_optional(
        [
            v_usage1.total_tokens if v_usage1 else None,
            v_usage2.total_tokens if v_usage2 else None,
        ]
    )

    return Result(
        question,
        model,
        total_latency_ms,
        "ok",
        answer=final_answer,
        input_tokens=_sum_optional(
            [
                init_usage.prompt_tokens if init_usage else None,
                corr_usage.prompt_tokens if corr_usage else None,
                ver_in,
            ]
        ),
        output_tokens=_sum_optional(
            [
                init_usage.completion_tokens if init_usage else None,
                corr_usage.completion_tokens if corr_usage else None,
                ver_out,
            ]
        ),
        total_tokens=_sum_optional(
            [
                init_usage.total_tokens if init_usage else None,
                corr_usage.total_tokens if corr_usage else None,
                ver_tot,
            ]
        ),
        cached_input_tokens=_sum_optional(
            [
                init_usage.cached_input_tokens if init_usage else None,
                corr_usage.cached_input_tokens if corr_usage else None,
                v_usage1.cached_input_tokens if v_usage1 else None,
                v_usage2.cached_input_tokens if v_usage2 else None,
            ]
        ),
        retrieval_status=retrieval.status,
        retrieved_chunk_ids=chunk_ids,
        retrieval_latency_ms=retrieval.retrieval_latency_ms,
        llm_latency_ms=total_llm_ms,
        context_tokens=retrieval.context_tokens,
        corrective_retried=retrieval.corrective_retried,
        verification_mode=verification_mode,
        initial_answer=init_answer,
        initial_latency_ms=init_ms,
        initial_input_tokens=init_usage.prompt_tokens if init_usage else None,
        initial_output_tokens=init_usage.completion_tokens if init_usage else None,
        initial_total_tokens=init_usage.total_tokens if init_usage else None,
        deterministic_verification_ms=det_ms_total,
        llm_verification_ms=llm_ver_ms_total,
        verification_input_tokens=ver_in,
        verification_output_tokens=ver_out,
        verification_total_tokens=ver_tot,
        initial_verification_decision=ver1.decision,
        initial_verification_issues=init_issue_labels,
        correction_attempted=corr_attempted,
        correction_latency_ms=corr_ms if corr_attempted else None,
        correction_input_tokens=corr_usage.prompt_tokens if corr_usage else None,
        correction_output_tokens=corr_usage.completion_tokens if corr_usage else None,
        correction_total_tokens=corr_usage.total_tokens if corr_usage else None,
        final_verification_decision=final_decision,
        fallback_used=fallback_used,
        repair_attempted=repair_attempted,
        repair_succeeded=repair_succeeded,
        repair_latency_ms=repair_latency_ms,
        correction_error=corr_error,
        intent=route.intent,
        resolved_question=effective_question,
        active_product=resolution.active_product,
        preparation_preference=resolution.preparation_preference,
        temperature_preference=resolution.temperature_preference,
        product_preference=resolution.product_preference,
    )
