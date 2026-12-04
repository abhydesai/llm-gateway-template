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
