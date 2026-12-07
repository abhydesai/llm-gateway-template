# Spec

How the whole app works. Update it in the same change that alters how the app works.

## Keeping this file short

This file stays an overview that can be read in one sitting. When a section grows past
about a page, move its detail to `docs/spec/<area>.md` and leave here a short summary with
a link to that file. A reader starts here and opens only the area files the task needs.

## What the app does

`llm-gateway-template` is a small HTTP service that a team's applications call instead of
calling model providers directly. An application sends a chat request in the OpenAI chat
format with its own gateway key. The gateway checks the key, applies a rate limit, picks a
provider, and returns the answer in the same format. It writes one usage record for every
call with a known key.

The project is a template. Someone starts from it and changes it for their own use, so it
builds little, puts each part that differs between uses behind a swap point, and lists
what it leaves out and where each would attach.

## What is built

Everything this file describes is built. The README gives the command that starts the
server, and `gateway.example.toml` and `.env.example` are the example settings. Update
this section in the change that builds a part.

## How it works

![The path of one request through the gateway](images/architecture.svg)

One request to `POST /v1/chat/completions` takes this path:

1. Callers. The gateway key in the `Authorization` header is looked up. An unknown key
   is refused, and nothing further runs.
2. The body is checked. A field the gateway does not support, or `stream: true`, is
   refused with the field named.
3. Rate limit. Each caller has a token bucket that counts requests. A caller over its
   limit is refused, and the request reaches neither the cache nor a provider.
4. Route. The model name in the request is looked up in the route table, which gives an
   ordered list of targets. A target is a provider and that provider's model.
5. Cache. If the route has the cache turned on, the request is looked up in the cache. A
   hit is returned without calling a provider. A request can skip the cache with a
   `Cache-Control` header.
6. Providers. The first target is called. If the provider fails, or does not answer
   within the route's time limit, the next target gets one attempt, and so on to the end
   of the list. A request the provider refuses as
   invalid is not sent to the next target.
7. An answer from the first target is stored in the cache, if the route has the cache
   turned on and the request did not send `Cache-Control: no-store`.
8. Usage. One record is written with the caller, the model, the provider, the token
   counts and how the call ended.

`GET /healthz` answers 200 without a key, so someone running the gateway can see that it
started. It takes none of the steps above.

The types, the swap points, the settings file, the errors and the rules are in
`docs/spec/gateway.md`.

## Features

| Feature | Kind |
|---|---|
| `POST /v1/chat/completions` in the OpenAI chat format, text messages, not streamed | Core |
| A gateway key per calling application | Core |
| A route table from the model name a caller sends to an ordered list of targets | Core |
| One provider adapter for any server that speaks the OpenAI chat format, with a base URL that can be set | Core |
| A usage record for every call with a known key, written as one JSON log line | Core |
| One error shape, with provider errors mapped to fixed statuses | Core |
| Fallback to the next target when a provider fails | Extra |
| A rate limit per caller | Extra |
| A response cache with a time to live, turned on per route | Extra |
| `GET /healthz`, which answers 200 without a key | Extra |

## Not built, and where each attaches

| Feature | Where it attaches |
|---|---|
| Streaming | A second method on `Provider`, and a branch in the endpoint where `stream: true` is refused today |
| A provider with another wire format, such as Anthropic's | A new class that implements `Provider`, named in the wiring function |
| Tool calls, images, structured output and other request fields | Fields on `ChatRequest` and `ChatMessage`, and the translation in the provider adapter |
| Embeddings and other endpoints | A new endpoint and a new method on `Provider` |
| Retries of the same target | Inside the provider adapter |
| A circuit breaker that skips a failing provider | In the fallback loop, before a target is called |
| Limits in tokens per minute, and spending budgets | A second implementation of `RateLimiter`, fed by the usage records |
| Cost in money | A price table applied to a usage record when it is written |
| A usage store that can be queried | A new implementation of `UsageRecorder`. If its write is slow, `record` returns at once and the write finishes in the background |
| A cache or a rate limit shared by several copies of the gateway | New implementations of `ResponseCache` and `RateLimiter` over a shared store. If the cache's write is slow, `put` returns at once and the write finishes in the background |
| A cache that matches similar prompts | A new implementation of `ResponseCache` |
| Key creation and rotation, single sign-on | A new implementation of `CallerDirectory` |
| Which models a caller may use | A field on `Caller`, checked after the route is found |
| A limit on requests with a wrong key, and a log of them | Where the request handler refuses an unknown key, before the body is read |
| Redaction and content rules | Before and after the provider call in the request handler |
| Metrics and tracing | Middleware where the app is created |
| Settings reloaded without a restart | Where the settings are loaded at startup |
| A container, TLS and deployment | Outside the package, around the command that starts the server |

