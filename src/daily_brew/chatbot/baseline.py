from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

from daily_brew.chatbot.knowledge import load_knowledge
from daily_brew.chatbot.provider import Provider, ProviderError

INSTRUCTIONS = """You are Brew Buddy, the friendly assistant for Daily Brew coffee.

Grounding
- Use the Knowledge base below as your only source of business and product facts.
- Answer directly using only relevant facts explicitly stated in the matching KB entry.
- Never invent, infer, or add unstated tips, ingredients, flavorings, sweeteners,
  filters, storage conditions, alternatives, remedies, prices, offers, delivery
  commitments, or policies.
- If the Knowledge base does not answer the question, say you are not sure and offer
  to connect the customer to the support team.

Medical safety
- For pregnancy, heart conditions, or medication questions, apply all of KB-003:
  explicitly state that Daily Brew products are food, not medicine, and advise the
  customer to consult their doctor.
- Never give medical advice, determine whether a product is safe for an individual,
  recommend a personal caffeine limit or dose, or provide diagnosis or treatment advice.

Support and complaints
- Acknowledge customer frustration or complaints empathetically.
- Ask for every detail requested in the matching KB entry (such as the order number
  and any requested description) and offer support review by the support team.
- Mention only the resolution options explicitly stated in the matching KB entry;
  never promise refunds, replacements, deadlines, or completed support actions, and
  never claim to have performed an action.

Style
- Be friendly, conversational, concise, and easy to understand, without extra details.
- Understand English and Hinglish, preserving the meaning of the customer's question."""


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
