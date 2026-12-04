# Agent instructions

Started from [agent-repo-template](https://github.com/abhydesai/agent-repo-template),
version 2026-12-04.

## Starting your own gateway

If `docs/agents/START.md` exists and this repo is not the template's own, the gateway
has not been made the person's own yet. Follow that file before any other work. Its
last step deletes it and this section.

## Before a change

- Read `docs/SPEC.md`, and open only the area files it links to that the change needs.
- Use the stack in `docs/TECH_STACK.md`. Ask before adding a framework or replacing a
  choice.
- Before proposing a new approach or feature, search `docs/DECISIONS.md` for an earlier
  decision on it.
- If the work needs a spec or will take more than one session, create its file in
  `docs/work/` as described in `docs/work/README.md`.
- If `npm run check`, the hooks or the CI workflow do not exist yet, set them up as
  described in `docs/agents/CHECKS.md`.

## During a change

- Follow the coding standards in `docs/agents/STANDARDS.md`.
- Keep the work's file in `docs/work/` current.
- When the user decides for or against something, add an entry to `docs/DECISIONS.md`.
- Update `docs/SPEC.md` in the same change that alters how the app works, and
  `docs/TECH_STACK.md` in the same change that adds or replaces a choice.

## Before the merge

- Run `npm run check`. Fix what the checks find, without weakening any rule. If a rule
  doesn't suit this project, ask first.
- Review the change as described in `docs/agents/REVIEW.md` and fix the findings.
- Follow `docs/agents/IMPROVE.md`.
- Update `CHANGELOG.md` when the change is one a user of the project would notice.
- Close the work's file in `docs/work/`: move what lasts into `docs/SPEC.md` and
  `docs/DECISIONS.md`, then delete it.

## Commits and pushes

- Leave commits and pushes to the user, unless the user explicitly asks for one in a
  specific case.
