from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import uuid4

from redis.asyncio import Redis
from redis.exceptions import RedisError

from daily_brew.api.access_store import DAY_WINDOW, WINDOW, verifier
from daily_brew.chatbot.provider import ProviderError
from daily_brew.core.config import APISettings

# KEYS 1-5 are expiring request/token counters. KEYS 6-7 are leases and
# the upstream cooldown. Check every budget before charging any counter.
_ADMIT = """
local cooldown = redis.call('TTL', KEYS[7])
if cooldown >= 0 then return math.max(1, cooldown) end
local time = redis.call('TIME')
local now = tonumber(time[1]) * 1000 + math.floor(tonumber(time[2]) / 1000)
redis.call('ZREMRANGEBYSCORE', KEYS[6], '-inf', now)
local retry = 0
for i = 1, 5 do
    local charge = (i < 4) and 1 or tonumber(ARGV[9])
    local count = tonumber(redis.call('GET', KEYS[i]) or '0')
    if count + charge > tonumber(ARGV[i]) then
        retry = math.max(retry, redis.call('TTL', KEYS[i]), 1)
    end
end
if retry > 0 then return retry end
if redis.call('ZCARD', KEYS[6]) >= tonumber(ARGV[8]) then return 1 end
for i = 1, 5 do
    local charge = (i < 4) and 1 or tonumber(ARGV[9])
    if redis.call('INCRBY', KEYS[i], charge) == charge then
        local window = (i == 2 or i == 5) and ARGV[7] or ARGV[6]
        redis.call('EXPIRE', KEYS[i], window)
    end
end
redis.call('ZADD', KEYS[6], now + 45000, ARGV[10])
redis.call('PEXPIRE', KEYS[6], 45000)
return 0
"""

_COOLDOWN = """
if redis.call('TTL', KEYS[1]) < tonumber(ARGV[1]) then
    redis.call('SET', KEYS[1], '1', 'EX', ARGV[1])
end
"""

DEMO_COMPLETION_TOKENS = 768
_MINUTE_TOKEN_BUDGET = 7500
_DAY_TOKEN_BUDGET = 180_000


class RedisLLMBudget:
    def __init__(self, redis: Redis, settings: APISettings) -> None:
        self.redis = redis
        self.settings = settings
        self.prefix = f"{settings.redis_namespace}:llm"

    @asynccontextmanager
    async def admit(
        self, session_token: str | None, prompt_bytes: int
    ) -> AsyncIterator[None]:
        # UTF-8 bytes plus framing overhead give a conservative token estimate
        # for this model. Charge the full allowed output even on upstream failure.
        charge = prompt_bytes + DEMO_COMPLETION_TOKENS + 512
        if charge > _MINUTE_TOKEN_BUDGET:
            raise ProviderError("prompt_budget_exceeded")
        settings = self.settings
        session = verifier(session_token) if session_token else "anonymous"
        lease = uuid4().hex
        leases = f"{self.prefix}:inflight"
        cooldown = f"{self.prefix}:cooldown"
        try:
            retry = await self.redis.eval(
                _ADMIT,
                7,
                f"{self.prefix}:requests:minute",
                f"{self.prefix}:requests:day",
                f"{self.prefix}:session:{session}",
                f"{self.prefix}:tokens:minute",
                f"{self.prefix}:tokens:day",
                leases,
                cooldown,
                settings.llm_rpm_limit,
                settings.llm_rpd_limit,
                settings.llm_session_rpm_limit,
                _MINUTE_TOKEN_BUDGET,
                _DAY_TOKEN_BUDGET,
                WINDOW,
                DAY_WINDOW,
                settings.llm_max_concurrent,
                charge,
                lease,
            )
        except RedisError:
            raise ProviderError("budget_unavailable") from None
        if retry:
            raise ProviderError("rate_limited", retry_after_seconds=retry)
        try:
            yield
        except ProviderError as exc:
            if exc.retry_after_seconds is not None:
                try:
                    await self.redis.eval(
                        _COOLDOWN, 1, cooldown, exc.retry_after_seconds
                    )
                except RedisError:
                    # Future admissions independently require Redis.
                    pass
            raise
        finally:
            try:
                await self.redis.zrem(leases, lease)
            except RedisError:
                # The lease expires even if the connection is lost.
                pass
