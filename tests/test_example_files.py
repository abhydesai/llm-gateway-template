"""The example files: `gateway.example.toml` loads with the keys `.env.example` names."""

from pathlib import Path

from llm_gateway.gateway_settings import load_gateway_config
from llm_gateway.gateway_wiring import build_gateway_parts, open_http_client

REPO = Path(__file__).parent.parent


def names_in_the_example_env_file() -> list[str]:
    lines = (REPO / ".env.example").read_text().splitlines()
    return [line.split("=")[0] for line in lines if line and not line.startswith("#")]


def test_the_example_settings_load_with_the_keys_the_example_env_file_names() -> None:
    environment = {
        name: f"made-up-key-{number}"
        for number, name in enumerate(names_in_the_example_env_file())
    }

    config = load_gateway_config(REPO / "gateway.example.toml", environment)
    parts = build_gateway_parts(config, open_http_client())

    assert environment
    assert set(parts.routes) == {route.model for route in config.routes}


def test_the_example_env_file_holds_names_and_no_key() -> None:
    lines = (REPO / ".env.example").read_text().splitlines()
    values = [line.split("=", 1)[1] for line in lines if "=" in line and line[0] != "#"]

    assert values
    assert all(value == "" for value in values)
