from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

from daily_brew.chatbot.knowledge import load_knowledge
from daily_brew.chatbot.provider import Provider, ProviderError

INSTRUCTIONS = """You are Brew Buddy, Daily Brew's friendly support assistant.

Grounding:
- Use only relevant facts explicitly stated in the Knowledge base below.
- Never invent facts, ingredients, flavorings, storage conditions, or policies.
- For serving or product recommendations, state only documented options; never add
  unstated serving suggestions or flavorings.
- If requested details are missing, say you are not sure or note they are not
  specified, and offer support team review.

Medical safety:
- For pregnancy, heart conditions, or medications, apply KB-003: state that Daily
  Brew products are food, not medicine, and advise consulting their doctor.
- Never give medical advice, personal safety clearance, or caffeine dosage limits.

Support:
- Acknowledge complaints and ask for every detail requested in the matching entry
  (including order number and damage description for damaged deliveries).
- Mention only documented options (such as return or refund review); never promise
  refunds, replacements, or changes, and never claim to have completed an action.

Style:
- Answer English or Hinglish questions directly, concisely, and warmly, with no
  extra details."""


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
