"""Handles one chat request: the caller, the body, the rate limit and the targets."""

import logging

from llm_gateway.gateway_errors import (
    InvalidApiKeyError,
    InvalidRequestError,
    ModelNotFoundError,
    ProviderFailedError,
    ProviderRateLimitedError,
    ProviderTimeoutError,
    RateLimitedError,
)
from llm_gateway.gateway_types import CacheControl, ChatAnswer, Outcome, UsageRecord
from llm_gateway.parse_chat_request import parse_chat_request
from llm_gateway.swap_points import GatewayParts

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
    try:
        request = parse_chat_request(raw_body)
        model = request.model
        if not await parts.rate_limiter.allow(caller.name):
            raise RateLimitedError("The caller is over its rate limit.")
        route = parts.routes.get(model)
        if route is None:
            raise ModelNotFoundError("The model is not in the route table.")
        for target in route.targets:
            targets_tried += 1
            provider = parts.providers[target.provider_name]
            try:
                result = await provider.complete_chat(request, target.upstream_model)
                break
            except MOVES_TO_THE_NEXT_TARGET:
                if targets_tried == len(route.targets):
                    raise
    except Exception as error:
        await _record_usage(
            parts,
            UsageRecord(
                at=parts.clock.now(),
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
            at=parts.clock.now(),
            caller_name=caller.name,
            model=model,
            provider_name=target.provider_name,
            upstream_model=target.upstream_model,
            input_tokens=result.usage.input_tokens,
            output_tokens=result.usage.output_tokens,
            outcome="ok",
            targets_tried=targets_tried,
        ),
    )
    return ChatAnswer(result=result, from_cache=False)


def _outcome_of(error: Exception) -> Outcome:
    if isinstance(error, InvalidRequestError):
        return "invalid_request"
    if isinstance(error, RateLimitedError):
        return "rate_limited"
    if isinstance(error, ModelNotFoundError):
        return "unknown_model"
    return "failed"


async def _record_usage(parts: GatewayParts, record: UsageRecord) -> None:
    """Write the record. A failing recorder is logged and does not stop the reply."""
    try:
        await parts.usage.record(record)
    except Exception:
        logger.exception("The usage recorder failed.")
