"""Made-up implementations of every swap point, for tests of the request handler."""

from dataclasses import dataclass, field

from llm_gateway.gateway_errors import GatewayError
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


@dataclass
class MadeUpProvider:
    """Answers from its input alone, or fails with the error it is given."""

    fails_with: GatewayError | None = None
    calls: list[tuple[ChatRequest, str]] = field(default_factory=list)

    async def complete_chat(
        self, request: ChatRequest, upstream_model: str
    ) -> ChatResult:
        self.calls.append((request, upstream_model))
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
    asked_for: list[str] = field(default_factory=list)

    async def allow(self, caller_name: str) -> bool:
        self.asked_for.append(caller_name)
        return True


@dataclass
class RecordingCache:
    keys_seen: list[str] = field(default_factory=list)

    async def get(self, key: str) -> ChatResult | None:
        self.keys_seen.append(key)
        return None

    async def put(self, key: str, result: ChatResult) -> None:
        self.keys_seen.append(key)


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

    def now(self) -> float:
        return self.time


@dataclass
class MadeUpGateway:
    """The handler's parts, with each made-up part kept for a test to read."""

    provider: MadeUpProvider = field(default_factory=MadeUpProvider)
    rate_limiter: RecordingRateLimiter = field(default_factory=RecordingRateLimiter)
    cache: RecordingCache = field(default_factory=RecordingCache)
    usage: RecordingUsage = field(default_factory=RecordingUsage)
    clock: SettableClock = field(default_factory=SettableClock)

    @property
    def parts(self) -> GatewayParts:
        route = Route(
            model="default", targets=(Target("made-up-provider", "model-a"),), cache=False
        )
        return GatewayParts(
            routes={route.model: route},
            providers={"made-up-provider": self.provider},
            callers=MadeUpCallers({KNOWN_KEY: Caller("app-one")}),
            rate_limiter=self.rate_limiter,
            cache=self.cache,
            usage=self.usage,
            clock=self.clock,
        )
