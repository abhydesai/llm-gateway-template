# agent-repo-template

A minimal template for starting repos that coding agents work in. It holds plain Markdown
instructions that any agent can follow.

## Files

| File                       | What it holds                                                                               |
| -------------------------- | ------------------------------------------------------------------------------------------- |
| `AGENTS.md`                | The entry point. Most coding agents load it on their own, and it points to the other files. |
| `docs/agents/STANDARDS.md` | Coding standards.                                                                           |
| `docs/agents/CHECKS.md`    | The checks, hooks and CI to set up, and the default tools for them.                         |
| `docs/agents/REVIEW.md`    | How to run the review of a change, and what it reports.                                     |
| `docs/agents/IMPROVE.md`   | Steps the agent runs before a merge to correct repeated mistakes.                           |
| `docs/SPEC.md`             | How the whole app works. Empty until a project fills it in.                                 |
| `docs/TECH_STACK.md`       | The main technology choices. Empty until a project fills it in.                             |
| `docs/DECISIONS.md`        | A dated log of what was chosen and what was not built.                                      |
| `docs/work/`               | One file per piece of work in progress, deleted when the work merges.                       |
| `docs/images/`             | The images used in the documents, such as the architecture diagram in the spec.             |

## Starting a project

1. Create a new repo from this template.
2. Open a coding agent in the repo and describe the app you want to build.

The agent then follows "Starting a new project" in `AGENTS.md`: it asks what the app is,
writes `docs/SPEC.md` and `docs/TECH_STACK.md` for you to confirm, and sets up the checks.

The default tools in `docs/agents/CHECKS.md` are for a TypeScript and React frontend with
a Python backend. For another stack, the agent sets up the equivalent checks and confirms
the tools with you.

## Versions

The version of the template is the date at the top of `AGENTS.md`, and each version has a
git tag of the same name in this repo. A project keeps the line, so it shows which version
the project started from. When the template changes, update the date and add the tag.
