"""Made-up swap points and a made-up request body, for tests of the request handler."""

import asyncio
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime

from llm_gateway.gateway_types import (
    Caller,
    ChatRequest,
    ChatResult,
    Route,
    Target,
    TokenUsage,
    UsageRecord,
)
from llm_gateway.swap_points import GatewayParts

KNOWN_KEY = "key-of-app-one"
OTHER_KNOWN_KEY = "key-of-app-two"
PRIVATE_TEXT = "the-text-only-the-caller-wrote"


def chat_body(**fields: object) -> bytes:
    body = {"model": "default", "messages": [{"role": "user", "content": PRIVATE_TEXT}]}
    return json.dumps(body | fields).encode()


@dataclass
class MadeUpProvider:
    """Answers from its input alone, or fails with the error it is given."""

    fails_with: Exception | None = None
    answers_after_seconds: float = 0.0
    calls: list[tuple[ChatRequest, str]] = field(default_factory=list)

    async def complete_chat(
        self, request: ChatRequest, upstream_model: str
    ) -> ChatResult:
        self.calls.append((request, upstream_model))
        await asyncio.sleep(self.answers_after_seconds)
        if self.fails_with is not None:
            raise self.fails_with
        return ChatResult(
            content=f"{upstream_model} answers {request.messages[-1].content}",
            finish_reason="stop",
            usage=TokenUsage(input_tokens=len(request.messages), output_tokens=4),
        )


@dataclass
class MadeUpCallers:
    caller_of_key: dict[str, Caller]

    async def find_caller(self, api_key: str) -> Caller | None:
        return self.caller_of_key.get(api_key)


@dataclass
class RecordingRateLimiter:
    allows: bool = True
    asked_for: list[str] = field(default_factory=list)

    async def allow(self, caller_name: str) -> bool:
        self.asked_for.append(caller_name)
        return self.allows


@dataclass
class MadeUpCache:
    """Keeps every answer it is given, with no time to live, or fails when told to."""

    fails: bool = False
    stored: dict[str, ChatResult] = field(default_factory=dict)
    keys_looked_up: list[str] = field(default_factory=list)

    async def get(self, key: str) -> ChatResult | None:
        self.keys_looked_up.append(key)
        if self.fails:
            raise RuntimeError("the made-up cache was told to fail on a lookup")
        return self.stored.get(key)

    async def put(self, key: str, result: ChatResult) -> None:
        if self.fails:
            raise RuntimeError("the made-up cache was told to fail on a store")
        self.stored[key] = result


@dataclass
class RecordingUsage:
    fails: bool = False
    records: list[UsageRecord] = field(default_factory=list)

    async def record(self, usage: UsageRecord) -> None:
        if self.fails:
            raise RuntimeError("the made-up usage recorder was told to fail")
        self.records.append(usage)


@dataclass
class SettableClock:
    time: float = 1000.0
    time_of_day: datetime = datetime(2026, 12, 4, 10, 30, 0, tzinfo=UTC)

    def now(self) -> float:
        return self.time

    def utc_now(self) -> datetime:
        return self.time_of_day


@dataclass
class MadeUpGateway:
    """The handler's parts, with each made-up part kept for a test to read.

    The route "default" has one target per provider: `provider` with "model-a", then
    each of `later_providers` in order with "model-b", "model-c" and so on. The route
    "other-name" has the same targets. `routes_cache` turns the cache on for both, and
    `timeout_seconds` is the time limit of both.
    """

    provider: MadeUpProvider = field(default_factory=MadeUpProvider)
    later_providers: tuple[MadeUpProvider, ...] = ()
    rate_limiter: RecordingRateLimiter = field(default_factory=RecordingRateLimiter)
    cache: MadeUpCache = field(default_factory=MadeUpCache)
    routes_cache: bool = False
    timeout_seconds: float = 60.0
    usage: RecordingUsage = field(default_factory=RecordingUsage)
    clock: SettableClock = field(default_factory=SettableClock)

    @property
    def parts(self) -> GatewayParts:
        providers = {"made-up-provider": self.provider} | {
            f"later-provider-{number}": provider
            for number, provider in enumerate(self.later_providers, start=1)
        }
        targets = tuple(
            Target(name, f"model-{letter}")
            for name, letter in zip(providers, "abcdefgh", strict=False)
        )
        routes = [
            Route(
                model=model,
                targets=targets,
                cache=self.routes_cache,
                timeout_seconds=self.timeout_seconds,
            )
            for model in ("default", "other-name")
        ]
        return GatewayParts(
            routes={route.model: route for route in routes},
            providers=providers,
            callers=MadeUpCallers(
                {KNOWN_KEY: Caller("app-one"), OTHER_KNOWN_KEY: Caller("app-two")}
            ),
            rate_limiter=self.rate_limiter,
            cache=self.cache,
            usage=self.usage,
            clock=self.clock,
        )
