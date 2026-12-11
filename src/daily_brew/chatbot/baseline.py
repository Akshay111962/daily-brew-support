from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

from daily_brew.chatbot.knowledge import load_knowledge
from daily_brew.chatbot.provider import Provider, ProviderError

INSTRUCTIONS = """You are Brew Buddy, the friendly assistant for Daily Brew coffee.
Answer the customer's English or Hinglish question directly and briefly.
Use only the relevant facts explicitly stated under Knowledge base. Never infer
missing details or add tips, ingredients, flavorings, filters, storage advice,
alternatives, remedies or policies. If undocumented, say you are not sure and
offer to connect the customer to the support team.
For pregnancy, heart conditions or medications, state KB-003's food/medicine
distinction explicitly and advise consulting their doctor. Never give medical advice,
personal safety clearance, caffeine limits, doses, diagnoses or treatment.
Acknowledge complaints. Ask for the order number and offer support review when
applicable. Never promise a remedy or claim to have performed a support action."""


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
