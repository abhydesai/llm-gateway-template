"""The app in process: rules 17 and 18, the key's form and each errors table row."""

import httpx
import pytest

from llm_gateway.create_app import create_app
from llm_gateway.gateway_errors import (
    ProviderFailedError,
    ProviderRateLimitedError,
    ProviderRejectedRequestError,
    ProviderTimeoutError,
)
from tests.made_up_parts import (
    KNOWN_KEY,
    PRIVATE_TEXT,
    MadeUpGateway,
    MadeUpProvider,
    RecordingRateLimiter,
    chat_body,
)

CHAT_PATH = "/v1/chat/completions"
WITH_KNOWN_KEY = {"Authorization": f"Bearer {KNOWN_KEY}"}
PROVIDER_REPLY = "text-a-provider-adapter-put-in-its-error"


def client_of(gateway: MadeUpGateway) -> httpx.AsyncClient:
    """A client that calls the app in process, with no network."""
    transport = httpx.ASGITransport(app=create_app(gateway.parts))
    return httpx.AsyncClient(transport=transport, base_url="http://gateway")


async def test_an_answer_is_a_chat_completion_with_the_model_name_the_caller_sent() -> (
    None
):
    gateway = MadeUpGateway()

    async with client_of(gateway) as client:
        response = await client.post(
            CHAT_PATH, content=chat_body(model="other-name"), headers=WITH_KNOWN_KEY
        )

    assert response.status_code == 200
    body = response.json()
    assert isinstance(body.pop("id"), str)
    assert body.pop("created") == int(gateway.clock.time_of_day.timestamp())
    assert body == {
        "object": "chat.completion",
        "model": "other-name",
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": f"model-a answers {PRIVATE_TEXT}",
                },
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 1, "completion_tokens": 4, "total_tokens": 5},
    }


@pytest.mark.parametrize(
    ("cache_control", "cache_headers_of_three_requests", "provider_calls"),
    [
        (None, ["miss", "hit", "hit"], 1),
        ("max-age=0", ["miss", "hit", "hit"], 1),
        # The first is not looked up and is stored, so the plain third one is a hit.
        ("no-cache", ["miss", "miss", "hit"], 2),
        ("No-Cache", ["miss", "miss", "hit"], 2),
        # Neither is looked up or stored, so the plain third one is a miss too.
        ("no-store", ["miss", "miss", "miss"], 3),
        ("no-cache, no-store", ["miss", "miss", "miss"], 3),
        ("max-age=0,no-store", ["miss", "miss", "miss"], 3),
    ],
)
async def test_a_cache_control_header_decides_the_lookup_and_the_store_of_a_request(
    cache_control: str | None,
    cache_headers_of_three_requests: list[str],
    provider_calls: int,
) -> None:
    gateway = MadeUpGateway(routes_cache=True)
    sent_twice = WITH_KNOWN_KEY | (
        {"Cache-Control": cache_control} if cache_control else {}
    )

    async with client_of(gateway) as client:
        responses = [
            await client.post(CHAT_PATH, content=chat_body(), headers=headers)
            for headers in (sent_twice, sent_twice, WITH_KNOWN_KEY)
        ]

    assert [response.status_code for response in responses] == [200, 200, 200]
    assert [
        response.headers["X-Gateway-Cache"] for response in responses
    ] == cache_headers_of_three_requests
    assert len(gateway.provider.calls) == provider_calls


async def test_no_store_wins_when_the_directives_come_as_two_cache_control_headers() -> (
    None
):
    gateway = MadeUpGateway(routes_cache=True)
    known_key = ("Authorization", f"Bearer {KNOWN_KEY}")
    on_two_lines = [
        known_key,
        ("Cache-Control", "no-cache"),
        ("Cache-Control", "no-store"),
    ]

    async with client_of(gateway) as client:
        responses = [
            await client.post(CHAT_PATH, content=chat_body(), headers=headers)
            for headers in (on_two_lines, [known_key])
        ]

    assert [response.headers["X-Gateway-Cache"] for response in responses] == [
        "miss",
        "miss",
    ]
    assert len(gateway.provider.calls) == 2


async def test_a_request_with_two_authorization_headers_gets_401() -> None:
    gateway = MadeUpGateway()
    known_key = ("Authorization", f"Bearer {KNOWN_KEY}")

    async with client_of(gateway) as client:
        response = await client.post(
            CHAT_PATH, content=chat_body(), headers=[known_key, known_key]
        )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_api_key"
    assert gateway.provider.calls == []


async def test_healthz_answers_ok_without_a_key_and_reaches_no_part() -> None:
    gateway = MadeUpGateway()

    async with client_of(gateway) as client:
        response = await client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert gateway.usage.records == []
    assert gateway.rate_limiter.asked_for == []
    assert gateway.provider.calls == []


