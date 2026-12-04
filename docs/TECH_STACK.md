# Tech stack

The main technology choices for this repo: one line per choice, saying what it is and why
it was chosen. The dependency files list every package, so this file lists only the
choices a change should not go against.

Update it in the same change that adds or replaces a choice.

## Choices

- Python 3.12. `tomllib` and the typing the code uses are in the standard library.
- FastAPI with Uvicorn for the HTTP service. Request validation and async handlers take
  little code, and the app can be tested in process.
- `httpx` for the calls to providers. Its `MockTransport` lets the adapter be tested
  with no network.
- No provider SDK. The adapter is one POST, and the wire format stays visible to a
  reader of the template.
- TOML for the settings, with every key read from the environment.
- No database. The rate limit and the cache are held in memory, and usage records go to
  the log.
- `uv` to run the app and the tests. It is the Python tool in `docs/agents/CHECKS.md`.
- pytest, `ruff` and `ty` for the checks, as `docs/agents/CHECKS.md` gives for a Python
  backend. This repo has no frontend, so it sets up only that half.
- `pytest-asyncio` to run the async tests. A test is written as `async def`.
