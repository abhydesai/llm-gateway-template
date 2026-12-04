"""Checks the body of a chat request and turns it into a ChatRequest."""

import json
import math
from typing import Any

from llm_gateway.gateway_errors import InvalidRequestError
from llm_gateway.gateway_types import ChatMessage, ChatRequest

SUPPORTED_FIELDS = {"model", "messages", "max_tokens", "temperature", "stream"}
ROLES = ("system", "user", "assistant")


def parse_chat_request(raw_body: bytes) -> ChatRequest:
    """Return the request in `raw_body`, or raise InvalidRequestError naming the field."""
    try:
        body = json.loads(raw_body, parse_constant=_refuse_constant)
    except ValueError:
        raise InvalidRequestError("The body is not valid JSON.") from None
    if not isinstance(body, dict):
        raise InvalidRequestError("The body must be a JSON object.")
    for name in sorted(body.keys() - SUPPORTED_FIELDS):
        raise InvalidRequestError(f"The field `{name}` is not supported.")
    if body.get("stream", False) is not False:
        raise InvalidRequestError(
            "The field `stream` must be false or left out. Streaming is not supported."
        )
    return ChatRequest(
        model=_read_model(body.get("model")),
        messages=_read_messages(body.get("messages")),
        max_tokens=_read_max_tokens(body.get("max_tokens")),
        temperature=_read_temperature(body.get("temperature")),
    )


def _refuse_constant(constant: str) -> None:
    """Refuse NaN and Infinity, which Python reads and JSON does not have."""
    raise ValueError(constant)


def _read_model(model: Any) -> str:
    if not isinstance(model, str) or not model:
        raise InvalidRequestError("The field `model` must be a model name.")
    return model


def _read_messages(messages: Any) -> tuple[ChatMessage, ...]:
    if not isinstance(messages, list) or not messages:
        raise InvalidRequestError("The field `messages` must hold at least one message.")
    return tuple(_read_message(message) for message in messages)


def _read_message(message: Any) -> ChatMessage:
    if (
        not isinstance(message, dict)
        or message.keys() != {"role", "content"}
        or message["role"] not in ROLES
        or not isinstance(message["content"], str)
    ):
        raise InvalidRequestError(
            "Each entry of the field `messages` must have only a `role` of system, "
            "user or assistant, and a text `content`."
        )
    return ChatMessage(role=message["role"], content=message["content"])


def _read_max_tokens(max_tokens: Any) -> int | None:
    if max_tokens is None:
        return None
    # A JSON true is an int in Python, so it is refused by name.
    if not isinstance(max_tokens, int) or isinstance(max_tokens, bool) or max_tokens < 1:
        raise InvalidRequestError(
            "The field `max_tokens` must be a whole number, 1 or more."
        )
    return max_tokens


def _read_temperature(temperature: Any) -> float | None:
    if temperature is None:
        return None
    refusal = InvalidRequestError("The field `temperature` must be a number.")
    if not isinstance(temperature, (int, float)) or isinstance(temperature, bool):
        raise refusal
    try:
        number = float(temperature)
    except OverflowError:
        raise refusal from None
    # A number such as 1e400 is read as infinity, which a provider cannot be sent.
    if not math.isfinite(number):
        raise refusal
    return number
