"""Loads the settings file, reads each key from the environment and checks the result."""

import tomllib
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from llm_gateway.gateway_errors import SettingsError
from llm_gateway.gateway_types import Route, Target


@dataclass(frozen=True)
class RateLimitSettings:
    burst: int
    per_second: float


@dataclass(frozen=True)
class CacheSettings:
    seconds_to_live: float


@dataclass(frozen=True)
class ProviderSettings:
    name: str
    base_url: str
    api_key: str = field(repr=False)


@dataclass(frozen=True)
class CallerSettings:
    name: str
    key: str = field(repr=False)


@dataclass(frozen=True)
class GatewayConfig:
    rate_limit: RateLimitSettings
    cache: CacheSettings
    providers: tuple[ProviderSettings, ...]
    callers: tuple[CallerSettings, ...]
    routes: tuple[Route, ...]


def load_gateway_config(path: Path, environ: Mapping[str, str]) -> GatewayConfig:
    """Read the settings file at `path`, or raise SettingsError naming the entry."""
    settings = tomllib.loads(path.read_text())
    config = GatewayConfig(
        rate_limit=RateLimitSettings(
            burst=settings["rate_limit"]["burst"],
            per_second=settings["rate_limit"]["per_second"],
        ),
        cache=CacheSettings(seconds_to_live=settings["cache"]["seconds_to_live"]),
        providers=tuple(
            ProviderSettings(
                name=entry["name"],
                base_url=entry["base_url"],
                api_key=_read_key(environ, entry["api_key_env"], "providers", entry),
            )
            for entry in settings["providers"]
        ),
        callers=tuple(
            CallerSettings(
                name=entry["name"],
                key=_read_key(environ, entry["key_env"], "callers", entry),
            )
            for entry in settings["callers"]
        ),
        routes=tuple(_read_route(entry) for entry in settings["routes"]),
    )
    _check_config(config)
    return config


def _read_key(
    environ: Mapping[str, str], variable: str, section: str, entry: Mapping[str, Any]
) -> str:
    key = environ.get(variable, "")
    if not key:
        raise SettingsError(
            f'{section} "{entry["name"]}": the environment variable {variable} '
            "is missing or empty"
        )
    return key


def _read_route(entry: Mapping[str, Any]) -> Route:
    return Route(
        model=entry["model"],
        targets=tuple(
            Target(
                provider_name=target["provider"], upstream_model=target["upstream_model"]
            )
            for target in entry["targets"]
        ),
        cache=entry.get("cache", False),
    )


def _check_config(config: GatewayConfig) -> None:
    _check_no_name_repeats("providers", (p.name for p in config.providers))
    _check_no_name_repeats("callers", (c.name for c in config.callers))
    _check_no_name_repeats("routes", (r.model for r in config.routes))
    provider_names = {p.name for p in config.providers}
    for route in config.routes:
        for target in route.targets:
            if target.provider_name not in provider_names:
                raise SettingsError(
                    f'routes "{route.model}": a target names the unknown provider '
                    f'"{target.provider_name}"'
                )
    caller_of_key: dict[str, str] = {}
    for caller in config.callers:
        if caller.key in caller_of_key:
            raise SettingsError(
                f'callers "{caller_of_key[caller.key]}" and "{caller.name}" '
                "have the same key"
            )
        caller_of_key[caller.key] = caller.name


def _check_no_name_repeats(section: str, names: Iterable[str]) -> None:
    for name, count in Counter(names).items():
        if count > 1:
            raise SettingsError(f'{section}: the name "{name}" is repeated')
