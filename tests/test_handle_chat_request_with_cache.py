"""The request handler's use of the cache, with made-up parts: rules 8, 9 and 19."""

import pytest

from llm_gateway.gateway_errors import ProviderFailedError
from llm_gateway.gateway_types import CacheControl
from llm_gateway.handle_chat_request import handle_chat_request
from tests.made_up_parts import (
    KNOWN_KEY,
    OTHER_KNOWN_KEY,
    PRIVATE_TEXT,
    MadeUpCache,
    MadeUpGateway,
    MadeUpProvider,
    chat_body,
)


async def test_the_same_request_sent_twice_calls_a_provider_once() -> None:
    gateway = MadeUpGateway(routes_cache=True)

    first = await handle_chat_request(gateway.parts, KNOWN_KEY, chat_body(), "use")
    second = await handle_chat_request(gateway.parts, KNOWN_KEY, chat_body(), "use")

    assert len(gateway.provider.calls) == 1
    assert second.result == first.result
    assert (first.from_cache, second.from_cache) == (False, True)
    first_record, second_record = gateway.usage.records
    assert first_record.outcome == "ok"
    assert (second_record.outcome, second_record.provider_name) == ("cached", "")
    assert (second_record.input_tokens, second_record.output_tokens) == (0, 0)
    assert second_record.targets_tried == 0


async def test_a_request_answered_from_the_cache_takes_one_from_the_rate_limit() -> None:
    gateway = MadeUpGateway(routes_cache=True)

    await handle_chat_request(gateway.parts, KNOWN_KEY, chat_body(), "use")
    await handle_chat_request(gateway.parts, KNOWN_KEY, chat_body(), "use")

    assert gateway.rate_limiter.asked_for == ["app-one", "app-one"]


@pytest.mark.parametrize(
    ("api_key", "raw_body"),
    [
        (OTHER_KNOWN_KEY, chat_body()),
        (KNOWN_KEY, chat_body(model="other-name")),
        (KNOWN_KEY, chat_body(messages=[{"role": "user", "content": "other text"}])),
        (KNOWN_KEY, chat_body(max_tokens=5)),
        (KNOWN_KEY, chat_body(temperature=0.5)),
    ],
    ids=["caller", "model", "messages", "max_tokens", "temperature"],
)
async def test_a_change_of_caller_model_messages_max_tokens_or_temperature_misses(
    api_key: str, raw_body: bytes
) -> None:
    gateway = MadeUpGateway(routes_cache=True)
    await handle_chat_request(gateway.parts, KNOWN_KEY, chat_body(), "use")

    answer = await handle_chat_request(gateway.parts, api_key, raw_body, "use")

    assert not answer.from_cache
    assert len(gateway.provider.calls) == 2


async def test_a_request_on_a_route_with_the_cache_off_is_not_looked_up_or_stored() -> (
    None
):
    gateway = MadeUpGateway(routes_cache=False)

    await handle_chat_request(gateway.parts, KNOWN_KEY, chat_body(), "use")
    await handle_chat_request(gateway.parts, KNOWN_KEY, chat_body(), "use")

    assert (gateway.cache.keys_looked_up, gateway.cache.stored) == ([], {})
    assert len(gateway.provider.calls) == 2


async def test_a_request_with_no_cache_is_not_looked_up_and_its_answer_is_stored() -> (
    None
):
    gateway = MadeUpGateway(routes_cache=True)
    await handle_chat_request(gateway.parts, KNOWN_KEY, chat_body(), "use")

    fresh = await handle_chat_request(gateway.parts, KNOWN_KEY, chat_body(), "no-cache")

    assert not fresh.from_cache
    assert len(gateway.provider.calls) == 2
    assert len(gateway.cache.keys_looked_up) == 1

    unprimed = MadeUpGateway(routes_cache=True)
    await handle_chat_request(unprimed.parts, KNOWN_KEY, chat_body(), "no-cache")
    assert list(unprimed.cache.stored.values()) == [fresh.result]


async def test_a_request_with_no_store_is_not_looked_up_or_stored() -> None:
    gateway = MadeUpGateway(routes_cache=True)

    await handle_chat_request(gateway.parts, KNOWN_KEY, chat_body(), "no-store")

    assert (gateway.cache.keys_looked_up, gateway.cache.stored) == ([], {})

    await handle_chat_request(gateway.parts, KNOWN_KEY, chat_body(), "use")
    unshared = await handle_chat_request(
        gateway.parts, KNOWN_KEY, chat_body(), "no-store"
    )
    assert not unshared.from_cache
    assert len(gateway.provider.calls) == 3


@pytest.mark.parametrize("cache_control", ["use", "no-cache"])
async def test_an_answer_from_a_later_target_is_not_stored(
    cache_control: CacheControl,
) -> None:
    gateway = MadeUpGateway(
        provider=MadeUpProvider(fails_with=ProviderFailedError("The provider failed.")),
        later_providers=(MadeUpProvider(),),
        routes_cache=True,
    )

    answer = await handle_chat_request(
        gateway.parts, KNOWN_KEY, chat_body(), cache_control
    )

    assert answer.result.content.startswith("model-b answers")
    assert gateway.cache.stored == {}


@pytest.mark.parametrize("cache_control", ["use", "no-cache"])
async def test_when_the_cache_fails_the_caller_still_gets_a_providers_answer(
    cache_control: CacheControl,
) -> None:
    gateway = MadeUpGateway(cache=MadeUpCache(fails=True), routes_cache=True)

    answer = await handle_chat_request(
        gateway.parts, KNOWN_KEY, chat_body(), cache_control
    )

    assert answer.result.content == f"model-a answers {PRIVATE_TEXT}"
    assert not answer.from_cache
    [record] = gateway.usage.records
    assert (record.outcome, record.provider_name, record.targets_tried) == (
        "ok",
        "made-up-provider",
        1,
    )
    assert (record.input_tokens, record.output_tokens) == (1, 4)
