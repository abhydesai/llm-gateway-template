"""The caller directory: a caller is found by its key and by no other."""

import pytest

from llm_gateway.environment_key_caller_directory import EnvironmentKeyCallerDirectory
from llm_gateway.gateway_settings import CallerSettings
from llm_gateway.gateway_types import Caller

DIRECTORY = EnvironmentKeyCallerDirectory(
    (
        CallerSettings(name="app-one", key="key-of-app-one"),
        CallerSettings(name="app-two", key="key-of-app-two"),
    )
)


async def test_each_caller_is_found_by_its_own_key() -> None:
    assert await DIRECTORY.find_caller("key-of-app-one") == Caller("app-one")
    assert await DIRECTORY.find_caller("key-of-app-two") == Caller("app-two")


@pytest.mark.parametrize(
    "api_key",
    ["", "key-of-app-three", "key-of-app-on", "key-of-app-one ", "KEY-OF-APP-ONE", "é"],
)
async def test_no_caller_is_found_by_a_key_that_is_not_exactly_its_own(
    api_key: str,
) -> None:
    assert await DIRECTORY.find_caller(api_key) is None
