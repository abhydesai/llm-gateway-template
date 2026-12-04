"""The wiring: names the built implementation of each swap point and builds the app."""

import os
from http.cookiejar import CookieJar, DefaultCookiePolicy
from pathlib import Path

import httpx
from fastapi import FastAPI

from llm_gateway.create_app import create_app
from llm_gateway.environment_key_caller_directory import EnvironmentKeyCallerDirectory
from llm_gateway.gateway_settings import GatewayConfig, load_gateway_config
from llm_gateway.in_memory_response_cache import InMemoryResponseCache
from llm_gateway.json_log_usage_recorder import (
    JsonLogUsageRecorder,
    print_usage_records_to_stdout,
)
from llm_gateway.monotonic_clock import MonotonicClock
from llm_gateway.openai_chat_provider import OpenAiChatProvider
from llm_gateway.swap_points import GatewayParts
from llm_gateway.token_bucket_rate_limiter import TokenBucketRateLimiter


def build_gateway_parts(
    config: GatewayConfig, http_client: httpx.AsyncClient
) -> GatewayParts:
    """Build the gateway's parts from the settings. Swap an implementation here."""
    clock = MonotonicClock()
    return GatewayParts(
        routes={route.model: route for route in config.routes},
        providers={
            provider.name: OpenAiChatProvider(
                base_url=provider.base_url,
                api_key=provider.api_key,
                http_client=http_client,
            )
            for provider in config.providers
        },
        callers=EnvironmentKeyCallerDirectory(config.callers),
        rate_limiter=TokenBucketRateLimiter(
            config.rate_limit.burst, config.rate_limit.per_second, clock
        ),
        cache=InMemoryResponseCache(config.cache.seconds_to_live, clock),
        usage=JsonLogUsageRecorder(),
        clock=clock,
    )


def create_app_from_environment() -> FastAPI:
    """Build the app from the settings file that `GATEWAY_CONFIG` names."""
    path = Path(os.environ.get("GATEWAY_CONFIG", "gateway.toml"))
    config = load_gateway_config(path, os.environ)
    print_usage_records_to_stdout()
    # Not handled: closing the client when the server stops. The process ends then,
    # and its connections close with it.
    return create_app(build_gateway_parts(config, open_http_client()))


def open_http_client(
    transport: httpx.AsyncBaseTransport | None = None,
) -> httpx.AsyncClient:
    """Return the client every provider call goes through. A test gives a transport."""
    # No time limit on the client: the request handler sets the limit of each call from
    # the route. The cookie jar accepts no domain, so a cookie one provider reply sets
    # is not sent with a later call, which may be for another caller.
    no_cookies = CookieJar(policy=DefaultCookiePolicy(allowed_domains=[]))
    return httpx.AsyncClient(timeout=None, transport=transport, cookies=no_cookies)
