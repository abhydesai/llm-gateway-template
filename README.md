# LLM gateway template

A small LLM gateway to start from: one HTTP endpoint that a team's applications call
instead of calling model providers directly.

It is a template, not a finished product. It builds the least that makes a gateway work,
puts each part that differs between uses behind a swap point, and lists what it leaves out
and where each would attach.

## What it does

- **One endpoint for every application.** Applications send chat requests in the OpenAI
  chat format to the gateway, so an OpenAI client library works by changing its base URL.
- **A key per application.** Each calling application has its own gateway key. The
  providers' keys stay in the gateway.
- **Routes.** The model name an application sends is a route name. The settings file maps
  each route to an ordered list of providers and models, so a model is changed in one
  place.
- **Fallback.** When a provider fails or does not answer in time, the next one on the
  route's list is tried.
- **Rate limit.** Each application is held to a number of requests per second.
- **Cache.** A route can cache answers for a set time, so a repeated request is answered
  without calling a provider.
- **Usage records.** Every call writes one record: the application, the model, the
  provider, the token counts and how the call ended.

It does not stream, and it speaks only the OpenAI chat format to providers. The full list
of what is left out is in the
["Not built" table of `docs/SPEC.md`](docs/SPEC.md#not-built-and-where-each-attaches).

## How it works

![The path of one request through the gateway](docs/images/architecture.svg)

A request passes each step in order. The steps are described in `docs/SPEC.md`.

## Make it your own

1. Create a new repo from this one, under your gateway's own name.
2. Open a coding agent in the repo and say what the gateway is for.

The agent then follows `docs/agents/START.md`. It takes these steps, which you can also
take by hand:

1. It asks about the use: the providers and models, the applications that will call
   the gateway, how many copies will run, and what you need to know about usage.
2. It runs the gateway as it is, with one request through one of your providers.
3. It compares your answers with what is built, and lists which parts your use needs
   replaced or added. You agree the list before any code changes. For many uses the
   list is empty and only the settings change.
4. It makes the repo yours: the name, the README, the spec's overview, the changelog
   and your own `gateway.toml`.
5. It plans the first piece of work, if there is one.

## Start the gateway

The gateway needs Python 3.12 or later and [uv](https://docs.astral.sh/uv/).

1. Copy the two example files:

   ```sh
   cp gateway.example.toml gateway.toml
   cp .env.example .env
   ```

2. In `gateway.toml`, set the provider and replace each `upstream_model` with a model
   id of that provider. A provider is any server that speaks the OpenAI chat format.
3. In `.env`, set the provider's key, and make up a gateway key for the calling
   application. `.env` is git-ignored.
4. Start the server:

   ```sh
   uv run --env-file .env uvicorn \
     llm_gateway.gateway_wiring:create_app_from_environment --factory
   ```

The server listens on `http://127.0.0.1:8000`. `GET /healthz` answers 200 when it has
started. A settings file the gateway cannot use stops the start, with the entry named.

The server speaks plain HTTP. Put TLS in front of it before it is reachable from another
machine, because a gateway key is sent with every request.

## Send a request

A request is in the OpenAI chat format, with the gateway key in the `Authorization`
header. `model` is the name of a route in `gateway.toml`.

```sh
curl http://127.0.0.1:8000/v1/chat/completions \
  -H "Authorization: Bearer <the gateway key>" \
  -H "Content-Type: application/json" \
  -d '{"model": "default", "messages": [{"role": "user", "content": "Hello"}]}'
```

The answer is in the same format. An application that uses an OpenAI client library
can point its base URL at `http://127.0.0.1:8000/v1` and use the gateway key as its API
key. Each chat request with a known key writes one usage record, as a JSON line on
standard output.

The gateway does not stream, and it refuses a request field it does not support with
the field named. `docs/spec/gateway.md` lists the fields, the headers and the errors.

## Swap points

A swap point is a part with one built implementation that someone starting from the
template is likely to replace. Each is a protocol in `llm_gateway/swap_points.py`. To
swap one, write a class with the protocol's methods and name it in `build_gateway_parts`
in `llm_gateway/gateway_wiring.py`, the one function that builds every part.

| Protocol | What is built | File of the built implementation |
|---|---|---|
| `Provider` | One adapter for the OpenAI chat format | `llm_gateway/openai_chat_provider.py` |
| `CallerDirectory` | Gateway keys read from the environment at startup | `llm_gateway/environment_key_caller_directory.py` |
| `RateLimiter` | A token bucket per caller, in memory | `llm_gateway/token_bucket_rate_limiter.py` |
| `ResponseCache` | A dictionary with a time to live, in memory | `llm_gateway/in_memory_response_cache.py` |
| `UsageRecorder` | One JSON log line per record | `llm_gateway/json_log_usage_recorder.py` |
| `Clock` | The machine's clocks | `llm_gateway/system_clock.py` |

What the template leaves out, such as streaming and a provider with another wire
format, is listed with where each would attach in the
["Not built" table of `docs/SPEC.md`](docs/SPEC.md#not-built-and-where-each-attaches).

## At scale

The gateway runs as one process and keeps the rate limit and the cache in its memory, so
the first break comes with a second copy, at any load: each copy gives a caller its own
rate limit, and each keeps its own cache. The breaks that follow, as callers, requests
and copies grow, are listed in order with their fix and where it attaches in
["At scale" in `docs/SPEC.md`](docs/SPEC.md#at-scale-what-breaks-first-and-where-the-fix-attaches).

## Change the template

`npm run check` runs the formatter check, the linter, the type checker, the secrets
scan and the tests. It needs Node.js and
[gitleaks](https://github.com/gitleaks/gitleaks) as well as uv. `AGENTS.md` says how to
work in the repo.

## Files

| File | What it holds |
|---|---|
| `gateway.example.toml` | The example settings file |
| `.env.example` | The names of the keys the gateway reads from the environment |
| `AGENTS.md` | How to work in this repo |
| `docs/agents/START.md` | The steps an agent follows once to make the gateway your own |
| `docs/SPEC.md` | How the gateway works, what is built and what is not |
| `docs/spec/gateway.md` | The request path in detail: types, swap points, settings, errors, rules |
| `docs/DECISIONS.md` | What was chosen and what was turned down |
| `docs/TECH_STACK.md` | The main technology choices |
| `CHANGELOG.md` | What changed in each version |
| `LICENSE` | The MIT license |
