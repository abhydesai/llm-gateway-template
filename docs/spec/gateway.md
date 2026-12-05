# The gateway in detail

What `docs/SPEC.md` leaves out: the request and the response, the settings file, the
types and swap points, how each step decides, the errors and the rules.

## Request and response

`POST /v1/chat/completions` accepts these fields and no others:

| Field | Rule |
|---|---|
| `model` | A name in the route table |
| `messages` | At least one. Each has a `role` of `system`, `user` or `assistant`, and a text `content` |
| `max_tokens` | Optional, at least 1 |
| `temperature` | Optional number. `NaN` and infinity are refused |
| `stream` | Absent or `false` |

The gateway key is sent as `Authorization: Bearer <key>`, the form the OpenAI client
libraries send. The word `Bearer` is read in any letter case. A header in any other form
is refused like a missing key, and so is a request with more than one `Authorization`
header.

The response is an OpenAI `chat.completion` object with one choice. Its `model` is the
name the caller sent, not the provider's model. Its `usage` holds `prompt_tokens`,
`completion_tokens` and `total_tokens`. Its `id` is new for every response, also for one
answered from the cache, and its `created` is the time the response was written.

A request may send a `Cache-Control` header with one of two directives, on one header
line or several. `no-cache` skips the cache lookup, and the fresh answer is still stored.
`no-store` skips both the lookup and the store, and wins if both are sent. Any other
directive is ignored. A successful response carries an `X-Gateway-Cache` header: `hit`
when the answer came from the cache, `miss` when it came from a provider.

`GET /healthz` answers 200 with the body `{"status": "ok"}`. It needs no key, calls no
provider, takes nothing from a rate limit and writes no usage record.

## Callers and keys

A caller is an application named in `gateway.toml`. Each caller has one gateway key, read
at startup from the environment variable its entry names. The key decides who is calling,
and that is all it decides.

What is built:

- A request without a known key gets 401 before its body is read. It reaches no rate
  limiter, cache or provider, and writes no usage record.
- A sent key is compared with each caller's key in constant time.
- The rate limit, the cache and the usage record are kept per caller.
- A caller's gateway key is not sent to a provider. A provider's key does not appear in a
  response, a log line or the printed form of the settings.
- The settings are refused at startup when two callers have the same key, or a key is
  empty or holds a space or a line break.

What is not built:

- TLS. The server speaks plain HTTP, so a key is readable on the network between a caller
  and the gateway. Put TLS in front before the gateway is reachable from another machine.
- A limit on refused keys. The rate limit is per known caller, so requests with a wrong
  key are not slowed down. The gateway writes no log line for them; Uvicorn's access log
  shows each as a 401.
- Permissions. Every caller may use every route.
- A key change without a restart. Keys are read once, at startup.
- Stored keys in hashed form. The gateway holds each key as it was given. An
  implementation of `CallerDirectory` that keeps keys in a database should store a hash
  of each.
- Key creation, expiry and single sign-on.

`GET /healthz` needs no key.

## Settings

`gateway.toml` holds no secrets. Each key is read from the environment variable that the
file names. The path of the file comes from `GATEWAY_CONFIG` and defaults to
`./gateway.toml`.

```toml
[rate_limit]
burst = 10          # requests a caller may send at once
per_second = 1.0    # requests given back to a caller each second

[cache]
seconds_to_live = 3600

[[providers]]
name = "openrouter"
base_url = "https://openrouter.ai/api/v1"
api_key_env = "OPENROUTER_API_KEY"

[[callers]]
name = "example-app"
key_env = "EXAMPLE_APP_GATEWAY_KEY"

[[routes]]
model = "default"
cache = true        # answers on this route are cached; false when left out
timeout_seconds = 60  # how long each target has to answer
targets = [
  { provider = "openrouter", upstream_model = "first-choice-model-id" },
  { provider = "openrouter", upstream_model = "second-choice-model-id" },
]
```

