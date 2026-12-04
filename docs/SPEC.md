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

The checks, the hooks and the CI workflow are set up. The types, the errors, the swap
points, the loading of the settings file, the token bucket rate limiter and the
in-memory cache are built. The request handler takes every step of the path below: it
finds the caller, checks the body, applies the rate limit, looks up the route, uses the
cache, calls the targets in order until one answers and writes the usage record. The app
that serves the handler over HTTP is built, with both endpoints and the error bodies,
and so is the provider adapter for the OpenAI chat format. The caller directory, the
usage recorder, the clock and the wiring that builds the app from a settings file are
built. The command that starts the server and the example settings file are not written
yet. This file describes the app as designed. Update this section in the change that
builds a part.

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
| Redaction and content rules | Before and after the provider call in the request handler |
| Metrics and tracing | Middleware where the app is created |
| Settings reloaded without a restart | Where the settings are loaded at startup |
| A container, TLS and deployment | Outside the package, around the command that starts the server |

## Areas

- Gateway: the request path in detail. `docs/spec/gateway.md`.
