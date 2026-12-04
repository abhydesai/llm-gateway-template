"""The wiring: an app built from made-up settings serves a request end to end."""

import json
import logging
import re
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest

from llm_gateway.create_app import create_app
from llm_gateway.gateway_errors import SettingsError
from llm_gateway.gateway_settings import load_gateway_config
from llm_gateway.gateway_wiring import (
    build_gateway_parts,
    create_app_from_environment,
    open_http_client,
)
from llm_gateway.json_log_usage_recorder import usage_logger

SETTINGS = """
[rate_limit]
burst = 1
per_second = 1.0

[cache]
seconds_to_live = 3600

[[providers]]
name = "made-up-provider"
base_url = "https://provider.example/v1"
api_key_env = "PROVIDER_KEY"

[[callers]]
name = "app-one"
key_env = "APP_ONE_KEY"

[[routes]]
model = "default"
timeout_seconds = 30
targets = [{ provider = "made-up-provider", upstream_model = "model-a" }]
"""
ENVIRONMENT = {"PROVIDER_KEY": "the-key-of-the-provider", "APP_ONE_KEY": "key-of-app-one"}
CHAT_BODY = {"model": "default", "messages": [{"role": "user", "content": "Hello"}]}
WITH_THE_KEY = {"Authorization": "Bearer key-of-app-one"}


def write_settings(folder: Path) -> Path:
    path = folder / "gateway.toml"
    path.write_text(SETTINGS)
    return path


def made_up_network(request: httpx.Request) -> httpx.Response:
    reply = {
        "choices": [{"message": {"content": "Hi"}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 5, "completion_tokens": 1},
    }
    return httpx.Response(200, json=reply)


async def test_an_app_built_from_settings_serves_a_request_and_writes_one_usage_line(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    config = load_gateway_config(write_settings(tmp_path), ENVIRONMENT)
    network = open_http_client(httpx.MockTransport(made_up_network))
    app = create_app(build_gateway_parts(config, network))
    transport = httpx.ASGITransport(app=app)

    with caplog.at_level(logging.INFO, logger=usage_logger.name):
        async with httpx.AsyncClient(transport=transport, base_url="http://g") as client:
            answered = await client.post(
                "/v1/chat/completions", json=CHAT_BODY, headers=WITH_THE_KEY
            )
            over_the_limit = await client.post(
                "/v1/chat/completions", json=CHAT_BODY, headers=WITH_THE_KEY
            )

    assert answered.status_code == 200
    assert answered.json()["choices"][0]["message"]["content"] == "Hi"
    # The settings give a burst of one, so the built rate limiter refuses the second.
    assert over_the_limit.status_code == 429
    usage_lines = [
        json.loads(record.getMessage())
        for record in caplog.records
        if record.name == usage_logger.name
    ]
    assert [line["outcome"] for line in usage_lines] == ["ok", "rate_limited"]
    # The time of day in UTC, to the second, on a line of each kind.
    for line in usage_lines:
        assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", line["at"])
    assert usage_lines[0] | {"at": ""} == {
        "at": "",
        "caller_name": "app-one",
        "model": "default",
        "provider_name": "made-up-provider",
        "upstream_model": "model-a",
        "input_tokens": 5,
        "output_tokens": 1,
        "outcome": "ok",
        "targets_tried": 1,
    }


async def test_the_http_client_sends_no_cookie_that_a_provider_set() -> None:
    cookie_headers_received = []

    def network_that_sets_a_cookie(request: httpx.Request) -> httpx.Response:
        cookie_headers_received.append(request.headers.get("Cookie"))
        return httpx.Response(200, headers={"Set-Cookie": "session=of-one-caller"})

    client = open_http_client(httpx.MockTransport(network_that_sets_a_cookie))
    async with client:
        await client.get("https://provider.example/v1")
        await client.get("https://provider.example/v1")

    assert cookie_headers_received == [None, None]


@pytest.fixture
def usage_logger_as_it_was() -> Iterator[None]:
    """Undo what starting the app from the environment does to the usage logger."""
    handlers, propagate = list(usage_logger.handlers), usage_logger.propagate
    level = usage_logger.level
    yield
    usage_logger.handlers, usage_logger.propagate = handlers, propagate
    usage_logger.setLevel(level)


@pytest.mark.usefixtures("usage_logger_as_it_was")
async def test_the_app_from_the_environment_knows_its_caller_and_prints_one_usage_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("GATEWAY_CONFIG", str(write_settings(tmp_path)))
    for variable, key in ENVIRONMENT.items():
        monkeypatch.setenv(variable, key)
    # The settings have no route for this model, so the request ends before a provider
    # is called and the test needs no network.
    body_with_an_unknown_model = CHAT_BODY | {"model": "a-model-with-no-route"}

    transport = httpx.ASGITransport(app=create_app_from_environment())
    async with httpx.AsyncClient(transport=transport, base_url="http://g") as client:
        health = await client.get("/healthz")
        refused = await client.post(
            "/v1/chat/completions",
            json=CHAT_BODY,
            headers={"Authorization": "Bearer a-key-nobody-has"},
        )
        from_the_caller = await client.post(
            "/v1/chat/completions", json=body_with_an_unknown_model, headers=WITH_THE_KEY
        )

    assert health.status_code == 200
    assert refused.status_code == 401
    assert from_the_caller.status_code == 404
    printed_lines = capsys.readouterr().out.splitlines()
    assert len(printed_lines) == 1
    assert json.loads(printed_lines[0])["caller_name"] == "app-one"


@pytest.mark.usefixtures("usage_logger_as_it_was")
def test_the_app_is_not_built_when_the_environment_lacks_a_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GATEWAY_CONFIG", str(write_settings(tmp_path)))
    monkeypatch.setenv("APP_ONE_KEY", "key-of-app-one")
    monkeypatch.delenv("PROVIDER_KEY", raising=False)

    with pytest.raises(SettingsError) as stopped:
        create_app_from_environment()

    assert "PROVIDER_KEY" in str(stopped.value)
