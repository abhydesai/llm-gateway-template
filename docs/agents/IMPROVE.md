# Improve

Run this after the review fixes and before the merge.

1. Look at what went wrong on this change: the review's findings, what the person
   corrected and what the checks caught.
2. Compare each mistake with the log at the end of this file.
   - If it is not in the log, add it as one line.
   - If it is in the log, it has happened twice. Add the correction to `AGENTS.md`, or
     suggest a change to `docs/agents/STANDARDS.md` for the person to make. The review
     reads `STANDARDS.md` and does not read `AGENTS.md`. If a tool can catch it, add it to
     the checks instead. Then remove its line from the log.
3. Remove any instruction that is out of date. Don't remove or weaken a check; ask first,
   as `docs/agents/CHECKS.md` says.
4. Improve this file, so that the next round makes a better change. Keep this as the last
   step.

## Mistakes seen once

Add one line per mistake at the end: the date and what went wrong.

- 2026-12-04: a number read from JSON was accepted without a check for `NaN`, infinity
  or a value too large to convert.
- 2026-12-04: the status in the README and the changelog was not updated in the change
  that built a part.
- 2026-12-04: a fix was made away from the code the review had flagged, with no comment
  there giving the reason, and the next review round flagged the same code again.
- 2026-12-04: a request header was read as one value, so a second header of the same
  name was not seen.
- 2026-12-04: a handler that replaced the framework's error answer dropped the headers
  that answer carried, here `Allow` on a 405.
- 2026-12-04: a comment and a sentence in the docs were left as they were when the
  change made them untrue: a comment on the clock, and "every request" writes a usage
  record.
