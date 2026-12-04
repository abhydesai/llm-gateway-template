"""The data that moves through one request: the chat types, routes and usage records."""

from dataclasses import dataclass
from typing import Literal

CacheControl = Literal["use", "no-cache", "no-store"]
Outcome = Literal[
    "ok", "cached", "invalid_request", "rate_limited", "unknown_model", "failed"
]


@dataclass(frozen=True)
class ChatMessage:
    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True)
class ChatRequest:
    model: str  # the name the caller sent
    messages: tuple[ChatMessage, ...]
    max_tokens: int | None
    temperature: float | None


@dataclass(frozen=True)
class TokenUsage:
    input_tokens: int
    output_tokens: int


@dataclass(frozen=True)
class ChatResult:
    content: str
    finish_reason: Literal["stop", "length", "content_filter"]
    usage: TokenUsage


@dataclass(frozen=True)
class ChatAnswer:
    result: ChatResult
    from_cache: bool


@dataclass(frozen=True)
class Caller:
    name: str


@dataclass(frozen=True)
class Target:
    provider_name: str
    upstream_model: str


@dataclass(frozen=True)
class Route:
    model: str  # the name a caller sends
    targets: tuple[Target, ...]
    cache: bool
    timeout_seconds: float  # how long each target has to answer


@dataclass(frozen=True)
class UsageRecord:
    at: str  # the time of day in UTC, such as "2026-12-04T10:30:00Z"
    caller_name: str
    model: str  # the name the caller sent, or "" for a refused body
    provider_name: str  # the provider that answered, or ""
    upstream_model: str  # that provider's model, or ""
    input_tokens: int  # 0 unless a provider answered this call
    output_tokens: int
    outcome: Outcome
    targets_tried: int