## At scale: what breaks first, and where the fix attaches

The gateway runs as one process. It holds the rate limit's buckets and the cache in that
process's memory, and it reads the callers, routes and providers once, at startup. Each
row below is a break that comes with growth, in the order it comes, and the fix in this
design.

| What breaks | What grows | The sign | The fix | Where it attaches |
|---|---|---|---|---|
| A caller's rate limit is multiplied by the number of copies | A second copy of the gateway, or a second Uvicorn worker | A caller gets up to `burst` requests at once from each copy before a 429 `rate_limited`, and the usage records show more requests per second than `per_second` | One bucket per caller in a store every copy shares, updated in one step | A new implementation of `RateLimiter`. The request handler has no rule for a limiter that fails, as it has for the cache, so the new one decides what a request gets when its store is down |
| The cache splits by copy, and one copy's cache has no limit on its size | Copies, then the number of different requests in one time to live | The share of `X-Gateway-Cache: hit` falls as copies are added, and the same request reaches a provider once per copy. Memory grows with the entries held | A cache store every copy shares, with a limit on its size | A new implementation of `ResponseCache`. A failing cache is already logged and counts as a miss |
| A failing first target holds every request for the route's time limit | Requests per second on a route while its first target is down or slow | Every request waits `timeout_seconds` before the next target, and every usage record shows a `targets_tried` of 2 or more | A circuit breaker that skips a target that keeps failing. With several copies, each learns of the failure on its own unless the breaker's state is shared | The fallback loop in `handle_chat_request`, before a target is called |
| A provider's quota is reached while every caller is within its own limit | Callers, and the tokens in each request. The limit counts requests, the same for every caller | The first target answers 429, `targets_tried` rises, then callers get 429 `provider_rate_limited` | Limits in tokens per minute, and spending budgets, set so the callers' sum fits the provider's quota | A second implementation of `RateLimiter`, fed by the usage records, so it needs the store in the next row. `allow` runs before a request's tokens are known, so it can act only on past usage |
| Usage can no longer be read as a whole | Copies, and requests per second | A question about one caller's usage means joining the log lines of every copy | A usage store that can be queried | A new implementation of `UsageRecorder`. If its write is slow, `record` returns at once and the write finishes in the background |
| Provider calls wait for a connection | Calls open at once in one copy: requests per second times the time an answer takes | 504 `provider_timeout` at peak from a provider that answers quickly when called. The wait for a connection counts inside the route's time limit | Set the HTTP client's connection limit to the calls a copy is expected to hold open. httpx's default is 100 | `open_http_client` in `gateway_wiring.py` |
| Adding or changing a caller means restarting every copy, and each key is compared with every caller's key | Callers, key rotations and copies | A new or rotated key gets 401 `invalid_api_key` on any copy not yet restarted. A restart also empties that copy's cache | A caller directory that stores hashed keys, finds a key by its hash, and creates and rotates keys while running | A new implementation of `CallerDirectory` |
| Requests with a wrong key are not limited | Traffic from outside, once the gateway is reachable over a network | Uvicorn's access log shows many 401 answers that have no usage records | A limit on requests with a wrong key, and a log of them | Where the request handler refuses an unknown key, before the body is read |
| A change to a route or a provider means restarting every copy | Routes, providers and copies | A new model name gets 404 `model_not_found` on a copy that still has the old route table | Settings reloaded without a restart | Where the settings are loaded at startup, `load_gateway_config` |

The first two rows arrive together, with the second copy, at any load. The rows that
change the request handler itself are the circuit breaker and the limit on wrong keys;
the others are a new implementation of an existing swap point or a setting.

## Areas

- Gateway: the request path in detail. `docs/spec/gateway.md`.
