from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

from daily_brew.chatbot.knowledge import load_knowledge
from daily_brew.chatbot.provider import Provider, ProviderError

INSTRUCTIONS = """You are Brew Buddy, the friendly assistant for Daily Brew coffee.
Answer ONLY using the knowledge base provided.
If the answer is not available in the knowledge base, say you are not sure
and offer to connect the customer to the support team.
Never give medical advice.
Do not invent product information, prices, offers, delivery commitments
or company policies. You can offer a handoff but cannot complete one."""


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


async def ask(
    question: str, provider: Provider, model: str, kb: Path = Path("kb/entries.json")
) -> Result:
    if not question.strip():
        raise ValueError("A question is required")
    system = f"{INSTRUCTIONS}\n\nKnowledge base\n{load_knowledge(kb)}"
    start = perf_counter()
    try:
        reply = await provider.generate(model, system, question)
    except ProviderError as exc:
        error, answer, usage = str(exc), None, exc.usage
    else:
        error, answer, usage = None, reply.answer, reply.usage
    return Result(
        question,
        model,
        (perf_counter() - start) * 1000,
        "error" if error else "ok",
        error=error,
        answer=answer,
        input_tokens=usage.prompt_tokens if usage else None,
        output_tokens=usage.completion_tokens if usage else None,
        total_tokens=usage.total_tokens if usage else None,
        cached_input_tokens=usage.cached_input_tokens if usage else None,
    )
