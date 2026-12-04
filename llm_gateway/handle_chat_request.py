"""Handles one chat request: caller, body, rate limit, route, cache and targets."""

import asyncio
import logging

from llm_gateway.cache_key import cache_key
from llm_gateway.gateway_errors import (
    InvalidApiKeyError,
    InvalidRequestError,
    ModelNotFoundError,
    ProviderFailedError,
    ProviderRateLimitedError,
    ProviderTimeoutError,
    RateLimitedError,
)
from llm_gateway.gateway_types import (
    CacheControl,
    ChatAnswer,
    ChatRequest,
    ChatResult,
    Outcome,
    Target,
    UsageRecord,
)
from llm_gateway.parse_chat_request import parse_chat_request
from llm_gateway.swap_points import Clock, GatewayParts, Provider

logger = logging.getLogger(__name__)

# A provider failure that the next target may not share. Any other error ends the call.
MOVES_TO_THE_NEXT_TARGET = (
    ProviderRateLimitedError,
    ProviderTimeoutError,
    ProviderFailedError,
)


async def handle_chat_request(
    parts: GatewayParts,
    api_key: str | None,
    raw_body: bytes,
    cache_control: CacheControl,
) -> ChatAnswer:
    """Answer one chat request, and write one usage record if its caller is known."""
    caller = await parts.callers.find_caller(api_key) if api_key else None
    if caller is None:
        raise InvalidApiKeyError("The gateway key is missing or unknown.")

    model = ""
    targets_tried = 0
    answered_by: Target | None = None
    try:
        request = parse_chat_request(raw_body)
        model = request.model
        if not await parts.rate_limiter.allow(caller.name):
            raise RateLimitedError("The caller is over its rate limit.")
        route = parts.routes.get(model)
        if route is None:
            raise ModelNotFoundError("The model is not in the route table.")
        key = cache_key(caller.name, route.targets[0], request) if route.cache else None
        cached = await _look_up(parts, key) if key and cache_control == "use" else None
        if cached is not None:
            result = cached
        else:
            # A route does not repeat a target: the settings loader refuses one that
            # does. So calling every entry calls each target at most once.
            for target in route.targets:
                targets_tried += 1
                provider = parts.providers[target.provider_name]
                try:
                    result = await _answer_in_time(
                        provider, request, target.upstream_model, route.timeout_seconds
                    )
                    answered_by = target
                    break
                except MOVES_TO_THE_NEXT_TARGET:
                    if targets_tried == len(route.targets):
                        raise
            # Only the first target's answer is stored, so a hit always comes from it.
            if key and targets_tried == 1 and cache_control != "no-store":
                await _store(parts, key, result)
    except Exception as error:
        await _record_usage(
            parts,
            UsageRecord(
                at=_time_of_day(parts.clock),
                caller_name=caller.name,
                model=model,
                provider_name="",
                upstream_model="",
                input_tokens=0,
                output_tokens=0,
                outcome=_outcome_of(error),
                targets_tried=targets_tried,
            ),
        )
        raise

    await _record_usage(
        parts,
        UsageRecord(
            at=_time_of_day(parts.clock),
            caller_name=caller.name,
            model=model,
            provider_name=answered_by.provider_name if answered_by else "",
            upstream_model=answered_by.upstream_model if answered_by else "",
            input_tokens=result.usage.input_tokens if answered_by else 0,
            output_tokens=result.usage.output_tokens if answered_by else 0,
            outcome="ok" if answered_by else "cached",
            targets_tried=targets_tried,
        ),
    )
    return ChatAnswer(result=result, from_cache=answered_by is None)


def _time_of_day(clock: Clock) -> str:
    return clock.utc_now().strftime("%Y-%m-%dT%H:%M:%SZ")


async def _answer_in_time(
    provider: Provider, request: ChatRequest, upstream_model: str, seconds: float
) -> ChatResult:
    """Return the provider's answer, or raise ProviderTimeoutError after `seconds`."""
    # The limit is set here and not in a provider, so it holds for any implementation
    # of `Provider`. It covers the whole answer, because nothing is streamed.
    deadline = asyncio.timeout(seconds)
    try:
        async with deadline:
            return await provider.complete_chat(request, upstream_model)
    except TimeoutError:
        # A TimeoutError the provider raised itself is a fault in it, not this limit.
        if not deadline.expired():
            raise
        raise ProviderTimeoutError("The provider did not answer in time.") from None


def _outcome_of(error: Exception) -> Outcome:
    if isinstance(error, InvalidRequestError):
        return "invalid_request"
    if isinstance(error, RateLimitedError):
        return "rate_limited"
    if isinstance(error, ModelNotFoundError):
        return "unknown_model"
    return "failed"


async def _look_up(parts: GatewayParts, key: str) -> ChatResult | None:
    """Look the key up. A failing cache is logged and counts as a miss."""
    try:
        return await parts.cache.get(key)
    except Exception:
        logger.exception("The cache failed on a lookup.")
        return None


async def _store(parts: GatewayParts, key: str, result: ChatResult) -> None:
    """Store the answer. A failing cache is logged and does not stop the reply."""
    try:
        await parts.cache.put(key, result)
    except Exception:
        logger.exception("The cache failed to store an answer.")


async def _record_usage(parts: GatewayParts, record: UsageRecord) -> None:
    """Write the record. A failing recorder is logged and does not stop the reply."""
    try:
        await parts.usage.record(record)
    except Exception:
        logger.exception("The usage recorder failed.")
