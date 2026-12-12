"""Persistent, bounded, prompt-injection-isolated conversation memory."""

from __future__ import annotations

import re
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from time import time
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from redis.asyncio import Redis
from redis.exceptions import RedisError

MEMORY_IDLE_TTL = 30 * 60
MEMORY_ABSOLUTE_TTL = 24 * 3600
MAX_MEMORY_MESSAGES = 20
MAX_MEMORY_TURN_CHARS = 1000
MAX_SUMMARY_CHARS = 600
_VALID_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{32,128}$")

MemoryStatus = Literal["persisted", "ephemeral_dev", "degraded", "reset"]


def hash_session_token(token: str) -> str:
    return sha256(token.encode("utf-8")).hexdigest()


def is_valid_session_token(token: str | None) -> bool:
    return bool(token and _VALID_TOKEN_RE.match(token))


def generate_session_token() -> str:
    return secrets.token_urlsafe(32)


def _format_utc(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class MemoryTurn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=MAX_MEMORY_TURN_CHARS)
    intent: str | None = Field(default=None, max_length=64)
    timestamp: str = Field(default="", max_length=40)


class ConversationMemory(BaseModel):
    model_config = ConfigDict(extra="forbid")

    conversation_id: str = Field(min_length=8, max_length=64)
    created_at: str
    last_activity: str
    expires_at_epoch: float
    recent_messages: list[MemoryTurn] = Field(default_factory=list)
    conversation_summary: str = Field(default="", max_length=MAX_SUMMARY_CHARS)
    active_topic: str | None = Field(default=None, max_length=64)
    active_product: str | None = Field(default=None, max_length=64)
    recent_products: list[str] = Field(default_factory=list)
    preferred_coffee: str | None = Field(default=None, max_length=64)
    preparation_preference: str = Field(default="unknown", max_length=32)
    temperature_preference: str = Field(default="unknown", max_length=32)
    budget_inr: float | None = Field(default=None, ge=0)
    preferred_outlet: str | None = Field(default=None, max_length=64)
    last_intent: str | None = Field(default=None, max_length=64)
    pending_question: str | None = Field(default=None, max_length=64)

    @classmethod
    def new(
        cls,
        token: str,
        *,
        now_epoch: float | None = None,
    ) -> ConversationMemory:
        now = now_epoch if now_epoch is not None else time()
        now_iso = _format_utc(now)
        digest = hash_session_token(token)
        return cls(
            conversation_id=digest[:16],
            created_at=now_iso,
            last_activity=now_iso,
            expires_at_epoch=now + MEMORY_ABSOLUTE_TTL,
        )

    def append_exchange(
        self,
        user_text: str,
        assistant_text: str,
        *,
        user_intent: str | None = None,
        now_epoch: float | None = None,
    ) -> None:
        now = now_epoch if now_epoch is not None else time()
        now_iso = _format_utc(now)
        self.last_activity = now_iso
        trimmed_user = user_text.strip()[:MAX_MEMORY_TURN_CHARS]
        trimmed_assistant = assistant_text.strip()[:MAX_MEMORY_TURN_CHARS]
        if trimmed_user:
            self.recent_messages.append(
                MemoryTurn(
                    role="user",
                    content=trimmed_user,
                    intent=user_intent,
                    timestamp=now_iso,
                )
            )
        if trimmed_assistant:
            self.recent_messages.append(
                MemoryTurn(
                    role="assistant",
                    content=trimmed_assistant,
                    intent=user_intent,
                    timestamp=now_iso,
                )
            )
        if len(self.recent_messages) > MAX_MEMORY_MESSAGES:
            self.recent_messages = self.recent_messages[-MAX_MEMORY_MESSAGES:]
        self.conversation_summary = self.build_safe_summary()

    def build_safe_summary(self) -> str:
        """Summarize ONLY allowlisted structural state, never raw untrusted strings."""
        parts: list[str] = []
        if self.active_topic:
            parts.append(f"topic={self.active_topic}")
        if self.active_product:
            parts.append(f"product={self.active_product}")
        if self.preparation_preference != "unknown":
            parts.append(f"prep={self.preparation_preference}")
        if self.temperature_preference != "unknown":
            parts.append(f"temp={self.temperature_preference}")
        if self.budget_inr is not None:
            parts.append(f"budget_inr={int(self.budget_inr)}")
        if self.preferred_outlet:
            parts.append(f"outlet={self.preferred_outlet}")
        if self.last_intent:
            parts.append(f"last_intent={self.last_intent}")
        parts.append(f"turns={len(self.recent_messages)}")
        return "; ".join(parts)[:MAX_SUMMARY_CHARS]


@dataclass(frozen=True)
class MemoryLoadResult:
    memory: ConversationMemory | None
    status: Literal["loaded", "missing", "expired", "degraded", "ephemeral_dev"]


@dataclass(frozen=True)
class MemorySaveResult:
    status: MemoryStatus


class ConversationMemoryStore(Protocol):
    async def load(self, token: str) -> MemoryLoadResult: ...
    async def save(
        self, token: str, memory: ConversationMemory
    ) -> MemorySaveResult: ...
    async def delete(self, token: str) -> MemorySaveResult: ...
    async def memory_size_bytes(self, token: str) -> int | None: ...


