# Changelog

What changed in each version of the template, for someone who started from an earlier
one. Add an entry when a change is one a user of the template would notice.

A version is named by its date and is a git tag of the same name. A second version on
the same day adds a number, as in `2026-12-04.1`.

## Unreleased

- An "At scale" section in `docs/SPEC.md`, with a short one in the README: what
  breaks first as the gateway grows, the sign of it, and where each fix attaches.
- A code of conduct, a contributing guide, a security policy, issue forms and a pull
  request template, from agent-repo-template 2026-12-06.1.

## 2026-12-05

- The review workflow, `.github/workflows/review-pull-requests.yaml`, is removed. A
  pull request is reviewed by hand before the merge, as `docs/agents/REVIEW.md`
  describes.

## 2026-12-04.2

- `docs/spec/gateway.md` has a section on callers and keys: what the key check covers and
  what it leaves out.

## 2026-12-04.1

- The MIT license is added.

## 2026-12-04

The first version. It holds everything `docs/SPEC.md` describes:

- `POST /v1/chat/completions` in the OpenAI chat format, for text messages, not
  streamed, and `GET /healthz`.
- A gateway key per calling application, read from `Authorization: Bearer <key>`.
- A route table in `gateway.toml` from the model name a caller sends to an ordered list
  of targets, with fallback to the next target when a provider fails and a time limit
  per route.
- One provider adapter for any server that speaks the OpenAI chat format.
- A rate limit per caller and a response cache turned on per route, both in memory.
- A usage record for every chat request with a known key, as one JSON line on standard
  output.
- Six swap points, each with one built implementation, named in one wiring function.
- `gateway.example.toml` and `.env.example` to copy, and `docs/agents/START.md` with
  the steps an agent follows to turn the template into someone's own gateway.
