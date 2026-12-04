# Build the gateway

Status: in progress

## What and why

Build the gateway that `docs/SPEC.md` and `docs/spec/gateway.md` describe.

## Spec

`docs/SPEC.md` and `docs/spec/gateway.md`. The rule numbers below are the ones in
`docs/spec/gateway.md`.

## Plan

Each step ends with `npm run check` passing.

- [x] 1. Checks, hooks and CI as `docs/agents/CHECKS.md` describes, for the Python half
      only, with the agent hooks for Claude Code. Then delete "Starting a new project"
      from `AGENTS.md`. Proof: `npm run check` passes on a placeholder module and test.
- [x] 2. Types, errors and settings. Proof: rule 15, and rule 12 for the printed form of
      the settings.
- [x] 3. The request handler with made-up parts: callers, the body check, route, one
      provider call, usage record. Proof: rules 1, 2, 10, 11, 13, 14 and 16.
- [x] 4. Fallback. Proof: rules 5, 6 and 7.
- [x] 5. The rate limiter. Proof: rules 3 and 4.
- [x] 6. The cache. Proof: rules 8, 9 and 19.
- [x] 7. The HTTP endpoints and the error bodies. Proof: rules 17 and 18, and each row
      of the errors table, through the app in process.
- [x] 8. The provider adapter. Proof: with `MockTransport`, the request it sends, the
      reply it reads, each provider failure in the errors table, and rule 12.
- [x] 9. The caller directory, the usage recorder and the clock, then the wiring from a
      settings file. Proof: a caller is found by its key and by no other; one usage
      record is one JSON log line; an app built from made-up settings and environment,
      with only the network made up, serves one request and writes one usage record.
- [ ] 10. The README, `gateway.example.toml` and `.env.example`. The README has a
      section with one row per swap point: its protocol, the file of its built
      implementation and the wiring function where it is swapped, and a link to the
      "Not built" table in `docs/SPEC.md`. Then one live request made by hand through a
      real provider, with what was compared stated in the pull request.

## Open questions

None.

## Notes for the next session

Steps 1 to 9 are done. `llm_gateway/gateway_wiring.py` holds `build_gateway_parts`,
which names the built implementation of each swap point, and
`create_app_from_environment`, which builds the app from the settings file.
`OpenAiChatProvider` in `llm_gateway/openai_chat_provider.py` is the provider adapter.
The request handler sets the time limit of a provider call from the route's
`timeout_seconds`. `create_app` in `llm_gateway/create_app.py` serves the handler over
HTTP, and its tests in `tests/test_create_app.py` call the app in process through
`httpx`. `handle_chat_request` in `llm_gateway/handle_chat_request.py` takes every step
of the request path: it finds the caller, checks the body with `parse_chat_request`,
asks the rate limiter, looks up the route, looks in the cache, calls the targets in
order until one answers, stores the first target's answer and writes one usage record.
The built rate limiter is `TokenBucketRateLimiter` in
`llm_gateway/token_bucket_rate_limiter.py` and the built cache is
`InMemoryResponseCache` in `llm_gateway/in_memory_response_cache.py`. The made-up parts
for tests are in `tests/made_up_parts.py`. FastAPI and `httpx` are runtime dependencies.
Uvicorn is not added yet: step 10 adds it with the command that starts the server, which
is `uvicorn llm_gateway.gateway_wiring:create_app_from_environment --factory`.
`pyproject.toml` holds `opentelemetry-api` below 1.46, because FastAPI 0.165.1 fails on
every request with 1.46.0; remove the line once FastAPI works with it. Start at step 10.

Steps 1 to 3 were reviewed on Dec 4 2026 and the findings were fixed.
