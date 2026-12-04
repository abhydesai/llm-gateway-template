"""A response cache that keeps answers in a dictionary, each for a time to live."""

from llm_gateway.gateway_types import ChatResult
from llm_gateway.swap_points import Clock


class InMemoryResponseCache:
    """Returns a stored answer until `seconds_to_live` have passed on the clock."""

    def __init__(self, seconds_to_live: float, clock: Clock) -> None:
        self._seconds_to_live = seconds_to_live
        self._clock = clock
        # By key: the answer and when it was stored. Kept in the order of storing.
        self._entries: dict[str, tuple[ChatResult, float]] = {}

    async def get(self, key: str) -> ChatResult | None:
        """Return the answer stored under the key, or None if there is none in time."""
        entry = self._entries.get(key)
        # Not handled: an expired entry is not returned, but it stays in memory until
        # the next `put`. The cache also has no limit on how many entries it holds.
        if entry is None or self._has_expired(entry[1]):
            return None
        return entry[0]

    async def put(self, key: str, result: ChatResult) -> None:
        """Store the answer under the key, and drop the entries whose time has passed."""
        self._entries.pop(key, None)
        # The oldest entries come first, so the expired ones are at the front.
        while self._entries:
            oldest_key, (_, stored_at) = next(iter(self._entries.items()))
            if not self._has_expired(stored_at):
                break
            del self._entries[oldest_key]
        self._entries[key] = (result, self._clock.now())

    def _has_expired(self, stored_at: float) -> bool:
        return self._clock.now() - stored_at >= self._seconds_to_live
