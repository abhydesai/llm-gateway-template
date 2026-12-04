"""The provider adapter for any server that speaks the OpenAI chat format."""

from dataclasses import dataclass, field

import httpx

from llm_gateway.gateway_errors import (
    ProviderFailedError,
    ProviderRateLimitedError,
    ProviderRejectedRequestError,
    ProviderTimeoutError,
)
from llm_gateway.gateway_types import ChatRequest, ChatResult, TokenUsage

# The request itself is at fault, so the next target would refuse it too.
STATUSES_OF_AN_INVALID_REQUEST = (400, 413, 422)
FINISH_REASONS = ("stop", "length", "content_filter")
FINISH_REASONS_OF_A_CUT_OFF_REPLY = ("length", "content_filter")


@dataclass(frozen=True)
class OpenAiChatProvider:
    """Sends a chat request to one provider's `/chat/completions` and reads the reply.

    The request handler sets the time limit of a call, so the adapter sets none of its
    own. Not handled: retries of the same provider. One call is one request.
    """

    base_url: str
    api_key: str = field(repr=False)
    http_client: httpx.AsyncClient

    async def complete_chat(
        self, request: ChatRequest, upstream_model: str
    ) -> ChatResult:
        """Return the provider's answer, or raise one of the provider errors."""
        # No error below carries the provider's reply or the httpx error, so neither
        # the reply nor the key in the request's header can reach a caller or a log.
        try:
            response = await self.http_client.post(
                f"{self.base_url.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json=_request_body(request, upstream_model),
            )
        except httpx.TimeoutException:
            raise ProviderTimeoutError("The provider timed out.") from None
        except httpx.HTTPError:
            raise ProviderFailedError("The call to the provider failed.") from None
        if response.status_code == 429:
            raise ProviderRateLimitedError("The provider answered 429.")
        if response.status_code in STATUSES_OF_AN_INVALID_REQUEST:
            raise ProviderRejectedRequestError(
                f"The provider answered {response.status_code}."
            )
        if not response.is_success:
            raise ProviderFailedError(f"The provider answered {response.status_code}.")
        return _read_reply(response)


def _request_body(request: ChatRequest, upstream_model: str) -> dict[str, object]:
    body: dict[str, object] = {
        "model": upstream_model,
        "messages": [
            {"role": message.role, "content": message.content}
            for message in request.messages
        ],
    }
    if request.max_tokens is not None:
        body["max_tokens"] = request.max_tokens
    if request.temperature is not None:
        body["temperature"] = request.temperature
    return body


def _read_reply(response: httpx.Response) -> ChatResult:
    """Read the first choice and the token counts, or raise ProviderFailedError."""
    try:
        reply = response.json()
        choice = reply["choices"][0]
        content = choice["message"]["content"]
        finish_reason = choice["finish_reason"]
        input_tokens = reply["usage"]["prompt_tokens"]
        output_tokens = reply["usage"]["completion_tokens"]
    except (ValueError, LookupError, TypeError):
        raise _unreadable() from None
    # A reply with a part missing or of the wrong kind is refused, not filled in, so
    # every answer the gateway returns has real token counts in its usage record.
    # The one exception: a reply that was cut off can have no text, for example from a
    # reasoning model that used all of `max_tokens` before it wrote any. It is an
    # answer, with tokens used, so it is read as empty text.
    if content is None and finish_reason in FINISH_REASONS_OF_A_CUT_OFF_REPLY:
        content = ""
    if not isinstance(content, str) or finish_reason not in FINISH_REASONS:
        raise _unreadable()
    if not _is_a_count(input_tokens) or not _is_a_count(output_tokens):
        raise _unreadable()
    return ChatResult(
        content=content,
        finish_reason=finish_reason,
        usage=TokenUsage(input_tokens=input_tokens, output_tokens=output_tokens),
    )


def _unreadable() -> ProviderFailedError:
    return ProviderFailedError("The provider's reply could not be read.")


def _is_a_count(value: object) -> bool:
    # `type` and not `isinstance`, because True and False are instances of int.
    return type(value) is int and value >= 0
