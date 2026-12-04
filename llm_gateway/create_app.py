"""The HTTP app: the chat endpoint, the health endpoint and the error bodies."""

import json
import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from llm_gateway.gateway_errors import GatewayError, ProviderFailedError
from llm_gateway.gateway_types import CacheControl, ChatAnswer
from llm_gateway.handle_chat_request import handle_chat_request
from llm_gateway.swap_points import GatewayParts

logger = logging.getLogger(__name__)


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
        raw_body = await request.body()
        try:
            answer = await handle_chat_request(
                parts,
                _bearer_key(request.headers.get("Authorization")),
                raw_body,
                _cache_control(request.headers.get("Cache-Control")),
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
            _chat_completion(answer, raw_body),
            headers={"X-Gateway-Cache": "hit" if answer.from_cache else "miss"},
        )

    return app


def _bearer_key(authorization: str | None) -> str | None:
    """Return the key of an `Authorization: Bearer <key>` header, or None."""
    words = (authorization or "").split()
    if len(words) == 2 and words[0].lower() == "bearer":
        return words[1]
    return None


def _cache_control(header: str | None) -> CacheControl:
    """Read `no-store` and `no-cache` from the header. Any other directive is ignored."""
    directives = {directive.strip().lower() for directive in (header or "").split(",")}
    if "no-store" in directives:
        return "no-store"
    if "no-cache" in directives:
        return "no-cache"
    return "use"


def _error_response(error: GatewayError) -> JSONResponse:
    body = {"error": {"code": error.code, "message": error.message}}
    return JSONResponse(body, status_code=error.status)


def _chat_completion(answer: ChatAnswer, raw_body: bytes) -> dict[str, object]:
    """Write the answer as an OpenAI `chat.completion` object."""
    result = answer.result
    return {
        "id": f"chatcmpl-{uuid.uuid4().hex}",
        "object": "chat.completion",
        # The wall clock, because `created` is a date. The gateway's own clock is
        # monotonic and only measures time passed.
        "created": int(time.time()),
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
