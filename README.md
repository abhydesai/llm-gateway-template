# LLM gateway template

A small LLM gateway to start from: one HTTP endpoint that a team's applications call
instead of calling model providers directly.

It is a template, not a finished product. It builds the least that makes a gateway work,
puts each part that differs between uses behind a swap point, and lists what it leaves out
and where each would attach.

## How it works

![The path of one request through the gateway](docs/images/architecture.svg)

A request passes each step in order. The steps are described in `docs/SPEC.md`.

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
key. Each request with a known key writes one usage record, as a JSON line on standard
output.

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
| `Clock` | The machine's monotonic clock | `llm_gateway/monotonic_clock.py` |

What the template leaves out, such as streaming and a provider with another wire
format, is listed with where each would attach in the
["Not built" table of `docs/SPEC.md`](docs/SPEC.md#not-built-and-where-each-attaches).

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
| `docs/SPEC.md` | How the gateway works, what is built and what is not |
| `docs/spec/gateway.md` | The request path in detail: types, swap points, settings, errors, rules |
| `docs/DECISIONS.md` | What was chosen and what was turned down |
| `docs/TECH_STACK.md` | The main technology choices |
| `CHANGELOG.md` | What changed in each version |
