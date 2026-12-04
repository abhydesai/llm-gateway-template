# Starting your own gateway from this template

Follow these steps once, in order, in a repo that was started from
`llm-gateway-template`. The last step deletes this file. In the template's own repo,
skip this file.

Change no code until step 3 is agreed. Ask the questions a few at a time and wait for
the answers.

## 1. Ask about the use

- What the gateway is for and who runs it.
- Its name, as it is written in a title, and whether the repo is public or private.
- Which providers and models it will call, and whether each provider speaks the OpenAI
  chat format.
- Which applications will call it, and what they send: text only, or also streamed
  answers, tool calls, images or structured output.
- How many copies of the gateway will run at once, and where.
- Who creates the gateway keys, and how often they change.
- What must be known about usage afterwards: a log to read, numbers to query, or cost
  in money.
- How a change reaches `main` and whether `ai-code-review` reviews each change, as
  `docs/agents/REVIEW.md` describes.

## 2. Run the gateway as it is

Follow "Start the gateway" and "Send a request" in `README.md` with one of the person's
providers and one of its models. Do not go on until one request is answered and its
usage line is printed. This shows the person what they start from, and shows that the
provider's key and model id work.

## 3. Agree what changes

Compare the answers with what is built. `docs/SPEC.md` lists what is built and, under
"Not built, and where each attaches", what is left out. The table below covers the
common cases.

| The answer | What it needs |
|---|---|
| Every provider speaks the OpenAI chat format, one copy runs, and a few applications call it with text | Nothing new. Only `gateway.toml` and `.env` change |
| A provider with another wire format | A new class that implements `Provider` |
| Streamed answers, tool calls, images or structured output | The matching rows of the "Not built" table |
| More than one copy of the gateway | New implementations of `RateLimiter` and `ResponseCache` over a shared store |
| Keys created or changed without a restart | A new implementation of `CallerDirectory` |
| Usage that can be queried, or cost in money | A new implementation of `UsageRecorder`, and a price table |
| Limits in tokens, or spending budgets | A second implementation of `RateLimiter` |
| Deployment | A container and TLS around the start command. The template builds neither |

Show the person the list of what their answers need, in the order you would build it,
and say what stays as it is. Wait for the person to agree to the list. A swap point is
replaced in `build_gateway_parts` in `llm_gateway/gateway_wiring.py`.

## 4. Make the repo the person's own

- `README.md`: replace the title and the opening with the gateway's own name and use.
  Remove "Make it your own". Keep the sections on starting it and sending a request.
- `AGENTS.md`: under the first line, add the line "Started from
  [llm-gateway-template](https://github.com/abhydesai/llm-gateway-template), version"
  followed by the version in the template's `CHANGELOG.md`. Write the answers on the
  way of working under "Before the merge" and "Commits and pushes".
- `docs/SPEC.md`: rewrite "What the app does" for this gateway. Keep the rest, and
  update it in each change that alters how the gateway works.
- `docs/DECISIONS.md`: keep it. Its entries say why the gateway works as it does. Add
  an entry for each choice made in step 3, with what was turned down.
- `CHANGELOG.md`: replace its entries with one line that names the template version the
  project started from.
- `pyproject.toml`: set `name`, `description` and `version`.
- `gateway.toml`: write it for the person's providers, callers and routes, and commit
  it. It holds no keys. Add the name of each new key to `.env.example`.
- `LICENSE`: add it if the person names a license.

Run `npm run check`, then ask the person to commit and push. Wait until the `check` job
has passed on GitHub.

## 5. Plan the first change and delete this file

If step 3 named anything to build, create the file for the first piece of work in
`docs/work/`, as `docs/work/README.md` describes. Then delete this file and the
"Starting your own gateway" section of `AGENTS.md`.
