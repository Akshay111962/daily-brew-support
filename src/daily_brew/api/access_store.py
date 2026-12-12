"""Shared, bounded-lifetime access state for browser and programmatic traffic."""

from hashlib import sha256
from math import ceil
from time import time
from typing import Protocol

from redis.asyncio import Redis

ABSOLUTE = 8 * 3600
IDLE = 30 * 60
WINDOW = 60
DAY_WINDOW = 24 * 3600


def verifier(token: str) -> str:
    return sha256(token.encode()).hexdigest()


class AccessStore(Protocol):
    async def issue(self, token: str, csrf: str) -> None: ...
    async def session(self, token: str) -> str | None: ...
    async def revoke(self, token: str) -> None: ...
    async def quota(
        self, bucket: str, maximum: int, window_seconds: int = WINDOW
    ) -> int: ...


class DevelopmentAccessStore:
    """In-memory state for local development and deterministic tests."""

    def __init__(self) -> None:
        self.sessions: dict[str, tuple[str, float, float]] = {}
        self.windows: dict[str, tuple[int, float]] = {}

    async def issue(self, token: str, csrf: str) -> None:
        now = time()
        self.sessions = {k: v for k, v in self.sessions.items() if v[2] > now}
        self.sessions[verifier(token)] = csrf, now + ABSOLUTE, now + IDLE

    async def session(self, token: str) -> str | None:
        key = verifier(token)
        session = self.sessions.get(key)
        now = time()
        if session is None or session[2] <= now:
            self.sessions.pop(key, None)
            return None
        csrf, absolute, _ = session
        self.sessions[key] = csrf, absolute, min(absolute, now + IDLE)
        return csrf

    async def revoke(self, token: str) -> None:
        self.sessions.pop(verifier(token), None)

    async def quota(
        self, bucket: str, maximum: int, window_seconds: int = WINDOW
    ) -> int:
        now = time()
        count, expiry = self.windows.get(bucket, (0, now))
        if expiry <= now:
            count, expiry = 0, now + window_seconds
        if count >= maximum:
            return ceil(expiry - now)
        self.windows[bucket] = count + 1, expiry
        return 0


# Each script touches one key. Redis serializes execution across all app workers.
_QUOTA = """
local count = tonumber(redis.call('GET', KEYS[1]) or '0')
if count >= tonumber(ARGV[1]) then
    return math.max(1, redis.call('TTL', KEYS[1]))
end
if count == 0 then
    redis.call('SET', KEYS[1], '1', 'EX', ARGV[2])
else
    redis.call('INCR', KEYS[1])
end
return 0
"""

_ISSUE = """
local now = tonumber(redis.call('TIME')[1])
redis.call('SET', KEYS[1], (now + tonumber(ARGV[1])) .. ':' .. ARGV[3], 'EX', ARGV[2])
"""

_TOUCH = """
local value = redis.call('GET', KEYS[1])
if not value then return false end
local separator = string.find(value, ':')
local now = tonumber(redis.call('TIME')[1])
local deadline = tonumber(string.sub(value, 1, separator - 1))
local ttl = math.min(deadline - now, tonumber(ARGV[1]))
if ttl <= 0 then
    redis.call('DEL', KEYS[1])
    return false
end
redis.call('EXPIRE', KEYS[1], ttl)
return string.sub(value, separator + 1)
"""


class RedisAccessStore:
    def __init__(self, client: Redis, namespace: str = "daily-brew") -> None:
        self.client = client
        self.namespace = namespace

    def key(self, kind: str, name: str) -> str:
        return f"{self.namespace}:{kind}:{name}"

    async def issue(self, token: str, csrf: str) -> None:
        await self.client.eval(
            _ISSUE, 1, self.key("session", verifier(token)), ABSOLUTE, IDLE, csrf
        )

    async def session(self, token: str) -> str | None:
        csrf = await self.client.eval(
            _TOUCH, 1, self.key("session", verifier(token)), IDLE
        )
        return csrf.decode() if csrf else None

    async def revoke(self, token: str) -> None:
        await self.client.delete(self.key("session", verifier(token)))

    async def quota(
        self, bucket: str, maximum: int, window_seconds: int = WINDOW
    ) -> int:
        return await self.client.eval(
            _QUOTA, 1, self.key("quota", bucket), maximum, window_seconds
        )
