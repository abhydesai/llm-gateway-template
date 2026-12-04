"""The HTTP app: the chat endpoint, the health endpoint and the error bodies."""

import json
import logging
import uuid
from collections.abc import Mapping
from datetime import datetime

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from llm_gateway.gateway_errors import (
    GatewayError,
    ProviderFailedError,
    ProviderRateLimitedError,
    ProviderRejectedRequestError,
    ProviderTimeoutError,
)
from llm_gateway.gateway_types import CacheControl, ChatAnswer
from llm_gateway.handle_chat_request import handle_chat_request
from llm_gateway.swap_points import GatewayParts

logger = logging.getLogger(__name__)

# What a caller is told for each provider error. The message a provider adapter gave
# its error is not sent, because it may hold the provider's reply.
MESSAGE_OF_A_PROVIDER_ERROR: dict[type[GatewayError], str] = {
    ProviderRejectedRequestError: "The provider refused the request as invalid.",
    ProviderRateLimitedError: "The provider's rate limit was reached.",
    ProviderTimeoutError: "The provider timed out.",
    ProviderFailedError: "The provider failed.",
}


def create_app(parts: GatewayParts) -> FastAPI:
    """Build the app that serves the gateway's two endpoints over the given parts."""
    # The endpoints read the raw request, so the generated API pages would describe
    # nothing. Turning the schema off also keeps the app to the two endpoints below.
    app = FastAPI(openapi_url=None)

    @app.get("/healthz")
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/v1/chat/completions")
    async def chat_completions(request: Request) -> JSONResponse:
        # Not handled: a limit on the size of the body. The whole body is read before
        # the key is checked, so the server or proxy in front sets the limit.
        raw_body = await request.body()
        try:
            answer = await handle_chat_request(
                parts,
                _bearer_key(request.headers.getlist("Authorization")),
                raw_body,
                _cache_control(request.headers.getlist("Cache-Control")),
            )
        except GatewayError as error:
            return _error_response(error)
        except Exception:
            # An error that is not one of the gateway's own is answered as a failed
            # provider, with a fixed message, so nothing the error carries reaches the
            # caller. The handler has already written its usage record.
            logger.exception(
                "A chat request ended in an error the gateway does not know."
            )
            return _error_response(ProviderFailedError("The provider failed."))
        return JSONResponse(
            _chat_completion(answer, raw_body, parts.clock.utc_now()),
            headers={"X-Gateway-Cache": "hit" if answer.from_cache else "miss"},
        )

    # A path or a method the app does not serve never reaches an endpoint, so the app
    # answers it here in the same shape as every other error.
    @app.exception_handler(404)
    async def not_found(request: Request, error: Exception) -> JSONResponse:
        return _error_body(404, "not_found", "The gateway does not serve this path.")

    @app.exception_handler(405)
    async def method_not_allowed(request: Request, error: Exception) -> JSONResponse:
        # The router's error carries the `Allow` header that HTTP asks for on a 405.
        return _error_body(
            405,
            "method_not_allowed",
            "The path does not take this method.",
            headers=getattr(error, "headers", None),
        )

    return app


def _bearer_key(authorization_headers: list[str]) -> str | None:
    """Return the key of the one `Authorization: Bearer <key>` header, or None."""
    if len(authorization_headers) != 1:
        return None
    words = authorization_headers[0].split()
    if len(words) == 2 and words[0].lower() == "bearer":
        return words[1]
    return None


def _cache_control(cache_control_headers: list[str]) -> CacheControl:
    """Read `no-store` and `no-cache` from the headers. Other directives are ignored."""
    # Not handled: a comma inside a quoted value, which is read as the end of a
    # directive.
    directives = {
        directive.strip().lower()
        for header in cache_control_headers
        for directive in header.split(",")
    }
    if "no-store" in directives:
        return "no-store"
    if "no-cache" in directives:
        return "no-cache"
    return "use"


def _error_response(error: GatewayError) -> JSONResponse:
    message = next(
        (
            message
            for kind, message in MESSAGE_OF_A_PROVIDER_ERROR.items()
            if isinstance(error, kind)
        ),
        error.message,
    )
    return _error_body(error.status, error.code, message)


def _error_body(
    status: int, code: str, message: str, headers: Mapping[str, str] | None = None
) -> JSONResponse:
    body = {"error": {"code": code, "message": message}}
    return JSONResponse(body, status_code=status, headers=headers)


def _chat_completion(
    answer: ChatAnswer, raw_body: bytes, created: datetime
) -> dict[str, object]:
    """Write the answer as an OpenAI `chat.completion` object."""
    result = answer.result
    return {
        "id": f"chatcmpl-{uuid.uuid4().hex}",
        "object": "chat.completion",
        "created": int(created.timestamp()),
        # The name the caller sent, not the provider's model. The handler answered, so
        # the body is a JSON object with a model.
        "model": json.loads(raw_body)["model"],
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": result.content},
                "finish_reason": result.finish_reason,
            }
        ],
        "usage": {
            "prompt_tokens": result.usage.input_tokens,
            "completion_tokens": result.usage.output_tokens,
            "total_tokens": result.usage.input_tokens + result.usage.output_tokens,
        },
    }
