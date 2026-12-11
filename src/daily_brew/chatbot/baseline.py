from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

from daily_brew.chatbot.provider import Provider, ProviderError
from daily_brew.chatbot.retrieval import (
    DEFAULT_KB_PATH,
    KnowledgeRetriever,
    format_evidence,
    get_retriever,
)

INSTRUCTIONS = """You are Brew Buddy, Daily Brew's friendly support assistant.

Grounding:
- Only the Retrieved evidence below is authoritative; never use general model
  knowledge to fill missing business facts.
- Do not mix facts from unrelated products. Do not invent missing steps,
  ingredients, flavorings, storage rules, or policies.
- Include all relevant documented details from the retrieved evidence (such as exact
  temperatures, durations, ratios, and straining steps).
- For serving or product choices, state only documented options; never add unstated
  serving suggestions, cream, sweeteners, or flavorings.
- State clearly when any requested information is not documented, and offer to
  connect the customer to the support team.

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
    "I'm not sure about that because that information is not in our knowledge base. "
    "I can connect you to our support team for help."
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


def _build_system_prompt(evidence_text: str, missing_details: tuple[str, ...]) -> str:
    parts = [INSTRUCTIONS, f"Retrieved evidence\n{evidence_text}"]
    if missing_details:
        missing_block = "\n".join(f"- {item}" for item in missing_details)
        parts.append(
            "Undocumented requested details (state clearly that these are not "
            f"specified and offer support team review):\n{missing_block}"
        )
    return "\n\n".join(parts)


async def ask(
    question: str,
    provider: Provider,
    model: str,
    kb: Path = DEFAULT_KB_PATH,
    retriever: KnowledgeRetriever | None = None,
) -> Result:
    if not question.strip():
        raise ValueError("A question is required")
    active_retriever = retriever or get_retriever(kb)
    retrieval = active_retriever.search(question)
    chunk_ids = [chunk.chunk_id for chunk in retrieval.chunks]

    if retrieval.status == "UNSUPPORTED":
        return Result(
            question,
            model,
            retrieval.retrieval_latency_ms,
            "ok",
            answer=ABSTENTION_ANSWER,
            retrieval_status=retrieval.status,
            retrieved_chunk_ids=chunk_ids,
            retrieval_latency_ms=retrieval.retrieval_latency_ms,
            llm_latency_ms=0.0,
            context_tokens=0,
            corrective_retried=retrieval.corrective_retried,
        )

    evidence_text = format_evidence(retrieval.chunks)
    system = _build_system_prompt(evidence_text, retrieval.missing_details)
    start = perf_counter()
    try:
        reply = await provider.generate(model, system, question)
    except ProviderError as exc:
        error, answer, usage = str(exc), None, exc.usage
    else:
        error, answer, usage = None, reply.answer, reply.usage
    llm_latency_ms = (perf_counter() - start) * 1000
    return Result(
        question,
        model,
        retrieval.retrieval_latency_ms + llm_latency_ms,
        "error" if error else "ok",
        error=error,
        answer=answer,
        input_tokens=usage.prompt_tokens if usage else None,
        output_tokens=usage.completion_tokens if usage else None,
        total_tokens=usage.total_tokens if usage else None,
        cached_input_tokens=usage.cached_input_tokens if usage else None,
        retrieval_status=retrieval.status,
        retrieved_chunk_ids=chunk_ids,
        retrieval_latency_ms=retrieval.retrieval_latency_ms,
        llm_latency_ms=llm_latency_ms,
        context_tokens=retrieval.context_tokens,
        corrective_retried=retrieval.corrective_retried,
    )
