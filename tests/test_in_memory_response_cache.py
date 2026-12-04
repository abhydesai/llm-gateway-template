"""Tests for the in-memory cache's time to live, on a clock the test sets: rule 9."""

from llm_gateway.gateway_types import ChatResult, TokenUsage
from llm_gateway.in_memory_response_cache import InMemoryResponseCache
from tests.made_up_parts import SettableClock


def answer(content: str) -> ChatResult:
    return ChatResult(content=content, finish_reason="stop", usage=TokenUsage(1, 1))


async def test_an_entry_is_returned_until_its_time_to_live_has_passed() -> None:
    clock = SettableClock()
    cache = InMemoryResponseCache(seconds_to_live=60.0, clock=clock)
    await cache.put("key", answer("first"))

    clock.time += 59.0
    assert await cache.get("key") == answer("first")
    clock.time += 1.0

    assert await cache.get("key") is None


async def test_a_key_that_was_never_stored_is_a_miss() -> None:
    cache = InMemoryResponseCache(seconds_to_live=60.0, clock=SettableClock())

    assert await cache.get("key") is None


async def test_storing_a_key_again_replaces_the_answer_and_restarts_its_time() -> None:
    clock = SettableClock()
    cache = InMemoryResponseCache(seconds_to_live=60.0, clock=clock)
    await cache.put("key", answer("first"))
    clock.time += 50.0
    await cache.put("key", answer("second"))

    clock.time += 50.0

    assert await cache.get("key") == answer("second")


async def test_storing_a_key_leaves_other_keys_as_they_were() -> None:
    clock = SettableClock()
    cache = InMemoryResponseCache(seconds_to_live=60.0, clock=clock)
    await cache.put("old", answer("old"))
    clock.time += 30.0
    await cache.put("young", answer("young"))

    clock.time += 30.0
    await cache.put("new", answer("new"))

    assert await cache.get("old") is None
    assert await cache.get("young") == answer("young")
    assert await cache.get("new") == answer("new")
