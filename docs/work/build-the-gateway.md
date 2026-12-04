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
- [ ] 3. The request handler with made-up parts: callers, the body check, route, one
      provider call, usage record. Proof: rules 1, 2, 10, 11, 13, 14 and 16.
- [ ] 4. Fallback. Proof: rules 5, 6 and 7.
- [ ] 5. The rate limiter. Proof: rules 3 and 4.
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

Steps 1 and 2 are done. The types are in `llm_gateway/gateway_types.py`, the errors in
`llm_gateway/gateway_errors.py` and the settings in `llm_gateway/gateway_settings.py`,
with the tests for rules 15 and 12 in `tests/test_gateway_settings.py`. No dependency
has been added yet: add FastAPI, Uvicorn and `httpx` to `pyproject.toml` as each is first
used. The request handler in step 3 is async, so its tests need a way to run async
code. Start at step 3.
