"""The swap points: each part of the gateway that another implementation can replace."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from llm_gateway.gateway_types import Caller, ChatRequest, ChatResult, Route, UsageRecord


class Provider(Protocol):
    async def complete_chat(
        self, request: ChatRequest, upstream_model: str
    ) -> ChatResult:
        """Return the provider's answer, or raise one of the provider errors.

        The request handler cancels a call that passes the route's time limit. An
        implementation must stop when it is cancelled: an answer it returns after that
        is accepted as if it came in time.
        """
        ...


class CallerDirectory(Protocol):
    async def find_caller(self, api_key: str) -> Caller | None: ...


class RateLimiter(Protocol):
    async def allow(self, caller_name: str) -> bool: ...


class ResponseCache(Protocol):
    async def get(self, key: str) -> ChatResult | None: ...
    async def put(self, key: str, result: ChatResult) -> None: ...


class UsageRecorder(Protocol):
    async def record(self, usage: UsageRecord) -> None: ...


class Clock(Protocol):
    def now(self) -> float:
        """Return seconds that only count up, for the rate limiter and the cache."""
        ...

    def utc_now(self) -> datetime:
        """Return the time of day in UTC, for the usage record."""
        ...


@dataclass(frozen=True)
class GatewayParts:
    """The route table and one implementation of each swap point."""

    routes: Mapping[str, Route]  # by the model name a caller sends
    providers: Mapping[str, Provider]  # by the provider name a target gives
    callers: CallerDirectory
    rate_limiter: RateLimiter
    cache: ResponseCache
    usage: UsageRecorder
    clock: Clock