The gateway does not start with a settings file it cannot use: a file that is missing,
cannot be read or is not valid TOML, a missing field, a value of the wrong kind, a
number that is not above zero, a route with no targets, a route that repeats a target,
a target that names an unknown provider, a repeated name, a `base_url` that does not
start with `http://` or `https://` and name a host, a missing or empty environment
variable, a key with a space or a line break in it, or two callers with the same key.
The error names the file or the entry.

## Types

All are frozen dataclasses.

```python
class ChatMessage:
    role: Literal["system", "user", "assistant"]
    content: str


class ChatRequest:
    model: str  # the name the caller sent
    messages: tuple[ChatMessage, ...]
    max_tokens: int | None
    temperature: float | None


class TokenUsage:
    input_tokens: int
    output_tokens: int


class ChatResult:
    content: str
    finish_reason: Literal["stop", "length", "content_filter"]
    usage: TokenUsage


class Caller:
    name: str


class Target:
    provider_name: str
    upstream_model: str


class Route:
    model: str  # the name a caller sends
    targets: tuple[Target, ...]
    cache: bool
    timeout_seconds: float  # how long each target has to answer


class ChatAnswer:
    result: ChatResult
    from_cache: bool


CacheControl = Literal["use", "no-cache", "no-store"]
Outcome = Literal[
    "ok", "cached", "invalid_request", "rate_limited", "unknown_model", "failed"
]


class UsageRecord:
    at: str  # the time of day in UTC, such as "2026-12-04T10:30:00Z"
    caller_name: str
    model: str  # the name the caller sent, or "" (refused body)
    provider_name: str  # the provider that answered, or ""
    upstream_model: str  # that provider's model, or ""
    input_tokens: int  # 0 unless a provider answered this call
    output_tokens: int
    outcome: Outcome
    targets_tried: int
```

## Swap points

Each is a `typing.Protocol` with one built implementation. The request handler depends
only on the protocols. One wiring function names the built implementations, so swapping
one is a change in that function.

```python
class Provider(Protocol):
    async def complete_chat(
        self, request: ChatRequest, upstream_model: str
    ) -> ChatResult: ...


class CallerDirectory(Protocol):
    async def find_caller(self, api_key: str) -> Caller | None: ...


class RateLimiter(Protocol):
    async def allow(self, caller_name: str) -> bool: ...


class ResponseCache(Protocol):
    async def get(self, key: str) -> ChatResult | None: ...
    async def put(self, key: str, result: ChatResult) -> None: ...


class UsageRecorder(Protocol):
    async def record(self, usage: UsageRecord) -> None: ...


class Clock(Protocol):
    def now(self) -> float: ...  # seconds that only count up
    def utc_now(self) -> datetime: ...  # the time of day
```

| Swap point | Built implementation | Where it is |
|---|---|---|
| `Provider` | One adapter for the OpenAI chat format over `httpx`, with a base URL from the settings | `llm_gateway/openai_chat_provider.py` |
| `CallerDirectory` | Keys read from the environment at startup, compared in constant time | `llm_gateway/environment_key_caller_directory.py` |
| `RateLimiter` | A token bucket per caller, in memory | `llm_gateway/token_bucket_rate_limiter.py` |
| `ResponseCache` | A dictionary with a time to live, in memory | `llm_gateway/in_memory_response_cache.py` |
| `UsageRecorder` | One JSON line per record through Python's logger | `llm_gateway/json_log_usage_recorder.py` |
| `Clock` | The machine's monotonic clock and its time of day | `llm_gateway/system_clock.py` |

Update the last column in the change that builds an implementation. The wiring function
is `build_gateway_parts` in `llm_gateway/gateway_wiring.py`.

The request handler calls `put` on the cache and `record` on the usage recorder before it
returns the response, and waits only for each call to return. Both built implementations
return at once. An implementation whose write is slow can return at once too, and finish
the write in the background.

