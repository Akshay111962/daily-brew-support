from __future__ import annotations

from collections.abc import Sequence

from daily_brew.chatbot.baseline import Result, ask
from daily_brew.chatbot.catalogue import ProductCatalogue
from daily_brew.chatbot.context import ChatHistoryTurn
from daily_brew.chatbot.provider import Provider
from daily_brew.chatbot.retrieval import KnowledgeRetriever
from daily_brew.chatbot.verification import VerificationMode


class BrewBuddyService:
    def __init__(
        self,
        retriever: KnowledgeRetriever,
        provider: Provider,
        model: str,
        verification_mode: VerificationMode = "deterministic",
        catalogue: ProductCatalogue | None = None,
    ) -> None:
        self.retriever = retriever
        self.provider = provider
        self.model = model
        self.verification_mode: VerificationMode = verification_mode
        self.catalogue = catalogue

    async def answer_question(
        self,
        question: str,
        *,
        history: Sequence[ChatHistoryTurn] | None = None,
    ) -> Result:
        return await ask(
            question,
            self.provider,
            self.model,
            retriever=self.retriever,
            verification_mode=self.verification_mode,
            history=history,
            catalogue=self.catalogue,
        )
