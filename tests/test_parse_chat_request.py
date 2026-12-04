"""Tests for the body check: the bodies it accepts, and the field a refusal names."""

import json

import pytest

from llm_gateway.gateway_errors import InvalidRequestError
from llm_gateway.gateway_types import ChatMessage, ChatRequest
from llm_gateway.parse_chat_request import parse_chat_request

USER_MESSAGE = {"role": "user", "content": "hello"}


def test_a_body_with_every_supported_field_becomes_a_chat_request() -> None:
    raw_body = json.dumps(
        {
            "model": "default",
            "messages": [{"role": "system", "content": "be brief"}, USER_MESSAGE],
            "max_tokens": 50,
            "temperature": 0,
            "stream": False,
        }
    ).encode()

    assert parse_chat_request(raw_body) == ChatRequest(
        model="default",
        messages=(ChatMessage("system", "be brief"), ChatMessage("user", "hello")),
        max_tokens=50,
        temperature=0.0,
    )


def test_the_optional_fields_can_be_left_out() -> None:
    raw_body = json.dumps({"model": "default", "messages": [USER_MESSAGE]}).encode()

    request = parse_chat_request(raw_body)

    assert (request.max_tokens, request.temperature) == (None, None)


@pytest.mark.parametrize(
    ("changed_fields", "named_field"),
    [
        ({"model": 7}, "model"),
        ({"model": ""}, "model"),
        ({"messages": []}, "messages"),
        ({"messages": "hello"}, "messages"),
        ({"messages": [{"role": "tool", "content": "hello"}]}, "messages"),
        ({"messages": [{"role": "user", "content": [{"type": "text"}]}]}, "messages"),
        ({"messages": [USER_MESSAGE | {"name": "someone"}]}, "messages"),
        ({"max_tokens": 0}, "max_tokens"),
        ({"max_tokens": 1.5}, "max_tokens"),
        ({"max_tokens": True}, "max_tokens"),
        ({"temperature": "warm"}, "temperature"),
        ({"stream": 1}, "stream"),
        ({"response_format": {"type": "json_object"}}, "response_format"),
    ],
)
def test_a_field_the_gateway_does_not_support_is_refused_with_the_field_named(
    changed_fields: dict[str, object], named_field: str
) -> None:
    body = {"model": "default", "messages": [USER_MESSAGE]} | changed_fields

    with pytest.raises(InvalidRequestError) as refused:
        parse_chat_request(json.dumps(body).encode())

    assert f"`{named_field}`" in refused.value.message


@pytest.mark.parametrize("missing_field", ["model", "messages"])
def test_a_body_without_a_required_field_is_refused_with_the_field_named(
    missing_field: str,
) -> None:
    body = {"model": "default", "messages": [USER_MESSAGE]}
    del body[missing_field]

    with pytest.raises(InvalidRequestError) as refused:
        parse_chat_request(json.dumps(body).encode())

    assert f"`{missing_field}`" in refused.value.message


@pytest.mark.parametrize("raw_body", [b"not json", b"\xff\xfe", b"[1, 2]", b'"text"'])
def test_a_body_that_is_not_a_json_object_is_refused(raw_body: bytes) -> None:
    with pytest.raises(InvalidRequestError):
        parse_chat_request(raw_body)


@pytest.mark.parametrize("temperature", ["1e400", "-1e400", "1" + "0" * 400])
def test_a_temperature_too_large_to_be_a_number_is_refused_with_the_field_named(
    temperature: str,
) -> None:
    raw_body = b'{"model": "default", "messages": [%s], "temperature": %s}' % (
        json.dumps(USER_MESSAGE).encode(),
        temperature.encode(),
    )

    with pytest.raises(InvalidRequestError) as refused:
        parse_chat_request(raw_body)

    assert "`temperature`" in refused.value.message


@pytest.mark.parametrize("constant", ["NaN", "Infinity", "-Infinity"])
def test_a_body_with_a_constant_that_is_not_json_is_refused(constant: str) -> None:
    raw_body = b'{"model": "default", "messages": [%s], "temperature": %s}' % (
        json.dumps(USER_MESSAGE).encode(),
        constant.encode(),
    )

    with pytest.raises(InvalidRequestError):
        parse_chat_request(raw_body)
