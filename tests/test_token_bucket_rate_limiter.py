"""Tests for the token bucket rate limiter on a clock the test sets: rule 4."""

from llm_gateway.token_bucket_rate_limiter import TokenBucketRateLimiter
from tests.made_up_parts import SettableClock


async def test_a_burst_of_three_allows_three_at_one_instant_and_refuses_the_next() -> (
    None
):
    limiter = TokenBucketRateLimiter(burst=3, per_second=2.0, clock=SettableClock())

    answers = [await limiter.allow("app-one") for _ in range(4)]

    assert answers == [True, True, True, False]


async def test_one_more_is_allowed_after_one_over_per_second_seconds_and_not_before() -> (
    None
):
    clock = SettableClock()
    limiter = TokenBucketRateLimiter(burst=1, per_second=2.0, clock=clock)
    assert await limiter.allow("app-one")

    clock.time += 0.25
    assert not await limiter.allow("app-one")
    clock.time += 0.25

    assert await limiter.allow("app-one")
    assert not await limiter.allow("app-one")


async def test_one_callers_requests_do_not_use_another_callers_bucket() -> None:
    limiter = TokenBucketRateLimiter(burst=1, per_second=1.0, clock=SettableClock())
    assert await limiter.allow("app-one")
    assert not await limiter.allow("app-one")

    assert await limiter.allow("app-two")


async def test_a_bucket_left_alone_for_a_long_time_holds_no_more_than_the_burst() -> None:
    clock = SettableClock()
    limiter = TokenBucketRateLimiter(burst=2, per_second=1.0, clock=clock)
    assert await limiter.allow("app-one")

    clock.time += 3600.0
    answers = [await limiter.allow("app-one") for _ in range(3)]

    assert answers == [True, True, False]


async def test_retries_while_refused_do_not_delay_the_next_allowed_request() -> None:
    clock = SettableClock()
    limiter = TokenBucketRateLimiter(burst=1, per_second=0.1, clock=clock)
    assert await limiter.allow("app-one")

    for retry in range(1, 80):
        clock.time = 1000.0 + retry * 0.125
        assert not await limiter.allow("app-one")
    clock.time = 1010.0

    assert await limiter.allow("app-one")
