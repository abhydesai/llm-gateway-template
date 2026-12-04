"""The provider adapter over a made-up transport: its request, its reading, rule 12."""

import dataclasses
import json
import logging
from collections.abc import Callable

import httpx
import pytest

from llm_gateway.create_app import create_app
from llm_gateway.gateway_errors import (
    GatewayError,
    ProviderFailedError,
    ProviderRateLimitedError,
    ProviderRejectedRequestError,
    ProviderTimeoutError,
)
from llm_gateway.gateway_types import ChatMessage, ChatRequest, ChatResult, TokenUsage
from llm_gateway.openai_chat_provider import OpenAiChatProvider
from tests.made_up_parts import KNOWN_KEY, MadeUpGateway, chat_body

PROVIDER_KEY = "the-key-of-the-provider"
PROVIDER_REPLY = "text-only-the-provider-wrote"
REQUEST = ChatRequest(
    model="default",
    messages=(ChatMessage("system", "Be brief."), ChatMessage("user", "Hello")),
    max_tokens=None,
    temperature=None,
)


def readable_reply(**fields: object) -> dict[str, object]:
    reply = {
        "choices": [
            {
                "message": {"role": "assistant", "content": PROVIDER_REPLY},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 7, "completion_tokens": 3, "total_tokens": 10},
    }
    return reply | fields


def provider_that(
    answers: Callable[[httpx.Request], httpx.Response],
    base_url: str = "https://provider.example/api/v1",
) -> OpenAiChatProvider:
    """The adapter over a transport that answers each request with `answers`."""
    http_client = httpx.AsyncClient(transport=httpx.MockTransport(answers))
    return OpenAiChatProvider(
        base_url=base_url, api_key=PROVIDER_KEY, http_client=http_client
    )


def provider_that_answers(
    status: int, body: object = None, sent: list[httpx.Request] | None = None
) -> OpenAiChatProvider:
    def answer(request: httpx.Request) -> httpx.Response:
        if sent is not None:
            sent.append(request)
        if isinstance(body, bytes):
            return httpx.Response(status, content=body)
        return httpx.Response(status, json=readable_reply() if body is None else body)

    return provider_that(answer)


@pytest.mark.parametrize(
    "base_url", ["https://provider.example/api/v1", "https://provider.example/api/v1/"]
)
async def test_the_request_is_one_post_with_the_provider_key_and_the_upstream_model(
    base_url: str,
) -> None:
    sent: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(200, json=readable_reply())

    await provider_that(answer, base_url).complete_chat(REQUEST, "upstream-model-id")

    assert len(sent) == 1
    assert sent[0].method == "POST"
    assert str(sent[0].url) == "https://provider.example/api/v1/chat/completions"
    assert sent[0].headers["Authorization"] == f"Bearer {PROVIDER_KEY}"
    assert json.loads(sent[0].content) == {
        "model": "upstream-model-id",
        "messages": [
            {"role": "system", "content": "Be brief."},
            {"role": "user", "content": "Hello"},
        ],
    }


async def test_max_tokens_and_temperature_are_sent_when_the_request_has_them() -> None:
    sent: list[httpx.Request] = []
    request = dataclasses.replace(REQUEST, max_tokens=20, temperature=0.0)

    await provider_that_answers(200, sent=sent).complete_chat(request, "upstream-model")

    body = json.loads(sent[0].content)
    assert (body["max_tokens"], body["temperature"]) == (20, 0.0)


async def test_a_reply_is_read_into_the_content_the_finish_reason_and_the_tokens() -> (
    None
):
    reply = reply_with_choice(finish_reason="length")

    result = await provider_that_answers(200, reply).complete_chat(REQUEST, "upstream")

    assert result == ChatResult(
        content=PROVIDER_REPLY,
        finish_reason="length",
        usage=TokenUsage(input_tokens=7, output_tokens=3),
    )


@pytest.mark.parametrize("finish_reason", ["length", "content_filter"])
async def test_a_cut_off_reply_with_no_text_is_read_as_empty_text(
    finish_reason: str,
) -> None:
    # What a reasoning model sends when it uses all of `max_tokens` before it writes.
    reply = reply_with_choice(message={"content": None}, finish_reason=finish_reason)

    result = await provider_that_answers(200, reply).complete_chat(REQUEST, "upstream")

    assert (result.content, result.finish_reason) == ("", finish_reason)
    assert result.usage == TokenUsage(input_tokens=7, output_tokens=3)


@pytest.mark.parametrize(
    ("status", "error_kind"),
    [
        (429, ProviderRateLimitedError),
        (400, ProviderRejectedRequestError),
        (413, ProviderRejectedRequestError),
        (422, ProviderRejectedRequestError),
        (401, ProviderFailedError),
        (403, ProviderFailedError),
        (404, ProviderFailedError),
        (500, ProviderFailedError),
        (503, ProviderFailedError),
        (302, ProviderFailedError),
        (402, ProviderFailedError),
    ],
)
async def test_each_status_a_provider_refuses_with_raises_its_error_without_the_reply(
    status: int, error_kind: type[GatewayError]
) -> None:
    provider = provider_that_answers(status, {"error": {"message": PROVIDER_REPLY}})

    with pytest.raises(error_kind) as raised:
        await provider.complete_chat(REQUEST, "upstream-model")

    assert type(raised.value) is error_kind
    assert PROVIDER_REPLY not in raised.value.message
    assert PROVIDER_KEY not in raised.value.message


@pytest.mark.parametrize(
    ("failure", "error_kind"),
    [
        (httpx.ReadTimeout, ProviderTimeoutError),
        (httpx.ConnectTimeout, ProviderTimeoutError),
        (httpx.ConnectError, ProviderFailedError),
        (httpx.RemoteProtocolError, ProviderFailedError),
    ],
)
async def test_a_call_that_times_out_or_fails_to_connect_raises_its_error(
    failure: type[httpx.TransportError], error_kind: type[GatewayError]
) -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise failure("the made-up transport was told to fail", request=request)

    with pytest.raises(error_kind) as raised:
        await provider_that(fail).complete_chat(REQUEST, "upstream-model")

    assert type(raised.value) is error_kind


def reply_with_choice(**fields: object) -> dict[str, object]:
    choice = {"message": {"content": PROVIDER_REPLY}, "finish_reason": "stop"}
    return readable_reply(choices=[choice | fields])


def reply_with_usage(**fields: object) -> dict[str, object]:
    return readable_reply(usage={"prompt_tokens": 7, "completion_tokens": 3} | fields)


@pytest.mark.parametrize(
    "body",
    [
        b"not json",
        b"\xff\xfe",
        [readable_reply()],
        {"usage": {"prompt_tokens": 7, "completion_tokens": 3}},
        readable_reply(choices=[]),
        readable_reply(choices="stop"),
        reply_with_choice(message={"content": None}),
        reply_with_choice(message={"content": 7}, finish_reason="length"),
        reply_with_choice(message={"content": ["text"]}),
        reply_with_choice(message=None),
        reply_with_choice(finish_reason="tool_calls"),
        reply_with_choice(finish_reason=None),
        {"choices": readable_reply()["choices"]},
        readable_reply(usage=None),
        reply_with_usage(prompt_tokens=-1),
        reply_with_usage(completion_tokens=2.5),
        reply_with_usage(completion_tokens="3"),
        reply_with_usage(prompt_tokens=True),
    ],
)
async def test_a_reply_the_adapter_cannot_read_raises_provider_failed(
    body: object,
) -> None:
    with pytest.raises(ProviderFailedError) as raised:
        await provider_that_answers(200, body).complete_chat(REQUEST, "upstream-model")

    assert PROVIDER_REPLY not in raised.value.message


def test_the_printed_form_of_the_adapter_does_not_hold_the_provider_key() -> None:
    assert PROVIDER_KEY not in repr(provider_that_answers(200))


@pytest.mark.parametrize("status", [200, 401, 500])
async def test_through_the_app_no_key_crosses_to_the_other_side(
    status: int, caplog: pytest.LogCaptureFixture
) -> None:
    sent: list[httpx.Request] = []
    told_the_key = {"error": {"message": f"The key {PROVIDER_KEY} was sent."}}
    provider = provider_that_answers(
        status, None if status == 200 else told_the_key, sent=sent
    )
    parts = dataclasses.replace(
        MadeUpGateway().parts, providers={"made-up-provider": provider}
    )
    transport = httpx.ASGITransport(app=create_app(parts))

    with caplog.at_level(logging.DEBUG):
        async with httpx.AsyncClient(transport=transport, base_url="http://g") as client:
            response = await client.post(
                "/v1/chat/completions",
                content=chat_body(),
                headers={"Authorization": f"Bearer {KNOWN_KEY}"},
            )

    assert response.status_code == (200 if status == 200 else 502)
    assert PROVIDER_KEY not in response.text
    assert PROVIDER_KEY not in str(response.headers)
    assert PROVIDER_KEY not in caplog.text
    assert len(sent) == 1
    assert KNOWN_KEY not in str(sent[0].headers.raw)
    assert KNOWN_KEY.encode() not in sent[0].content
