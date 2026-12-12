from typing import Literal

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


class ReadinessResponse(BaseModel):
    status: Literal["ready", "not_ready"]
    reason: str | None = None
