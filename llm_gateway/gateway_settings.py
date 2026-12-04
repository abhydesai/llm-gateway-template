"""Loads the settings file, reads each key from the environment and checks the result."""

import math
import tomllib
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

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
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise SettingsError(
            f"{path}: the file is missing or cannot be read. "
            "Copy `gateway.example.toml` to start one."
        ) from None
    try:
        settings = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise SettingsError(f"{path}: the file is not valid TOML: {error}") from None
    rate_limit = _table(settings, "rate_limit")
    cache = _table(settings, "cache")
    config = GatewayConfig(
        rate_limit=RateLimitSettings(
            burst=int(_positive_number(rate_limit, "burst", "rate_limit", whole=True)),
            per_second=_positive_number(rate_limit, "per_second", "rate_limit"),
        ),
        cache=CacheSettings(
            seconds_to_live=_positive_number(cache, "seconds_to_live", "cache")
        ),
        providers=tuple(
            ProviderSettings(
                name=_text(entry, "name", where),
                base_url=_http_url(entry, "base_url", where),
                api_key=_key_from(environ, _text(entry, "api_key_env", where), where),
            )
            for where, entry in _entries(settings, "providers", "name")
        ),
        callers=tuple(
            CallerSettings(
                name=_text(entry, "name", where),
                key=_key_from(environ, _text(entry, "key_env", where), where),
            )
            for where, entry in _entries(settings, "callers", "name")
        ),
        routes=tuple(
            _read_route(entry, where)
            for where, entry in _entries(settings, "routes", "model")
        ),
    )
    _check_config(config)
    return config


def _table(settings: Mapping[str, Any], section: str) -> Mapping[str, Any]:
    table = settings.get(section)
    if not isinstance(table, dict):
        raise SettingsError(f"{section}: the section is missing")
    return table


def _entries(
    settings: Mapping[str, Any], section: str, name_field: str
) -> list[tuple[str, Mapping[str, Any]]]:
    """Return each entry of a section with the words an error uses to name it."""
    entries = settings.get(section)
    if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
        raise SettingsError(f"{section}: the section is missing")
    named = []
    for number, entry in enumerate(entries, start=1):
        name = entry.get(name_field)
        has_name = isinstance(name, str) and name
        named.append(
            (f'{section} "{name}"' if has_name else f"{section} entry {number}", entry)
        )
    return named


def _text(entry: Mapping[str, Any], name: str, where: str) -> str:
    if name not in entry:
        raise SettingsError(f"{where}: `{name}` is missing")
    value = entry[name]
    if not isinstance(value, str) or not value:
        raise SettingsError(f"{where}: `{name}` must be text and not empty")
    return value


def _http_url(entry: Mapping[str, Any], name: str, where: str) -> str:
    value = _text(entry, name, where)
    try:
        url = urlsplit(value)
    except ValueError:
        url = None
    if url is None or url.scheme not in ("http", "https") or not url.hostname:
        raise SettingsError(
            f"{where}: `{name}` must start with http:// or https:// and name a host"
        )
    return value


def _positive_number(
    entry: Mapping[str, Any], name: str, where: str, whole: bool = False
) -> float:
    if name not in entry:
        raise SettingsError(f"{where}: `{name}` is missing")
    value = entry[name]
    kinds = int if whole else (int, float)
    # In Python true is an int, so a boolean is refused by name.
    is_number = isinstance(value, kinds) and not isinstance(value, bool)
    if not is_number or not math.isfinite(value) or value <= 0:
        kind = "a whole number" if whole else "a number"
        raise SettingsError(f"{where}: `{name}` must be {kind} above zero")
    return value


def _key_from(environ: Mapping[str, str], variable: str, where: str) -> str:
    key = environ.get(variable, "")
    if not key:
        raise SettingsError(
            f"{where}: the environment variable {variable} is missing or empty"
        )
    # A key is sent as one word of an `Authorization` header, so a key with a space or
    # a line break in it, such as one read from a file with its line end, never matches.
    if any(character.isspace() for character in key):
        raise SettingsError(
            f"{where}: the environment variable {variable} holds a space or a line break"
        )
    return key


def _read_route(entry: Mapping[str, Any], where: str) -> Route:
    targets = entry.get("targets")
    if not isinstance(targets, list) or not targets:
        raise SettingsError(f"{where}: `targets` must hold at least one target")
    cache = entry.get("cache", False)
    if not isinstance(cache, bool):
        raise SettingsError(f"{where}: `cache` must be true or false")
    return Route(
        model=_text(entry, "model", where),
        targets=tuple(
            _read_target(target, f"{where}, target {number}")
            for number, target in enumerate(targets, start=1)
        ),
        cache=cache,
        timeout_seconds=_positive_number(entry, "timeout_seconds", where),
    )


def _read_target(target: Any, where: str) -> Target:
    if not isinstance(target, dict):
        raise SettingsError(f"{where}: a target must be a table")
    return Target(
        provider_name=_text(target, "provider", where),
        upstream_model=_text(target, "upstream_model", where),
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
        for target, count in Counter(route.targets).items():
            if count > 1:
                raise SettingsError(
                    f'routes "{route.model}": the target "{target.provider_name}" '
                    f'with "{target.upstream_model}" is repeated'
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
