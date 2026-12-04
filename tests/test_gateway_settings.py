"""Tests for loading the settings file: rule 15, and rule 12 for its printed form."""

from pathlib import Path

import pytest

from llm_gateway.gateway_errors import SettingsError
from llm_gateway.gateway_settings import load_gateway_config
from llm_gateway.gateway_types import Route, Target

USABLE_SETTINGS = """
[rate_limit]
burst = 10
per_second = 1.0

[cache]
seconds_to_live = 3600

[[providers]]
name = "first-provider"
base_url = "https://first.example/v1"
api_key_env = "FIRST_PROVIDER_KEY"

[[providers]]
name = "second-provider"
base_url = "https://second.example/v1"
api_key_env = "SECOND_PROVIDER_KEY"

[[callers]]
name = "app-one"
key_env = "APP_ONE_KEY"

[[callers]]
name = "app-two"
key_env = "APP_TWO_KEY"

[[routes]]
model = "default"
cache = true
timeout_seconds = 60
targets = [
  { provider = "first-provider", upstream_model = "model-a" },
  { provider = "second-provider", upstream_model = "model-b" },
]

[[routes]]
model = "small"
timeout_seconds = 12.5
targets = [{ provider = "first-provider", upstream_model = "model-c" }]
"""

USABLE_ENVIRONMENT = {
    "FIRST_PROVIDER_KEY": "provider-secret-one",
    "SECOND_PROVIDER_KEY": "provider-secret-two",
    "APP_ONE_KEY": "gateway-secret-one",
    "APP_TWO_KEY": "gateway-secret-two",
}


def write_settings(folder: Path, text: str) -> Path:
    path = folder / "gateway.toml"
    path.write_text(text)
    return path


def test_a_usable_settings_file_loads_with_each_key_read_from_the_environment(
    tmp_path: Path,
) -> None:
    config = load_gateway_config(
        write_settings(tmp_path, USABLE_SETTINGS), USABLE_ENVIRONMENT
    )

    assert (config.rate_limit.burst, config.rate_limit.per_second) == (10, 1.0)
    assert config.cache.seconds_to_live == 3600
    assert [(p.name, p.base_url, p.api_key) for p in config.providers] == [
        ("first-provider", "https://first.example/v1", "provider-secret-one"),
        ("second-provider", "https://second.example/v1", "provider-secret-two"),
    ]
    assert [(c.name, c.key) for c in config.callers] == [
        ("app-one", "gateway-secret-one"),
        ("app-two", "gateway-secret-two"),
    ]
    assert config.routes == (
        Route(
            model="default",
            targets=(
                Target("first-provider", "model-a"),
                Target("second-provider", "model-b"),
            ),
            cache=True,
            timeout_seconds=60,
        ),
        Route(
            model="small",
            targets=(Target("first-provider", "model-c"),),
            cache=False,
            timeout_seconds=12.5,
        ),
    )


def test_a_target_that_names_an_unknown_provider_stops_the_start_with_the_route_named(
    tmp_path: Path,
) -> None:
    settings = USABLE_SETTINGS.replace(
        'provider = "second-provider", upstream_model = "model-b"',
        'provider = "missing-provider", upstream_model = "model-b"',
    )

    with pytest.raises(SettingsError) as stopped:
        load_gateway_config(write_settings(tmp_path, settings), USABLE_ENVIRONMENT)

    assert "default" in str(stopped.value)
    assert "missing-provider" in str(stopped.value)


def test_a_route_that_repeats_a_target_stops_the_start_with_the_route_named(
    tmp_path: Path,
) -> None:
    repeated = USABLE_SETTINGS.replace(
        '{ provider = "second-provider", upstream_model = "model-b" }',
        '{ provider = "first-provider", upstream_model = "model-a" }',
    )

    with pytest.raises(SettingsError) as stopped:
        load_gateway_config(write_settings(tmp_path, repeated), USABLE_ENVIRONMENT)

    assert 'routes "default"' in str(stopped.value)
    assert "first-provider" in str(stopped.value)
    assert "model-a" in str(stopped.value)


def test_one_provider_with_two_models_in_a_route_is_not_a_repeated_target(
    tmp_path: Path,
) -> None:
    two_models = USABLE_SETTINGS.replace(
        '{ provider = "second-provider", upstream_model = "model-b" }',
        '{ provider = "first-provider", upstream_model = "model-b" }',
    )

    config = load_gateway_config(write_settings(tmp_path, two_models), USABLE_ENVIRONMENT)

    assert config.routes[0].targets == (
        Target("first-provider", "model-a"),
        Target("first-provider", "model-b"),
    )


@pytest.mark.parametrize(
    ("unique", "repeated", "section"),
    [
        ('name = "second-provider"', 'name = "first-provider"', "providers"),
        ('name = "app-two"', 'name = "app-one"', "callers"),
        ('model = "small"', 'model = "default"', "routes"),
    ],
)
def test_a_repeated_name_stops_the_start_with_the_name_and_its_section_named(
    tmp_path: Path, unique: str, repeated: str, section: str
) -> None:
    settings = USABLE_SETTINGS.replace(unique, repeated)

    with pytest.raises(SettingsError) as stopped:
        load_gateway_config(write_settings(tmp_path, settings), USABLE_ENVIRONMENT)

    assert section in str(stopped.value)
    assert repeated.split('"')[1] in str(stopped.value)