class DevelopmentMemoryStore:
    """In-memory session store for local non-Redis mode and deterministic TTL tests."""

    def __init__(self, *, clock: Callable[[], float] = time) -> None:
        self._clock = clock
        self._entries: dict[str, tuple[str, float, float]] = {}

    async def load(self, token: str) -> MemoryLoadResult:
        if not is_valid_session_token(token):
            return MemoryLoadResult(None, "missing")
        key = hash_session_token(token)
        record = self._entries.get(key)
        if record is None:
            return MemoryLoadResult(None, "missing")
        payload_json, absolute_deadline, idle_deadline = record
        now = self._clock()
        if now >= absolute_deadline or now >= idle_deadline:
            self._entries.pop(key, None)
            return MemoryLoadResult(None, "expired")
        try:
            mem = ConversationMemory.model_validate_json(payload_json)
        except ValidationError:
            self._entries.pop(key, None)
            return MemoryLoadResult(None, "missing")
        next_idle = min(absolute_deadline, now + MEMORY_IDLE_TTL)
        self._entries[key] = (payload_json, absolute_deadline, next_idle)
        return MemoryLoadResult(mem, "ephemeral_dev")

    async def save(self, token: str, memory: ConversationMemory) -> MemorySaveResult:
        if not is_valid_session_token(token):
            return MemorySaveResult("degraded")
        now = self._clock()
        if now >= memory.expires_at_epoch:
            self._entries.pop(hash_session_token(token), None)
            return MemorySaveResult("degraded")
        idle_deadline = min(memory.expires_at_epoch, now + MEMORY_IDLE_TTL)
        self._entries[hash_session_token(token)] = (
            memory.model_dump_json(),
            memory.expires_at_epoch,
            idle_deadline,
        )
        return MemorySaveResult("ephemeral_dev")

    async def delete(self, token: str) -> MemorySaveResult:
        if is_valid_session_token(token):
            self._entries.pop(hash_session_token(token), None)
        return MemorySaveResult("reset")

    async def memory_size_bytes(self, token: str) -> int | None:
        if not is_valid_session_token(token):
            return None
        record = self._entries.get(hash_session_token(token))
        return len(record[0].encode("utf-8")) if record else None


# Atomic Lua scripts enforce both 30-minute idle TTL and 24-hour absolute deadline.
_LOAD_MEMORY_LUA = """
local raw = redis.call('GET', KEYS[1])
if not raw then return false end
local now = tonumber(redis.call('TIME')[1])
local abs_deadline = tonumber(ARGV[1])
local idle_ttl = tonumber(ARGV[2])
local sep = string.find(raw, '|')
if not sep then
    redis.call('DEL', KEYS[1])
    return false
end
local stored_deadline = tonumber(string.sub(raw, 1, sep - 1))
if not stored_deadline or now >= stored_deadline then
    redis.call('DEL', KEYS[1])
    return false
end
local ttl = math.min(stored_deadline - now, idle_ttl)
if ttl <= 0 then
    redis.call('DEL', KEYS[1])
    return false
end
redis.call('EXPIRE', KEYS[1], ttl)
return string.sub(raw, sep + 1)
"""

_SAVE_MEMORY_LUA = """
local now = tonumber(redis.call('TIME')[1])
local abs_deadline = tonumber(ARGV[1])
local idle_ttl = tonumber(ARGV[2])
local payload = ARGV[3]
local ttl = math.min(abs_deadline - now, idle_ttl)
if ttl <= 0 then
    redis.call('DEL', KEYS[1])
    return 0
end
redis.call('SET', KEYS[1], tostring(abs_deadline) .. '|' .. payload, 'EX', ttl)
return ttl
"""


class RedisConversationMemoryStore:
    """Worker-shared Redis session memory with 30m sliding & 24h absolute TTL."""

    def __init__(self, client: Redis, namespace: str = "daily-brew") -> None:
        self.client = client
        self.namespace = namespace

    def key(self, token: str) -> str:
        return f"{self.namespace}:chatmem:{hash_session_token(token)}"

    async def load(self, token: str) -> MemoryLoadResult:
        if not is_valid_session_token(token):
            return MemoryLoadResult(None, "missing")
        try:
            raw = await self.client.eval(
                _LOAD_MEMORY_LUA,
                1,
                self.key(token),
                MEMORY_ABSOLUTE_TTL,
                MEMORY_IDLE_TTL,
            )
        except RedisError:
            return MemoryLoadResult(None, "degraded")
        if not raw:
            return MemoryLoadResult(None, "missing")
        text = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
        try:
            mem = ConversationMemory.model_validate_json(text)
        except ValidationError:
            await self.delete(token)
            return MemoryLoadResult(None, "missing")
        return MemoryLoadResult(mem, "loaded")

    async def save(self, token: str, memory: ConversationMemory) -> MemorySaveResult:
        if not is_valid_session_token(token):
            return MemorySaveResult("degraded")
        try:
            ttl = await self.client.eval(
                _SAVE_MEMORY_LUA,
                1,
                self.key(token),
                int(memory.expires_at_epoch),
                MEMORY_IDLE_TTL,
                memory.model_dump_json(),
            )
        except RedisError:
            return MemorySaveResult("degraded")
        return MemorySaveResult("persisted" if int(ttl or 0) > 0 else "degraded")

    async def delete(self, token: str) -> MemorySaveResult:
        if not is_valid_session_token(token):
            return MemorySaveResult("reset")
        try:
            await self.client.delete(self.key(token))
        except RedisError:
            return MemorySaveResult("degraded")
        return MemorySaveResult("reset")

    async def memory_size_bytes(self, token: str) -> int | None:
        if not is_valid_session_token(token):
            return None
        try:
            val = await self.client.strlen(self.key(token))
            return int(val)
        except RedisError:
            return None
