# Decisions

A dated log of decisions about this repo: what was chosen, and what was turned down or not
built.

## Keeping this log

- Add an entry when the user decides for or against something that someone might later
  question or redo, for example a feature that was considered and not built. Leave out
  routine implementation detail.
- Add new entries at the end. Don't edit old entries. To reverse a decision, add a new
  entry that names the one it replaces.
- Before proposing a new approach or feature, search this file for an earlier decision on
  it.
- When this file gets long, move the older entries to `docs/decisions/` and link to them
  from here.

## Entry format

```markdown
### YYYY-MM-DD: the decision in one sentence

- Why: the reason, in a sentence or two.
- Rejected or not built: what was turned down, and why.
```

## Log

### 2026-12-04: the gateway is an HTTP service, not a library a caller imports

- Why: any client that speaks the OpenAI chat format can use it by changing its base URL
  and key.
- Rejected or not built: an in-process Python object on the standard library only, with
  an HTTP layer left out.

### 2026-12-04: fallback, a rate limit per caller and a response cache are built

- Why: they are functions people expect a gateway to have.
- Rejected or not built: listing all three as not built, each with where it attaches;
  building fallback alone.

### 2026-12-04: each calling application has its own gateway key, and every call writes a usage record

- Why: the rate limit and the usage record both need to know which application is
  calling.
- Rejected or not built: one key shared by every caller; no keys, with the caller named
  in a request field the gateway trusts; keys without usage records.

### 2026-12-04: a usage record is one JSON log line

- Why: it is the smallest store that works, and needs no file or schema. The recorder is
  a swap point.
- Rejected or not built: a SQLite table.

### 2026-12-04: a usage record is written for every call, including failed, rate-limited and cached ones

- Why: "every call writes exactly one record" can be tested, and the records then show
  what was refused as well as what was served.
- Rejected or not built: records for successful calls only.

### 2026-12-04: streaming is not built

- Why: it roughly doubles the provider adapter, and the cache and the usage record would
  have to handle a stream that ends partway. A request that asks for a stream is refused
  with the field named.
- Rejected or not built: building it in the first version.

### 2026-12-04: one provider adapter, for the OpenAI chat format, with a base URL that can be set

- Why: one adapter reaches OpenAI, OpenRouter and local servers.
- Rejected or not built: a second adapter for Anthropic's wire format.

### 2026-12-04: the rate limit is checked before the cache

- Why: a rate-limited request then touches nothing else, and a caller in a loop is
  stopped whether or not its requests are in the cache.
- Rejected or not built: the cache checked first, so that a cached answer is never
  refused.

### 2026-12-04: the template keeps a `CHANGELOG.md`

- Why: people start their own gateways from a version of it, and need to see what
  changed since.
- Rejected or not built: the git log as the only record.

### 2026-12-04: a 401, 403 or 404 from a provider moves to the next target, and a 400, 413 or 422 ends the call

- Why: a 401, 403 or 404 is a fault of that target's key or model, and the next target
  names another model or provider. A 400, 413 or 422 is a fault of the request, and the
  next target would get the same request.
- Rejected or not built: a 404 ending the call, so that a wrong model id in the route
  table shows as an error on the first request.

### 2026-12-04: the cache is turned on per route in the settings, and a request opts out with a `Cache-Control` header

- Why: the operator knows which routes serve repeatable work, and the header keeps the
  body in the plain OpenAI chat format. `temperature` is part of the cache key and does
  not decide whether a request is cached.
- Rejected or not built: caching only requests with `temperature` 0, because some models
  do not accept the field; an opt-out field in the request body; `no-store` as the only
  directive.

### 2026-12-04: the key is checked before the body, and a request writes a usage record when its caller is known

- Why: a known caller that sends a body the gateway refuses then leaves a record, and a
  sender without a key does not learn which fields the gateway supports.
- Rejected or not built: the body checked first, with no record for a refused body; a
  record for every request, with an empty caller name for an unknown key, which lets
  anyone who can reach the gateway fill the usage log.

### 2026-12-04: six swap points, and the route table is plain data from the settings

- Why: the provider, the caller directory, the rate limiter, the cache and the usage
  recorder are the parts the features that are not built attach to. The clock is a swap
  point so that tests can set the time.
- Rejected or not built: a router protocol that picks targets by cost or load, because
  the spec names no second implementation of it.

### 2026-12-04: `GET /healthz` is built

- Why: it tells someone running the gateway that it started, without a key.
- Rejected or not built: leaving it out until someone deploys the gateway.

### 2026-12-04: the tests run async code with `pytest-asyncio`

- Why: a test is written as `async def` and reads like the handler it calls, and the
  plugin is widely known.
- Rejected or not built: calling `asyncio.run` in each test, which puts a wrapper in
  every test; AnyIO's pytest plugin, which the project would not name as a dependency
  of its own.

### 2026-12-04: the build branch is reviewed and merged at the end of each session

- Why: `main` gets the checks and the CI early, each review reads a small change, and a
  defect is found before later steps are built on it.
- Rejected or not built: one review and one pull request after the last build step.

### 2026-12-04: the handler stores the answer and writes the usage record before it returns the response

- Why: the built cache and recorder return at once, the handler needs no background
  tasks, and the same request sent twice calls a provider once without a wait in
  between. An implementation whose write is slow can return at once and finish the write
  in the background.
