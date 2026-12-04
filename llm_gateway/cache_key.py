"""Works out the cache key of a chat request."""

import hashlib
import json

from llm_gateway.gateway_types import ChatRequest, Target


def cache_key(caller_name: str, target: Target, request: ChatRequest) -> str:
    """Hash the caller, the route's first target and the request into one key."""
    keyed = {
        "caller": caller_name,
        "model": request.model,
        "provider": target.provider_name,
        "upstream_model": target.upstream_model,
        "messages": [[message.role, message.content] for message in request.messages],
        "max_tokens": request.max_tokens,
        "temperature": request.temperature,
    }
    return hashlib.sha256(json.dumps(keyed, sort_keys=True).encode()).hexdigest()
