"""The request handler with made-up parts: rules 1 to 3, 5 to 7, 10, 11, 13, 14, 16."""

import json

import pytest

from llm_gateway.gateway_errors import (
    InvalidApiKeyError,
    InvalidRequestError,
    ModelNotFoundError,
    ProviderFailedError,
    ProviderRateLimitedError,
    ProviderRejectedRequestError,
    ProviderTimeoutError,
    RateLimitedError,
)
from llm_gateway.gateway_types import ChatAnswer, ChatResult, TokenUsage, UsageRecord
from llm_gateway.handle_chat_request import handle_chat_request
from tests.made_up_parts import (
    KNOWN_KEY,
    PRIVATE_TEXT,
    MadeUpGateway,
    MadeUpProvider,
    RecordingRateLimiter,
    RecordingUsage,
    chat_body,
)


@pytest.mark.parametrize("api_key", [None, "", "a-key-nobody-has"])
@pytest.mark.parametrize("raw_body", [chat_body(), b"not json"])
async def test_a_missing_or_unknown_key_is_refused_whatever_the_body_and_reaches_no_part(
    api_key: str | None, raw_body: bytes
) -> None:
    gateway = MadeUpGateway()

    with pytest.raises(InvalidApiKeyError):
        await handle_chat_request(gateway.parts, api_key, raw_body, "use")

    assert gateway.rate_limiter.asked_for == []
    assert (gateway.cache.keys_looked_up, gateway.cache.stored) == ([], {})
    assert gateway.provider.calls == []
    assert gateway.usage.records == []


async def test_an_answered_request_runs_on_made_up_parts_and_writes_one_record() -> None:
    gateway = MadeUpGateway()

    answer = await handle_chat_request(gateway.parts, KNOWN_KEY, chat_body(), "use")

    assert answer == ChatAnswer(
        result=ChatResult(
            content=f"model-a answers {PRIVATE_TEXT}",
            finish_reason="stop",
            usage=TokenUsage(input_tokens=1, output_tokens=4),
        ),
        from_cache=False,
    )
    assert gateway.usage.records == [
        UsageRecord(
            at="2026-12-04T10:30:00Z",  # the made-up clock's time of day
            caller_name="app-one",
            model="default",
            provider_name="made-up-provider",
            upstream_model="model-a",
            input_tokens=1,
            output_tokens=4,
            outcome="ok",
            targets_tried=1,
        )
    ]


async def test_a_model_not_in_the_route_table_is_refused_and_no_provider_is_called() -> (
    None
):
    gateway = MadeUpGateway()

    with pytest.raises(ModelNotFoundError):
        await handle_chat_request(
            gateway.parts, KNOWN_KEY, chat_body(model="no-such-model"), "use"
        )

    assert gateway.provider.calls == []
    [record] = gateway.usage.records
    assert (record.outcome, record.model, record.targets_tried) == (
        "unknown_model",
        "no-such-model",
        0,
    )


@pytest.mark.parametrize(
    ("raw_body", "field"),
    [(chat_body(tools=[]), "tools"), (chat_body(stream=True), "stream")],
)
async def test_an_unsupported_field_or_stream_true_is_refused_with_the_field_named(
    raw_body: bytes, field: str
) -> None:
    gateway = MadeUpGateway()

    with pytest.raises(InvalidRequestError) as refused:
        await handle_chat_request(gateway.parts, KNOWN_KEY, raw_body, "use")

    assert field in refused.value.message
    assert gateway.provider.calls == []
    [record] = gateway.usage.records
    assert (record.outcome, record.model) == ("invalid_request", "")


async def test_a_rate_limited_request_is_refused_and_reaches_no_cache_or_provider() -> (
    None
):
    gateway = MadeUpGateway(rate_limiter=RecordingRateLimiter(allows=False))

    with pytest.raises(RateLimitedError):
        await handle_chat_request(gateway.parts, KNOWN_KEY, chat_body(), "use")

    assert gateway.rate_limiter.asked_for == ["app-one"]
    assert (gateway.cache.keys_looked_up, gateway.cache.stored) == ([], {})
    assert gateway.provider.calls == []
    [record] = gateway.usage.records
    assert (record.outcome, record.model, record.targets_tried) == (
        "rate_limited",
        "default",
        0,
    )