The tests use a made-up provider whose answer is fixed by its input and which can be told
to fail, and a clock a test can set.

## Functions

```python
def load_gateway_config(path: Path, environ: Mapping[str, str]) -> GatewayConfig: ...
def build_gateway_parts(
    config: GatewayConfig, http_client: httpx.AsyncClient
) -> GatewayParts: ...
def cache_key(caller_name: str, target: Target, request: ChatRequest) -> str: ...
async def handle_chat_request(
    parts: GatewayParts,
    api_key: str | None,
    raw_body: bytes,
    cache_control: CacheControl,
) -> ChatAnswer: ...
def parse_chat_request(raw_body: bytes) -> ChatRequest: ...
def create_app(parts: GatewayParts) -> FastAPI: ...
def create_app_from_environment() -> FastAPI: ...
def open_http_client(
    transport: httpx.AsyncBaseTransport | None = None,
) -> httpx.AsyncClient: ...
```

`GatewayParts` holds the route table and one implementation of each swap point. The
request handler takes the body as bytes and parses it after it has found the caller, so
an unknown key is refused before the body is checked.

## How each step decides

- Rate limit. A caller's bucket starts full at `burst`. It gains `per_second` requests
  for each second on the clock, up to `burst`. A request is allowed when the bucket holds
  at least one, and takes one. A request answered from the cache takes one too, because
  the limit is checked first.
- Fallback. A provider failure moves to the next target: a timeout, a connection
  failure, a 429, a 5xx, a 401, 403 or 404 from the provider, or a reply the adapter
  cannot read. A 404 moves on because the next target names another model, which the
  provider may have. A request the provider refuses as invalid (400, 413 or 422) ends
  the call, because the next target would get the same request. Some providers answer
  400 and not 404 to a model id they do not know, so a route whose target has a wrong
  `upstream_model` can end with `provider_rejected_request` without reaching its next
  target. An error that is not one of the gateway's own ends the call too, because it
  is a fault in the adapter and not a provider failure. When the last target fails, the
  caller gets that target's error.
- Time limit. Each route has a `timeout_seconds`. The request handler gives each target
  that long to answer, and a target that takes longer counts as timed out. The limit
  covers the whole answer, because nothing is streamed. On a route with several targets
  a call can take as long as the limit times the number of targets. The handler sets
  the limit and cancels a call that passes it, so the `httpx` client the wiring builds
  has no time limit of its own. An implementation of `Provider` must stop when it is
  cancelled, because an answer it returns after that is accepted.
- The HTTP client. Every provider call goes through the one client that
  `open_http_client` returns. It keeps no cookies, so a cookie a provider sets is not
  sent with a later call.
- Reading a reply. The adapter reads the first choice's text and `finish_reason`, and
  the token counts in `usage`. A reply that is not JSON, or in which one of these is
  missing or of the wrong kind, is a reply the adapter cannot read: no text content, a
  `finish_reason` that is not `stop`, `length` or `content_filter`, no `usage`, or a
  token count that is not a whole number of 0 or more. Nothing is filled in, with one
  exception: a reply with `content: null` and a `finish_reason` of `length` or
  `content_filter` is read as empty text. A reasoning model sends such a reply when it
  uses all of `max_tokens` before it writes any text.
- Cache. The route decides whether its requests are cached, with `cache` in the settings.
  On a route with the cache on, a request is looked up unless it sent
  `Cache-Control: no-cache` or `no-store`, and its answer is stored unless it sent
  `no-store`. The key is a SHA-256 hash over the caller's name, the model name the
  caller sent, the first target, the messages, `max_tokens` and `temperature`, written
  as JSON with sorted keys.
  An answer from a later target is returned and not stored, so a cached answer always
  comes from the first target. An entry is not returned once its time to live has passed.
  If the cache fails, the failure is logged, a failed lookup counts as a miss, a failed
  store is skipped, and the caller still gets the response.
