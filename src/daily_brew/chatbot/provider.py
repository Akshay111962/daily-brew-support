import asyncio
import json
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, aclosing, nullcontext
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from math import ceil
from typing import Annotated, Any, Protocol, Self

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

    def __init__(
        self,
        code: str,
        usage: Usage | None = None,
        retry_after_seconds: int | None = None,
    ):
        super().__init__(code)
        self.usage = usage
        self.retry_after_seconds = retry_after_seconds


class Provider(Protocol):
    async def generate(self, model: str, system: str, question: str) -> Reply: ...


class StructuredProvider(Provider, Protocol):
    async def generate_structured(
        self,
        model: str,
        system: str,
        prompt: str,
        schema_name: str,
        schema: dict[str, Any],
    ) -> Reply: ...


def _rate_limit(response: httpx.Response) -> ProviderError:
    header = response.headers.get("Retry-After", "")
    try:
        if header.isascii() and header.isdecimal():
            seconds = int(header)
        else:
            deadline = parsedate_to_datetime(header)
            if deadline.tzinfo is None:
                deadline = deadline.replace(tzinfo=UTC)
            seconds = ceil((deadline - datetime.now(UTC)).total_seconds())
    except (ValueError, OverflowError):
        seconds = 60
    return ProviderError("rate_limited", retry_after_seconds=max(1, seconds))


class GroqProvider:
    def __init__(
        self,
        client: httpx.AsyncClient,
        settings: LLMSettings,
        *,
        max_completion_tokens: int = 2048,
        admit: Callable[[int], AbstractAsyncContextManager[None]] | None = None,
    ):
        self.client = client
        self.settings = settings
        self.max_completion_tokens = max_completion_tokens
        self.admit = admit

    def _admission(self, payload: dict[str, Any]) -> AbstractAsyncContextManager[None]:
        if self.admit is None:
            return nullcontext()
        return self.admit(len(json.dumps(payload, ensure_ascii=False).encode("utf-8")))

    async def _request_completion(
        self,
        model: str,
        system: str,
        user_content: str,
        response_format: dict[str, Any] | None = None,
    ) -> Reply:
        payload: dict[str, Any] = {
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user_content},
            ],
            "temperature": 0,
            "max_completion_tokens": self.max_completion_tokens,
            "include_reasoning": False,
        }
        if response_format is not None:
            payload["response_format"] = response_format
        async with self._admission(payload):
            return await self._post_completion(model, payload)

    async def _post_completion(self, model: str, payload: dict[str, Any]) -> Reply:
        try:
            async with asyncio.timeout(30):
                response = await self.client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {self.settings.api_key}"},
                    json=payload,
                    timeout=30,
                )
        except (TimeoutError, httpx.TimeoutException):
            raise ProviderError("timeout") from None
        except httpx.RequestError:
            raise ProviderError("connection_error") from None
        if response.status_code in (401, 403):
            raise ProviderError("authentication_error")
        if response.status_code == 429:
            raise _rate_limit(response)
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

    async def generate(self, model: str, system: str, question: str) -> Reply:
        return await self._request_completion(model, system, question)

    async def generate_structured(
        self,
        model: str,
        system: str,
        prompt: str,
        schema_name: str,
        schema: dict[str, Any],
    ) -> Reply:
        response_format = {
            "type": "json_schema",
            "json_schema": {
                "name": schema_name,
                "strict": True,
                "schema": schema,
            },
        }
        return await self._request_completion(
            model, system, prompt, response_format=response_format
        )

    async def generate_stream(
        self, model: str, system: str, question: str
    ) -> AsyncIterator[str | Usage]:
        payload: dict[str, Any] = {
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": question},
            ],
            "temperature": 0,
            "max_completion_tokens": self.max_completion_tokens,
            "include_reasoning": False,
            "stream": True,
        }
        async with (
            self._admission(payload),
            aclosing(self._stream_completion(payload)) as stream,
        ):
            async for chunk in stream:
                yield chunk

    async def _stream_completion(
        self, payload: dict[str, Any]
    ) -> AsyncIterator[str | Usage]:
        try:
            async with asyncio.timeout(30):
                async with self.client.stream(
                    "POST",
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {self.settings.api_key}"},
                    json=payload,
                    timeout=30,
                ) as response:
                    if response.status_code in (401, 403):
                        raise ProviderError("authentication_error")
                    if response.status_code == 429:
                        raise _rate_limit(response)
                    if response.status_code >= 500:
                        raise ProviderError("provider_unavailable")
                    if not response.is_success:
                        raise ProviderError("provider_rejected_request")
                    emitted = False
                    completed = False
                    usage: Usage | None = None
                    async for raw_line in response.aiter_lines():
                        line = raw_line.strip()
                        if not line or not line.startswith("data: "):
                            continue
                        data_str = line[6:].strip()
                        if data_str == "[DONE]":
                            completed = True
                            break
                        try:
                            chunk = json.loads(data_str)
                        except json.JSONDecodeError:
                            raise ProviderError("invalid_provider_response") from None
                        if not isinstance(chunk, dict):
                            raise ProviderError("invalid_provider_response")
                        extension = chunk.get("x_groq")
                        usage_data = chunk.get("usage")
                        if not usage_data and isinstance(extension, dict):
                            usage_data = extension.get("usage")
                        if usage_data:
                            try:
                                usage = Usage.model_validate(usage_data)
                            except ValidationError:
                                raise ProviderError(
                                    "invalid_provider_response"
                                ) from None
                        choices = chunk.get("choices") or []
                        if not choices:
                            continue
                        if choices[0].get("finish_reason") == "length":
                            raise ProviderError("incomplete_answer", usage)
                        delta = choices[0].get("delta") or {}
                        content = delta.get("content") or ""
                        if content:
                            emitted = True
                            yield content
                    if not emitted or not completed:
                        raise ProviderError("incomplete_answer", usage)
                    if usage is not None:
                        yield usage
        except (TimeoutError, httpx.TimeoutException):
            raise ProviderError("timeout") from None
        except httpx.RequestError:
            raise ProviderError("connection_error") from None


class MockProvider:
    async def generate(self, model: str, system: str, question: str) -> Reply:
        return Reply("MOCK fixture response", None)

    async def generate_stream(
        self, model: str, system: str, question: str
    ) -> AsyncIterator[str]:
        reply = await self.generate(model, system, question)
        words = reply.answer.split(" ")
        for idx, token in enumerate(words):
            yield token if idx == len(words) - 1 else token + " "

    async def generate_structured(
        self,
        model: str,
        system: str,
        prompt: str,
        schema_name: str,
        schema: dict[str, Any],
    ) -> Reply:
        payload = {
            "decision": "PASS",
            "unsupported_claims": [],
            "missing_facts": [],
            "evidence_ids_used": [],
            "summary": "MOCK structured verification",
        }
        return Reply(json.dumps(payload), None)