@pytest.mark.parametrize(
    ("method", "path", "status", "code", "allow"),
    [
        ("GET", "/v1/models", 404, "not_found", None),
        ("GET", CHAT_PATH, 405, "method_not_allowed", "POST"),
        ("POST", "/healthz", 405, "method_not_allowed", "GET"),
    ],
)
async def test_a_path_or_method_the_gateway_does_not_serve_gets_the_error_shape(
    method: str, path: str, status: int, code: str, allow: str | None
) -> None:
    gateway = MadeUpGateway()

    async with client_of(gateway) as client:
        response = await client.request(method, path, headers=WITH_KNOWN_KEY)

    assert response.status_code == status
    assert set(response.json()) == {"error"}
    assert response.json()["error"]["code"] == code
    assert isinstance(response.json()["error"]["message"], str)
    # A 405 names the methods the path takes, as HTTP asks.
    assert response.headers.get("Allow") == allow
    assert gateway.usage.records == []


@pytest.mark.parametrize("scheme", ["Bearer", "bearer", "BEARER"])
async def test_a_bearer_key_is_accepted_with_the_scheme_in_any_letter_case(
    scheme: str,
) -> None:
    gateway = MadeUpGateway()

    async with client_of(gateway) as client:
        response = await client.post(
            CHAT_PATH,
            content=chat_body(),
            headers={"Authorization": f"{scheme} {KNOWN_KEY}"},
        )

    assert response.status_code == 200


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer a-key-nobody-has"},
        {"Authorization": KNOWN_KEY},
        {"Authorization": f"Basic {KNOWN_KEY}"},
        {"Authorization": "Bearer"},
        {"Authorization": f"Bearer {KNOWN_KEY} and-more"},
    ],
)
async def test_a_key_that_is_missing_unknown_or_not_a_bearer_key_gets_401(
    headers: dict[str, str],
) -> None:
    gateway = MadeUpGateway()

    async with client_of(gateway) as client:
        response = await client.post(CHAT_PATH, content=chat_body(), headers=headers)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_api_key"
    assert gateway.provider.calls == []
    assert gateway.usage.records == []


@pytest.mark.parametrize(
    ("gateway", "raw_body", "status", "code"),
    [
        (MadeUpGateway(), chat_body(stream=True), 400, "invalid_request"),
        (MadeUpGateway(), b"not json", 400, "invalid_request"),
        (MadeUpGateway(), chat_body(model="no-such-model"), 404, "model_not_found"),
        (
            MadeUpGateway(rate_limiter=RecordingRateLimiter(allows=False)),
            chat_body(),
            429,
            "rate_limited",
        ),
        (
            MadeUpGateway(MadeUpProvider(ProviderRejectedRequestError(PROVIDER_REPLY))),
            chat_body(),
            400,
            "provider_rejected_request",
        ),
        (
            MadeUpGateway(MadeUpProvider(ProviderRateLimitedError(PROVIDER_REPLY))),
            chat_body(),
            429,
            "provider_rate_limited",
        ),
        (
            MadeUpGateway(MadeUpProvider(ProviderTimeoutError(PROVIDER_REPLY))),
            chat_body(),
            504,
            "provider_timeout",
        ),
        (
            MadeUpGateway(MadeUpProvider(ProviderFailedError(PROVIDER_REPLY))),
            chat_body(),
            502,
            "provider_failed",
        ),
    ],
)
async def test_each_refused_or_failed_request_gets_its_status_and_code_in_one_shape(
    gateway: MadeUpGateway, raw_body: bytes, status: int, code: str
) -> None:
    async with client_of(gateway) as client:
        response = await client.post(CHAT_PATH, content=raw_body, headers=WITH_KNOWN_KEY)

    assert response.status_code == status
    body = response.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    assert body["error"]["code"] == code
    assert isinstance(body["error"]["message"], str)
    assert PROVIDER_REPLY not in response.text
    assert "X-Gateway-Cache" not in response.headers


async def test_an_error_that_is_not_the_gateways_own_gets_502_and_a_fixed_message() -> (
    None
):
    text_of_the_error = "a-reply-or-a-key-the-error-carried"
    gateway = MadeUpGateway(MadeUpProvider(RuntimeError(text_of_the_error)))

    async with client_of(gateway) as client:
        response = await client.post(
            CHAT_PATH, content=chat_body(), headers=WITH_KNOWN_KEY
        )

    assert response.status_code == 502
    assert response.json() == {
        "error": {"code": "provider_failed", "message": "The provider failed."}
    }
    assert text_of_the_error not in response.text
    assert [record.outcome for record in gateway.usage.records] == ["failed"]