@pytest.mark.parametrize(
    ("variable", "entry"),
    [("SECOND_PROVIDER_KEY", "second-provider"), ("APP_TWO_KEY", "app-two")],
)
@pytest.mark.parametrize("unusable_value", [None, "", "a-key\n", "a key"])
def test_an_environment_variable_that_is_no_usable_key_stops_the_start_naming_the_entry(
    tmp_path: Path, variable: str, entry: str, unusable_value: str | None
) -> None:
    environment = {k: v for k, v in USABLE_ENVIRONMENT.items() if k != variable}
    if unusable_value is not None:
        environment[variable] = unusable_value

    with pytest.raises(SettingsError) as stopped:
        load_gateway_config(write_settings(tmp_path, USABLE_SETTINGS), environment)

    assert entry in str(stopped.value)
    assert variable in str(stopped.value)
    assert "a-key" not in str(stopped.value)


@pytest.mark.parametrize(
    ("usable", "unusable", "named"),
    [
        (
            'targets = [{ provider = "first-provider", upstream_model = "model-c" }]',
            "targets = []",
            "small",
        ),
        ("burst = 10", "burst = 0", "burst"),
        ("burst = 10", 'burst = "10"', "burst"),
        ("burst = 10", "burst = 2.5", "burst"),
        ("per_second = 1.0", "per_second = 0", "per_second"),
        ("per_second = 1.0", "per_second = inf", "per_second"),
        ("per_second = 1.0", "", "per_second"),
        ("seconds_to_live = 3600", "seconds_to_live = -1", "seconds_to_live"),
        ("[cache]\nseconds_to_live = 3600", "", "cache"),
        ("cache = true", 'cache = "false"', "default"),
        ('base_url = "https://second.example/v1"', "", "second-provider"),
        ('base_url = "https://second.example/v1"', "base_url = 7", "second-provider"),
        (
            'base_url = "https://second.example/v1"',
            'base_url = "second.example/v1"',
            "second-provider",
        ),
        (
            'base_url = "https://second.example/v1"',
            'base_url = "localhost:11434/v1"',
            "second-provider",
        ),
        ('base_url = "https://second.example/v1"', 'base_url = "https://"', "second"),
        ("timeout_seconds = 12.5", "", "small"),
        ("timeout_seconds = 12.5", "timeout_seconds = 0", "small"),
        ("timeout_seconds = 12.5", 'timeout_seconds = "12.5"', "small"),
        ('name = "app-two"', 'name = ""', "callers"),
        ('upstream_model = "model-b"', 'upstream_model = ""', "default"),
    ],
)
def test_a_missing_field_or_an_unusable_value_stops_the_start_with_the_entry_named(
    tmp_path: Path, usable: str, unusable: str, named: str
) -> None:
    assert USABLE_SETTINGS.count(usable) == 1
    settings = USABLE_SETTINGS.replace(usable, unusable)

    with pytest.raises(SettingsError) as stopped:
        load_gateway_config(write_settings(tmp_path, settings), USABLE_ENVIRONMENT)

    assert named in str(stopped.value)


def test_a_settings_file_that_is_missing_stops_the_start_with_the_file_named(
    tmp_path: Path,
) -> None:
    missing = tmp_path / "gateway.toml"

    with pytest.raises(SettingsError) as stopped:
        load_gateway_config(missing, USABLE_ENVIRONMENT)

    assert str(missing) in str(stopped.value)
    assert "gateway.example.toml" in str(stopped.value)


def test_a_settings_file_that_is_not_utf_8_text_stops_the_start_with_the_file_named(
    tmp_path: Path,
) -> None:
    path = tmp_path / "gateway.toml"
    path.write_bytes(b"[rate_limit]\nburst = 10  # \xff\n")

    with pytest.raises(SettingsError) as stopped:
        load_gateway_config(path, USABLE_ENVIRONMENT)

    assert str(path) in str(stopped.value)


def test_a_settings_file_that_is_not_valid_toml_stops_the_start_with_the_file_named(
    tmp_path: Path,
) -> None:
    path = write_settings(tmp_path, "[rate_limit\nburst = 10\n")

    with pytest.raises(SettingsError) as stopped:
        load_gateway_config(path, USABLE_ENVIRONMENT)

    assert str(path) in str(stopped.value)


def test_two_callers_with_the_same_key_stop_the_start_with_both_named_and_no_key_shown(
    tmp_path: Path,
) -> None:
    environment = USABLE_ENVIRONMENT | {"APP_TWO_KEY": "gateway-secret-one"}

    with pytest.raises(SettingsError) as stopped:
        load_gateway_config(write_settings(tmp_path, USABLE_SETTINGS), environment)

    assert "app-one" in str(stopped.value)
    assert "app-two" in str(stopped.value)
    assert "gateway-secret-one" not in str(stopped.value)


def test_the_printed_form_of_the_settings_holds_no_key(tmp_path: Path) -> None:
    config = load_gateway_config(
        write_settings(tmp_path, USABLE_SETTINGS), USABLE_ENVIRONMENT
    )

    printed = f"{config!r} {config} {config.providers!r} {config.callers!r}"

    for key in USABLE_ENVIRONMENT.values():
        assert key not in printed
    assert "first-provider" in printed