- Usage. The key is checked before the body. Every chat request with a known key ends
  in exactly one record, also when a provider raises an error the gateway does not know,
  and a body the gateway refuses is recorded with the outcome `invalid_request`. A request
  with a missing or unknown key writes none, because it has no caller to record. A record
  never holds message content. If the recorder fails, the failure is logged and the
  caller still gets the response. The built recorder logs each record as one JSON line
  on the logger `llm_gateway.usage`, and an app built by `create_app_from_environment`
  prints those lines to standard output.

## Errors

Every error body is `{"error": {"code": "...", "message": "..."}}`. A message never holds
a provider's reply, a key or a stack trace. For a provider error the app sends its own
message, the same for every error with that code, and not the message the provider
adapter gave the error.

| Cause | Status | `code` |
|---|---|---|
| Missing or unknown gateway key | 401 | `invalid_api_key` |
| A body the gateway does not support | 400 | `invalid_request` |
| A model that is not in the route table | 404 | `model_not_found` |
| The caller is over its rate limit | 429 | `rate_limited` |
| The provider refused the request as invalid | 400 | `provider_rejected_request` |
| The last target answered 429 | 429 | `provider_rate_limited` |
| The last target timed out | 504 | `provider_timeout` |
| The last target failed in any other way | 502 | `provider_failed` |
| A path the gateway does not serve | 404 | `not_found` |
| A method the path does not take | 405 | `method_not_allowed` |

An error that is not one of the gateway's own is answered with 502 and `provider_failed`
too, with the same message every time. The error is logged where the gateway runs.

## Rules

Each rule is one or more tests. The tests use made-up parts or `httpx.MockTransport`, and
no network.

1. A request with a missing or unknown key gets 401, whatever its body holds. It reaches
   no rate limiter, cache or provider, and writes no usage record.
2. Every chat request with a known key writes exactly one usage record, whose outcome
   says how the call ended.
3. A rate-limited request gets 429 and reaches neither the cache nor a provider.
4. A caller with a burst of N is allowed N requests at one instant and refused the
   next. After `1 / per_second` seconds on the clock, one more is allowed. One caller's
   requests do not use another caller's bucket.
5. Fallback calls each target at most once, in the order of the route, and stops at the
   first answer.
6. A request the provider refuses as invalid is not sent to the next target.
7. When every target fails, the caller gets the last target's error and the record's
   outcome is `failed`.
8. On a route with the cache on, the same request sent twice calls a provider once. The
   second answer equals the first, and its record's outcome is `cached`.
9. A change of caller, model, messages, `max_tokens` or `temperature` misses the cache.
   A request on a route with the cache off is neither looked up nor stored. A request
   with `no-cache` is not looked up and its answer is stored. A request with `no-store`
   is neither looked up nor stored. An answer from a later target is not stored. An
   entry past its time to live is not returned.
10. A model that is not in the route table gets 404, and no provider is called.
11. A body with an unsupported field, or with `stream: true`, gets 400 with the field
    named. No provider is called, and the record's outcome is `invalid_request`.
12. A provider's key does not appear in a response, a log line or the printed form of
    the settings. A caller's gateway key is not sent to a provider.
13. No usage record holds message content.
14. When the usage recorder fails, the caller still gets the response.
15. A settings file the gateway cannot use stops the start, with the entry named.
16. The request handler runs with a test's own implementation of every swap point.
17. Through the app, a `Cache-Control` header of `no-cache` or `no-store` has the effect
    in rule 9, and a successful response carries `X-Gateway-Cache` with `hit` or `miss`.
18. `GET /healthz` without a key gets 200, and writes no usage record.
19. When the cache fails, the caller still gets the answer from a provider.
20. A target that does not answer within its route's `timeout_seconds` counts as timed
    out: the next target is called, and when it is the last target the caller gets 504.
