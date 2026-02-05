# PR Template Design Rationale

## Per-section rationale

### Summary
Retained from the original template. 78% of all templates and 78% of top-tier projects include a description section — it's the single most common feature. Motivation/context (43% prevalence) is folded into this section via guidance text ("and why?") rather than a standalone heading. This mirrors React's single `## Summary` approach and avoids a second free-text field that a solo maintainer would find redundant. Bootstrap and docker-mailserver separate description from motivation, but that makes more sense for teams where the "why" genuinely isn't obvious to reviewers.

### Related issue
Added. 69% overall / 72% of top-tier projects link issues. The original template didn't prompt for this. Even as a solo maintainer, linking issues creates traceability for the changelog and for `python-semantic-release`. The closing-keyword hint ("Closes #123") means GitHub auto-closes issues on merge — a small friction reduction. The "None" escape valve keeps it low-friction for quick refactors or chores that don't have a tracking issue.

### Test plan
Added. 69% of templates ask for testing evidence, and both React (`## How did you test this change?`) and NestJS (`## What is the new behavior?`) prompt for this. The original checklist item "Tests (if any) provide signal, not just coverage" captured the right philosophy but didn't ask *what* was tested. A free-text section forces the author to articulate their verification strategy, which is more useful than a checkbox — especially pre-1.0 when test coverage is still being built out. The "N/A — docs-only change" example normalizes skipping it when appropriate.

### Notes
Retained from the original template. This is the escape valve for design context, trade-offs, and future-self notes. Keeping it optional and last means it doesn't slow down simple PRs.

### Checklist

| Item | Justification |
|------|---------------|
| **PR title follows conventional commits** | Retained. 14% of templates check PR/commit format. Critical for `python-semantic-release` — a bad title means a bad version bump. Human judgment required; CI can lint format but can't judge whether `feat` vs `fix` is semantically correct. |
| **`make check` passes** | Retained. 26% of templates include "tests pass." Even though CI enforces this, checking locally before pushing saves CI minutes and catches failures early. One line, minimal friction, high signal. |
| **Tests cover meaningful cases, not just the happy path** | Reworded from "provide signal, not just coverage." Same philosophy, slightly more actionable. 36% of templates ask for tests added. This is a judgment call CI can't make. |
| **Docs updated (if public API or user-facing behavior changes)** | Added. 37% of templates — the single most common checklist item — remind about docs. Scoped with a conditional ("if this changes public API") so it doesn't nag on internal refactors. Important pre-1.0 when API surface is still shifting and docs can easily drift. |

## What was skipped and why

| Feature | Prevalence | Why excluded |
|---------|-----------|--------------|
| **Change type classification** (bug/feature/breaking) | 26% overall | Conventional commit titles already encode this (`fix:`, `feat:`, `feat!:`). Adding a second classification mechanism is redundant and risks disagreement between the two. |
| **Breaking changes section** | 20% overall | Covered by the `!` suffix in conventional commits. A separate section would be warranted post-1.0 with a stable API; pre-1.0, breaking changes are expected and frequent. |
| **"Thanks for contributing!" preamble** | Common pattern | With no external contributors yet, it's premature. Easy to add later when the community grows. |
| **Code style / linting checklist items** | 19% overall | `make check` already runs ruff format + ruff lint + mypy --strict. A separate checkbox is pure noise when CI is authoritative. |
| **Self-review checklist item** | ~5% overall | Good practice, but as a solo maintainer, there is no other reviewer. This becomes meaningful with team members. |
| **Contributor guidelines / CLA reminder** | 16% overall | No CLA. Contributing guide is linked from the conventional commits checklist item. A separate checkbox is bureaucratic for a pre-1.0 project with no contributors. |
| **Changelog reminder** | 13% overall | `python-semantic-release` generates the changelog from conventional commits. Manual changelog edits would conflict with automation. |

## What changed from the original template

| Change | Before | After | Why |
|--------|--------|-------|-----|
| Added "Related issue" section | Not present | `## Related issue` with closing-keyword hint | 72% of top-tier projects include this. Enables auto-close and improves traceability. |
| Added "Test plan" section | Partially covered by checklist item | `## Test plan` with examples | Moves testing from a checkbox to a descriptive prompt. 69% of templates ask for testing evidence. |
| Reworded test checklist item | "Tests (if any) provide signal, not just coverage" | "Tests cover the meaningful cases, not just the happy path" | Slightly more concrete and actionable. Same intent. |
| Added docs checklist item | Not present | "Docs updated (if this changes public API or user-facing behavior)" | 37% of templates include this. Conditional scoping prevents noise on internal changes. |
| Summary guidance expanded | "What does this PR do? One or two sentences." | "What does this PR do and why?" | Folds motivation (43% prevalence) into the existing section without adding a new heading. |

### Template metrics

| Metric | Original | Revised | Dataset median |
|--------|----------|---------|----------------|
| Word count | ~45 | ~95 | 75 |
| Sections | 2 | 4 | 3 |
| Checklist items | 3 | 4 | 4 |
| Estimated fill time | <1 min | 1–2 min | 2–5 min |
| Friction level | Low | Low | Medium |

The revised template sits at the dataset median for structure while staying in the low-friction band for fill time.
