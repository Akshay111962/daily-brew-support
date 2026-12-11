from __future__ import annotations

import threading
from collections import deque
from time import monotonic

from daily_brew.chatbot.baseline import Result, ask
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
    ) -> None:
        self.retriever = retriever
        self.provider = provider
        self.model = model
        self.verification_mode: VerificationMode = verification_mode

    async def answer_question(self, question: str) -> Result:
        return await ask(
            question,
            self.provider,
            self.model,
            retriever=self.retriever,
            verification_mode=self.verification_mode,
        )


class SlidingWindowRateLimiter:
    def __init__(self, limit_per_minute: int, window_seconds: float = 60.0) -> None:
        self.limit = limit_per_minute
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, client_key: str) -> bool:
        now = monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._hits.setdefault(client_key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.limit:
                return False
            bucket.append(now)
            return True
