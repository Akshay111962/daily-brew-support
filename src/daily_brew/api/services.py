from __future__ import annotations

from collections.abc import AsyncIterator, Callable, Sequence
from contextlib import aclosing
from dataclasses import replace

from daily_brew.business.service import BusinessService
from daily_brew.chatbot.baseline import Result, ask, stream_ask
from daily_brew.chatbot.catalogue import ProductCatalogue
from daily_brew.chatbot.context import ChatHistoryTurn
from daily_brew.chatbot.memory import (
    ConversationMemory,
    ConversationMemoryStore,
    generate_session_token,
)
from daily_brew.chatbot.provider import Provider
from daily_brew.chatbot.retrieval import KnowledgeRetriever
from daily_brew.chatbot.verification import VerificationMode

ChatSession = tuple[str, ConversationMemory, str]


class BrewBuddyService:
    def __init__(
        self,
        retriever: KnowledgeRetriever,
        provider: Provider,
        model: str,
        verification_mode: VerificationMode = "deterministic",
        catalogue: ProductCatalogue | None = None,
        business_service: BusinessService | None = None,
        memory_store: ConversationMemoryStore | None = None,
        session_provider: Callable[[str | None], Provider] | None = None,
    ) -> None:
        self.retriever = retriever
        self.provider = provider
        self.model = model
        self.verification_mode: VerificationMode = verification_mode
        self.catalogue = catalogue
        self.business_service = business_service
        self.memory_store = memory_store
        self.session_provider = session_provider

    def _provider(self, token: str | None, status: str | None) -> Provider:
        if self.session_provider is None:
            return self.provider
        return self.session_provider(token if status == "persisted" else None)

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
            business_service=self.business_service,
        )

    async def load_or_create_memory(self, token: str | None) -> ChatSession:
        if self.memory_store is None:
            fresh = generate_session_token()
            return fresh, ConversationMemory.new(fresh), "ephemeral_dev"
        if token:
            loaded = await self.memory_store.load(token)
            if loaded.status == "degraded":
                fresh = generate_session_token()
                return fresh, ConversationMemory.new(fresh), "degraded"
            if loaded.memory is not None:
                return (
                    token,
                    loaded.memory,
                    ("persisted" if loaded.status == "loaded" else loaded.status),
                )
        fresh = generate_session_token()
        return fresh, ConversationMemory.new(fresh), "missing"

    async def answer_with_session(
        self,
        question: str,
        *,
        session_token: str | None = None,
        session: ChatSession | None = None,
        history: Sequence[ChatHistoryTurn] | None = None,
    ) -> tuple[Result, str, ConversationMemory]:
        token, mem, load_status = session or await self.load_or_create_memory(
            session_token
        )
        result = await ask(
            question,
            self._provider(token, load_status),
            self.model,
            retriever=self.retriever,
            verification_mode=self.verification_mode,
            history=history,
            catalogue=self.catalogue,
            business_service=self.business_service,
            memory=mem,
        )
        mem_status = load_status
        if self.memory_store is not None and result.status == "ok":
            save_res = await self.memory_store.save(token, mem)
            mem_status = save_res.status
            if load_status == "degraded":
                mem_status = "degraded"
        return replace(result, memory_status=mem_status), token, mem

    async def stream_with_session(
        self,
        question: str,
        *,
        session: ChatSession | None = None,
        history: Sequence[ChatHistoryTurn] | None = None,
    ) -> AsyncIterator[tuple[str, str | Result]]:
        token, mem, load_status = session if session else (None, None, None)
        stream = stream_ask(
            question,
            self._provider(token, load_status),
            self.model,
            retriever=self.retriever,
            verification_mode=self.verification_mode,
            history=history,
            catalogue=self.catalogue,
            business_service=self.business_service,
            memory=mem,
        )
        async with aclosing(stream):
            async for kind, data in stream:
                if kind == "done" and isinstance(data, Result):
                    mem_status = load_status
                    if (
                        self.memory_store is not None
                        and token is not None
                        and mem is not None
                        and data.status == "ok"
                    ):
                        save_res = await self.memory_store.save(token, mem)
                        mem_status = save_res.status
                        if load_status == "degraded":
                            mem_status = "degraded"
                    yield ("done", replace(data, memory_status=mem_status))
                else:
                    yield (kind, data)
