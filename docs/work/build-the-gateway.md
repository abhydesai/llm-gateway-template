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
- [ ] 6. The cache. Proof: rules 8 and 9.
- [ ] 7. The HTTP endpoints and the error bodies. Proof: rules 17 and 18, and each row
      of the errors table, through the app in process.
- [ ] 8. The provider adapter. Proof: with `MockTransport`, the request it sends, the
      reply it reads, each provider failure in the errors table, and rule 12.
- [ ] 9. The wiring from a settings file. Proof: an app built from made-up settings and
      environment, with only the network made up, serves one request and writes one
      usage record.
- [ ] 10. The README, `gateway.example.toml` and `.env.example`. Then one live request
      made by hand through a real provider, with what was compared stated in the pull
      request.

## Open questions

None.

## Notes for the next session

Steps 1 to 5 are done. `handle_chat_request` in `llm_gateway/handle_chat_request.py`
finds the caller, checks the body with `parse_chat_request`, asks the rate limiter,
looks up the route, calls the targets in order until one answers and writes one usage
record. It does not yet cache: `GatewayParts` in `llm_gateway/swap_points.py` already
holds a cache, and the handler does not call it. The built rate limiter is
`TokenBucketRateLimiter` in `llm_gateway/token_bucket_rate_limiter.py`; nothing builds
one from the settings until the wiring in step 9. The made-up parts for tests are in
`tests/made_up_parts.py`; `MadeUpGateway` takes `later_providers` for a route with more
than one target. No runtime dependency has been added yet: add FastAPI, Uvicorn and
`httpx` to `pyproject.toml` as each is first used. Start at step 6.

Steps 1 to 3 were reviewed on Dec 4 2026 and the findings were fixed. In step 6, the
cache key includes the model name the caller sent, as `docs/spec/gateway.md` now says.
