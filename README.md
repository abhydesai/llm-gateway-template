# LLM gateway template

A small LLM gateway to start from: one HTTP endpoint that a team's applications call
instead of calling model providers directly.

It is a template, not a finished product. It builds the least that makes a gateway work,
puts each part that differs between uses behind a swap point, and lists what it leaves out
and where each would attach.

## How it works

![The path of one request through the gateway](docs/images/architecture.svg)

A request passes each step in order. The steps are described in `docs/SPEC.md`.

## Status

The gateway is being built and cannot be started yet. The loading of the settings file,
the request handler, with fallback to a later target, a rate limit per caller and a
response cache, the HTTP app with its two endpoints and the provider adapter are built.
`docs/SPEC.md` says what the gateway does and what is built, and
`docs/work/build-the-gateway.md` lists the build steps.

## Files

| File | What it holds |
|---|---|
| `AGENTS.md` | How to work in this repo |
| `docs/SPEC.md` | How the gateway works, what is built and what is not |
| `docs/spec/gateway.md` | The request path in detail: types, swap points, settings, errors, rules |
| `docs/DECISIONS.md` | What was chosen and what was turned down |
| `docs/TECH_STACK.md` | The main technology choices |
| `CHANGELOG.md` | What changed in each version |