async def test_a_refused_body_takes_nothing_from_the_callers_rate_limit() -> None:
    gateway = MadeUpGateway()

    with pytest.raises(InvalidRequestError):
        await handle_chat_request(gateway.parts, KNOWN_KEY, chat_body(stream=True), "use")

    assert gateway.rate_limiter.asked_for == []


async def test_a_model_not_in_the_route_table_takes_one_from_the_rate_limit() -> None:
    gateway = MadeUpGateway()

    with pytest.raises(ModelNotFoundError):
        await handle_chat_request(
            gateway.parts, KNOWN_KEY, chat_body(model="no-such-model"), "use"
        )

    assert gateway.rate_limiter.asked_for == ["app-one"]


async def test_a_provider_failure_reaches_the_caller_and_the_record_says_failed() -> None:
    failure = ProviderFailedError("The provider failed.")
    gateway = MadeUpGateway(provider=MadeUpProvider(fails_with=failure))

    with pytest.raises(ProviderFailedError):
        await handle_chat_request(gateway.parts, KNOWN_KEY, chat_body(), "use")

    [record] = gateway.usage.records
    assert (record.outcome, record.provider_name, record.targets_tried) == (
        "failed",
        "",
        1,
    )
    assert (record.input_tokens, record.output_tokens) == (0, 0)


async def test_an_unexpected_provider_error_still_writes_one_record_as_failed() -> None:
    gateway = MadeUpGateway(provider=MadeUpProvider(fails_with=TimeoutError("slow")))

    with pytest.raises(TimeoutError):
        await handle_chat_request(gateway.parts, KNOWN_KEY, chat_body(), "use")

    [record] = gateway.usage.records
    assert (record.outcome, record.targets_tried) == ("failed", 1)


@pytest.mark.parametrize(
    "failure",
    [
        ProviderRateLimitedError("The provider is over its limit."),
        ProviderTimeoutError("The provider timed out."),
        ProviderFailedError("The provider failed."),
    ],
)
async def test_a_failed_target_falls_back_to_the_next_which_answers_and_ends_the_call(
    failure: Exception,
) -> None:
    gateway = MadeUpGateway(
        provider=MadeUpProvider(fails_with=failure),
        later_providers=(MadeUpProvider(), MadeUpProvider()),
    )

    answer = await handle_chat_request(gateway.parts, KNOWN_KEY, chat_body(), "use")

    assert answer.result.content == f"model-b answers {PRIVATE_TEXT}"
    second, third = gateway.later_providers
    assert (len(gateway.provider.calls), len(second.calls), third.calls) == (1, 1, [])
    [record] = gateway.usage.records
    assert (record.outcome, record.provider_name, record.upstream_model) == (
        "ok",
        "later-provider-1",
        "model-b",
    )
    assert (record.input_tokens, record.output_tokens) == (1, 4)
    assert record.targets_tried == 2


async def test_an_answer_from_the_first_target_calls_no_later_target() -> None:
    gateway = MadeUpGateway(later_providers=(MadeUpProvider(),))

    answer = await handle_chat_request(gateway.parts, KNOWN_KEY, chat_body(), "use")

    assert answer.result.content == f"model-a answers {PRIVATE_TEXT}"
    assert gateway.later_providers[0].calls == []
    [record] = gateway.usage.records
    assert record.targets_tried == 1


async def test_a_request_the_provider_refuses_as_invalid_is_not_sent_to_the_next() -> (
    None
):
    refusal = ProviderRejectedRequestError("The provider refused the request.")
    gateway = MadeUpGateway(
        provider=MadeUpProvider(fails_with=refusal), later_providers=(MadeUpProvider(),)
    )

    with pytest.raises(ProviderRejectedRequestError):
        await handle_chat_request(gateway.parts, KNOWN_KEY, chat_body(), "use")

    assert gateway.later_providers[0].calls == []
    [record] = gateway.usage.records
    assert (record.outcome, record.targets_tried) == ("failed", 1)


