# Changelog

What changed in each version of the template, for someone who started from an earlier
one. Add an entry when a change is one a user of the template would notice.

## Unreleased

- The spec is written.
- The loading of the settings file and the request handler are built. The gateway does
  not serve requests over HTTP yet.
- The request handler falls back to the next target of a route when a provider fails.
- The request handler refuses a caller that is over its rate limit. The limiter is a
  token bucket per caller, in memory.
- The request handler answers a repeated request from the cache on a route with the
  cache turned on. The cache is a dictionary with a time to live, in memory.
- The HTTP app is built: `POST /v1/chat/completions`, `GET /healthz` and the error
  bodies. The gateway key is read from `Authorization: Bearer <key>`. Nothing starts the
  app from a settings file yet.
- The provider adapter for the OpenAI chat format is built. A reply with no `usage`, or
  with a `finish_reason` other than `stop`, `length` or `content_filter`, counts as a
  failed provider.
- Each route has a `timeout_seconds` in the settings: how long each of its targets has to
  answer before the call moves to the next one.
- The caller directory, the usage recorder and the clock are built, and
  `create_app_from_environment` builds the app from the settings file. A usage record
  is one JSON line on standard output.
- The gateway does not start with a `base_url` that lacks `http://` or `https://`, or
  with a key that has a space or a line break in it.
- Uvicorn is added, and the README gives the command that starts the server.
  `gateway.example.toml` and `.env.example` are the example settings to copy.
- A provider's reply with no text and a `finish_reason` of `length` or `content_filter`
  is returned as an answer with empty text, and no longer counts as a failed provider.
- The `at` of a usage record is the time of day in UTC, such as `2026-12-04T10:30:00Z`.
  `Clock` has a second method, `utc_now`, that gives it.
- A path the gateway does not serve, or a method a path does not take, is answered in
  the gateway's error shape, with the code `not_found` or `method_not_allowed`.
- A settings file that is missing stops the start with an error that names its path.
- `docs/agents/START.md` holds the steps an agent follows to turn the template into
  someone's own gateway, and the README has a "Make it your own" section.
