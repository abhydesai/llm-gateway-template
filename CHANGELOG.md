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