async def test_when_every_target_fails_the_caller_gets_the_last_targets_error() -> None:
    last_failure = ProviderTimeoutError("The provider timed out.")
    gateway = MadeUpGateway(
        provider=MadeUpProvider(fails_with=ProviderFailedError("The provider failed.")),
        later_providers=(
            MadeUpProvider(fails_with=ProviderRateLimitedError("Over its limit.")),
            MadeUpProvider(fails_with=last_failure),
        ),
    )

    with pytest.raises(ProviderTimeoutError) as failed:
        await handle_chat_request(gateway.parts, KNOWN_KEY, chat_body(), "use")

    assert failed.value is last_failure
    providers = (gateway.provider, *gateway.later_providers)
    assert [len(provider.calls) for provider in providers] == [1, 1, 1]
    [record] = gateway.usage.records
    assert (record.outcome, record.provider_name, record.targets_tried) == (
        "failed",
        "",
        3,
    )


async def test_an_unexpected_provider_error_is_not_sent_to_the_next_target() -> None:
    gateway = MadeUpGateway(
        provider=MadeUpProvider(fails_with=TimeoutError("slow")),
        later_providers=(MadeUpProvider(),),
    )

    with pytest.raises(TimeoutError):
        await handle_chat_request(gateway.parts, KNOWN_KEY, chat_body(), "use")

    assert gateway.later_providers[0].calls == []
    [record] = gateway.usage.records
    assert (record.outcome, record.targets_tried) == ("failed", 1)


@pytest.mark.parametrize(
    "raw_body",
    [
        chat_body(),
        chat_body(model="no-such-model"),
        chat_body(stream=True),
        json.dumps({"model": "default", "messages": [PRIVATE_TEXT]}).encode(),
    ],
)
async def test_no_usage_record_holds_message_content(raw_body: bytes) -> None:
    gateway = MadeUpGateway()

    try:
        await handle_chat_request(gateway.parts, KNOWN_KEY, raw_body, "use")
    except (InvalidRequestError, ModelNotFoundError):
        pass

    [record] = gateway.usage.records
    assert PRIVATE_TEXT not in repr(record)


async def test_when_the_usage_recorder_fails_the_caller_still_gets_the_answer() -> None:
    gateway = MadeUpGateway(usage=RecordingUsage(fails=True))

    answer = await handle_chat_request(gateway.parts, KNOWN_KEY, chat_body(), "use")

    assert answer.result.content == f"model-a answers {PRIVATE_TEXT}"


async def test_when_the_usage_recorder_fails_the_caller_still_gets_the_refusal() -> None:
    gateway = MadeUpGateway(usage=RecordingUsage(fails=True))

    with pytest.raises(ModelNotFoundError):
        await handle_chat_request(
            gateway.parts, KNOWN_KEY, chat_body(model="no-such-model"), "use"
        )


async def test_a_target_that_is_over_the_routes_time_limit_falls_back_to_the_next() -> (
    None
):
    gateway = MadeUpGateway(
        provider=MadeUpProvider(answers_after_seconds=5.0),
        later_providers=(MadeUpProvider(),),
        timeout_seconds=0.01,
    )

    answer = await handle_chat_request(gateway.parts, KNOWN_KEY, chat_body(), "use")

    assert answer.result.content == f"model-b answers {PRIVATE_TEXT}"
    [record] = gateway.usage.records
    assert (record.outcome, record.upstream_model, record.targets_tried) == (
        "ok",
        "model-b",
        2,
    )


async def test_when_the_last_target_is_over_the_time_limit_the_call_is_a_timeout() -> (
    None
):
    gateway = MadeUpGateway(
        provider=MadeUpProvider(answers_after_seconds=5.0), timeout_seconds=0.01
    )

    with pytest.raises(ProviderTimeoutError):
        await handle_chat_request(gateway.parts, KNOWN_KEY, chat_body(), "use")

    assert [record.outcome for record in gateway.usage.records] == ["failed"]


async def test_a_timeout_error_a_provider_raises_is_not_taken_for_the_time_limit() -> (
    None
):
    gateway = MadeUpGateway(
        provider=MadeUpProvider(fails_with=TimeoutError("a fault in the adapter")),
        later_providers=(MadeUpProvider(),),
    )

    with pytest.raises(TimeoutError) as raised:
        await handle_chat_request(gateway.parts, KNOWN_KEY, chat_body(), "use")

    assert not isinstance(raised.value, ProviderTimeoutError)
    assert gateway.later_providers[0].calls == []
