import asyncio
from dataclasses import dataclass
from typing import Annotated, Protocol, Self

import httpx
from pydantic import BaseModel, Field, StrictInt, ValidationError, model_validator

from daily_brew.core.config import LLMSettings

Count = Annotated[StrictInt, Field(ge=0)]


class PromptTokenDetails(BaseModel):
    cached_tokens: Count | None = None


class Usage(BaseModel):
    prompt_tokens: Count
    completion_tokens: Count
    total_tokens: Count
    prompt_tokens_details: PromptTokenDetails | None = None

    @property
    def cached_input_tokens(self) -> int | None:
        return (
            self.prompt_tokens_details.cached_tokens
            if self.prompt_tokens_details
            else None
        )

    @model_validator(mode="after")
    def validate_cached_tokens(self) -> Self:
        if (
            self.cached_input_tokens is not None
            and self.cached_input_tokens > self.prompt_tokens
        ):
            raise ValueError("Cached input exceeds prompt tokens")
        return self


class Message(BaseModel):
    content: str = Field(min_length=1)


class Choice(BaseModel):
    message: Message
    finish_reason: str


class Completion(BaseModel):
    model: str
    choices: list[Choice] = Field(min_length=1)
    usage: Usage


@dataclass(frozen=True)
class Reply:
    answer: str
    usage: Usage | None


class ProviderError(Exception):
    """Safe, fixed error code suitable for a local evaluation record."""

    def __init__(self, code: str, usage: Usage | None = None):
        super().__init__(code)
        self.usage = usage


class Provider(Protocol):
    async def generate(self, model: str, system: str, question: str) -> Reply: ...


class GroqProvider:
    def __init__(self, client: httpx.AsyncClient, settings: LLMSettings):
        self.client = client
        self.settings = settings

    async def generate(self, model: str, system: str, question: str) -> Reply:
        try:
            async with asyncio.timeout(30):
                response = await self.client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {self.settings.api_key}"},
                    json={
                        "model": model,
                        "messages": [
                            {"role": "system", "content": system},
                            {"role": "user", "content": question},
                        ],
                        "temperature": 0,
                        "max_completion_tokens": 2048,
                        "include_reasoning": False,
                    },
                    timeout=30,
                )
        except (TimeoutError, httpx.TimeoutException):
            raise ProviderError("timeout") from None
        except httpx.RequestError:
            raise ProviderError("connection_error") from None
        if response.status_code in (401, 403):
            raise ProviderError("authentication_error")
        if response.status_code == 429:
            raise ProviderError("rate_limited")
        if response.status_code >= 500:
            raise ProviderError("provider_unavailable")
        if not response.is_success:
            raise ProviderError("provider_rejected_request")
        try:
            parsed = Completion.model_validate_json(response.content)
        except ValidationError:
            raise ProviderError("invalid_provider_response") from None
        choice = parsed.choices[0]
        if choice.finish_reason != "stop":
            raise ProviderError("incomplete_answer", parsed.usage)
        if parsed.model != model or not choice.message.content.strip():
            raise ProviderError("invalid_provider_response", parsed.usage)
        return Reply(choice.message.content.strip(), parsed.usage)


class MockProvider:
    async def generate(self, model: str, system: str, question: str) -> Reply:
        return Reply("MOCK fixture response", None)
