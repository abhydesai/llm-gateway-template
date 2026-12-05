# Review

Run this when a change is complete and `npm run check` passes, before the merge. The
review is made by `ai-code-review` (https://github.com/abhydesai/ai-code-review), which
sends the change to several models and reports findings. Its `README.md` says how to set
it up.

## Run the review

The review reads committed files only, so ask the person to commit the change first. A
review calls paid model APIs, so ask the person before each run.

From the `ai-code-review` folder:

```
uv run ai-code-review run --checkout <this project's folder> --base main --out <this project's folder>/ai-code-review-findings.json
uv run ai-code-review gate --checkout <this project's folder> --findings <this project's folder>/ai-code-review-findings.json
```

## The review on GitHub

`.github/workflows/review-pull-requests.yaml` runs the same review on each pull request
into `main`. It posts the findings as one review on the pull request and sets a status
named `AI code review`. It needs `OPENROUTER_API_KEY` and `ANTHROPIC_API_KEY` in the
repo's Actions secrets, and each new commit on a pull request is a paid review.

## What the review reports

`run` prints each finding with its file and line as one of three kinds. A `critical` must
be fixed. A `suggestion` and a `pre_existing` defect do not block the merge. `gate` prints
PASS or FAIL with the reasons.

## After the review

Fix every `critical`, run `npm run check` again, and run both commands again with the same
findings file, until `gate` prints PASS. If the review did not complete, or `gate` fails
on the round cap, stop and tell the person. Then follow `docs/agents/IMPROVE.md`.
