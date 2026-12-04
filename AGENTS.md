# Agent instructions

Started from [agent-repo-template](https://github.com/abhydesai/agent-repo-template),
version 2026-12-04.

## Starting a new project

If `docs/SPEC.md` is still empty, do these first, in order:

1. Ask the user what the app is and who it is for.
2. Ask whether the project belongs to an organization, or has other context outside
   this repo that a change must respect. List it in "Wider context" in this file. If
   there is none, delete that section.
3. Ask whether the project is released to others in versions, for example a package, a
   command-line tool or a template. If it is, create `CHANGELOG.md` and add this line
   under "Before the merge" in this file: "Update `CHANGELOG.md` when the change is one
   a user of the project would notice." If it is not, add neither.
4. Write `docs/SPEC.md` and `docs/TECH_STACK.md` from the answers, and have the user
   confirm them.
5. Set up the checks, hooks and CI as described in `docs/agents/CHECKS.md`.
6. Delete this section.

## Wider context

What lies outside this repo that a change here must respect: the organization the
project belongs to, its rules and earlier decisions, related projects. Each is listed
below as a path or a URL with a line on what it holds. Read what the change needs from
them, and if the change would go against one, stop and ask.

- Filled in when the project starts.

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
- Close the work's file in `docs/work/`: move what lasts into `docs/SPEC.md` and
  `docs/DECISIONS.md`, then delete it.

## Commits and pushes

- Leave commits and pushes to the user, unless the user explicitly asks for one in a
  specific case.
