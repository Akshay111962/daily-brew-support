from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from daily_brew.chatbot.context import MAX_HISTORY_TURNS, ChatHistoryTurn


class ChatRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    question: str = Field(min_length=1, max_length=500)
    history: list[ChatHistoryTurn] = Field(
        default_factory=list, max_length=MAX_HISTORY_TURNS
    )


class ChatResponse(BaseModel):
    answer: str
    status: Literal["answered", "abstained"]
    retrieval_status: str
    verification_decision: str
    correction_attempted: bool
    intent: str | None = None
    execution_route: str | None = None
    memory_status: str | None = None
    products: list[dict[str, Any]] = Field(default_factory=list)
    outlets: list[dict[str, Any]] = Field(default_factory=list)
    suggested_followups: list[str] = Field(default_factory=list)


class ChatSessionMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    intent: str | None = None
    timestamp: str = ""


class ChatSessionResponse(BaseModel):
    conversation_id: str | None = None
    memory_status: str
    messages: list[ChatSessionMessage] = Field(default_factory=list)
    active_product: str | None = None
    preferred_outlet: str | None = None
    preferred_coffee: str | None = None
    budget_inr: float | None = None


class ChatSessionResetResponse(BaseModel):
    status: Literal["reset"]
    memory_status: str


class ReadinessResponse(BaseModel):
    status: Literal["ready", "not_ready"]
    reason: str | None = None