- Rejected or not built: storing the answer or writing the record in a background task
  started by the handler.

### 2026-12-04: the first version is cut when the whole spec is built

- Why: a version is a point someone starts their own gateway from, and before the last
  build step the gateway is not complete. Until then each change adds its line under
  "Unreleased" in `CHANGELOG.md`.
- Rejected or not built: a version at each merged pull request.

### 2026-12-04: a version is named by its date, with `.1`, `.2` for later ones on the same day

- Why: someone copies the template and changes it, so a version only has to say when it
  was cut. It is the scheme the template this repo started from uses.
- Rejected or not built: semantic versions.

### 2026-12-04: an error that is not one of the gateway's own ends the call

- Why: a provider adapter turns every provider failure into one of the gateway's
  errors, so any other error is a fault in the adapter. Moving to the next target would
  hide it behind a working answer.
- Rejected or not built: treating it as a provider failure and moving to the next
  target.

### 2026-12-04: a failing cache is logged and the request carries on

- Why: a request must not fail because the cache failed. A failed lookup counts as a
  miss and a failed store is skipped, so a broken cache slows the gateway down and does
  not take it down.
- Rejected or not built: ending the call with an error when the cache fails.

### 2026-12-04: a route that repeats a target stops the start

- Why: fallback calls each target at most once, and a target listed twice in a route
  would be called twice. A repeat is a mistake in the settings file, so it is refused
  like the others, with the route named.
- Rejected or not built: the request handler skipping a target it has already called,
  which loads the file and ignores the repeat on every request.

### 2026-12-04: the gateway key is sent as `Authorization: Bearer <key>` and in no other form

- Why: it is the form the OpenAI client libraries send, so an application can point one
  at the gateway with no other change. One form is one thing to document and test.
- Rejected or not built: also accepting the bare key, and accepting only the bare key.

### 2026-12-04: an error that is not one of the gateway's own is answered as `provider_failed`

- Why: the errors table keeps its rows, and a caller handles the response like any other
  failed call. The message is the same every time, so it holds nothing the error carried.
- Rejected or not built: a 500 with a code of its own, `internal_error`.

### 2026-12-04: the app writes the message of a provider error itself

- Why: a message must never hold a provider's reply. With the app's own message for each
  provider error, that holds for any provider adapter someone swaps in.
- Rejected or not built: sending the message the adapter gave its error.

### 2026-12-04: a reply with no `usage` or an unknown `finish_reason` is one the adapter cannot read

- Why: every answer the gateway returns then has real token counts in its usage record,
  and `ChatResult` stays as it is. The call moves to the next target.
- Rejected or not built: recording a missing `usage` as 0 tokens and passing an unknown
  `finish_reason` on as `stop`. A server that never sends `usage` needs a change to the
  adapter.

### 2026-12-04: the time limit of a provider call is set per route and covers the whole answer

- Why: how long an answer takes depends on the kind of work, and a route stands for a
  kind of work, so a route for quick answers can have a short limit and one for long
  answers a long one. Nothing is streamed, so there is no first token to time. The
  request handler sets the limit, so it holds for any provider adapter.
- Rejected or not built: a limit per provider, a limit per caller, and one fixed limit
  in the wiring function.

### 2026-12-04: a cut-off reply with no text is read as empty text

- Why: in the live request through OpenRouter, a reasoning model given a small
  `max_tokens` used all of it on reasoning and replied with `content: null` and
  `finish_reason: "length"`. The provider answered and tokens were used, so the caller
  gets the answer with its `finish_reason` and can raise its limit. The same holds for
  `content_filter`.
- Rejected or not built: counting the reply as a failed provider, and reading
  `content: null` as empty text whatever the `finish_reason`.

### 2026-12-04: the `at` of a usage record is the time of day in UTC

- Why: a usage line is read later, to see when a call happened. The clock the rate
  limiter and the cache use counts seconds from an arbitrary start, so its number says
  nothing in a log. `Clock` has a second method for the time of day.
- Rejected or not built: leaving `at` as the number from the monotonic clock, and
  dropping `at` from the record.

### 2026-12-04: an unknown path and a wrong method are answered in the gateway's error shape

- Why: every error body then has one shape, which is the one an OpenAI client library
  reads when a call fails.
- Rejected or not built: FastAPI's own body for 404 and 405, with the error shape
  covering the two endpoints only.

### 2026-12-04: a missing settings file stops the start with a `SettingsError`

- Why: it is the first thing someone meets who has not copied `gateway.example.toml`,
  and every other problem with the settings already stops the start this way.
- Rejected or not built: leaving Python's own `FileNotFoundError`.

### 2026-12-05: the review runs by hand, not from a workflow on each pull request

- Why: a repo made from the template inherits the workflow, and without the two model
  keys in its Actions secrets the review fails on the first pull request. The review
  by hand in `docs/agents/REVIEW.md` is the one path.
- Rejected or not built: keeping the workflow; a guard that skips the review when the
  keys are missing.

### 2026-12-06: Add the community files from agent-repo-template 2026-12-06.1

- Why: the repo is public, and GitHub's Community standards checklist looks for a code of
  conduct, a contributing guide, a security policy, issue templates and a pull request
  template. All five were added; security reports go through GitHub's private
  vulnerability reporting.
- Rejected or not built: an email or forwarding address for reports, since the maintainer
  is one person; the Contributor Covenant, whose promise to investigate every report one
  person cannot keep.
