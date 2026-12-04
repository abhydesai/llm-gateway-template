"""A caller directory that holds the gateway keys read from the environment."""

import hmac

from llm_gateway.gateway_settings import CallerSettings
from llm_gateway.gateway_types import Caller


class EnvironmentKeyCallerDirectory:
    """Finds a caller by its gateway key. The keys are fixed when the gateway starts."""

    def __init__(self, callers: tuple[CallerSettings, ...]) -> None:
        self._callers = tuple(
            (caller.key.encode(), Caller(caller.name)) for caller in callers
        )

    async def find_caller(self, api_key: str) -> Caller | None:
        """Return the caller whose key this is, or None."""
        sent_key = api_key.encode()
        found = None
        # Every key is compared, in constant time, so how long a refusal takes tells
        # nothing about the keys. The settings loader refuses two callers with one key,
        # so at most one matches.
        for key, caller in self._callers:
            if hmac.compare_digest(key, sent_key):
                found = caller
        return found
