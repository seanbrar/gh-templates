# PR Template Synthesis Prompt

You are helping me improve the pull request template for my open-source Python library. I've analyzed 3,746 PR templates from popular GitHub repositories (all with ≥100 stars, median 971 stars / 234 forks) and extracted structural patterns. Use the findings below and the exemplar templates to draft an improved PR template.

## Aggregate Findings

### What templates ask for (% of templates that include this feature)

| Feature | Overall | Top-tier projects (1000+ forks) |
|---------|---------|-------------------------------|
| Description of changes | 78% | 78% |
| Checklist | 75% | 74% |
| Related issues | 69% | 72% |
| Testing evidence | 69% | 68% |
| Placeholder/guidance text | 61% | 66% |
| Documentation reminder | 47% | 44% |
| Motivation / context | 43% | 44% |
| Change type classification | 26% | 24% |
| Breaking changes | 20% | 16% |

### Typical template shape

- Median: 75 words, 3 sections, 4 checklist items
- Two-thirds are medium friction (2–5 min to complete), 30% low friction
- 84% neutral tone, 56% project-specific

### Top checklist topics (% of all templates)

1. Documentation updated — 37%
2. Tests added — 36%
3. Tests pass — 26%
4. Code style followed — 19%
5. Issue linked — 16%
6. Contributor guidelines read — 16%
7. PR format / commit hygiene — 14%
8. Changelog updated — 13%

## Exemplar Templates

Six templates from top-tier projects, selected for diversity of approach.

### 1. microsoft/vscode (181K stars, 38K forks) — Ultra-minimal

```markdown
<!-- Thank you for submitting a Pull Request. Please:
* Read our Pull Request guidelines:
  https://github.com/microsoft/vscode/wiki/How-to-Contribute#pull-requests
* Associate an issue with the Pull Request.
* Ensure that the code is up-to-date with the `main` branch.
* Include a description of the proposed changes and how to test them.
-->
```

### 2. facebook/react (243K stars, 50K forks) — Opinionated minimal

```markdown
<!--
  Thanks for submitting a pull request!
  We appreciate you spending the time to work on these changes. Please provide enough
  information so that others can review your pull request.

  Before submitting a pull request, please make sure the following is done:

  1. Fork the repository and create your branch from `main`.
  2. Run `yarn` in the repository root.
  3. If you've fixed a bug or added code that should be tested, add tests!
  4. Ensure the test suite passes (`yarn test`).
  5. Run `yarn test --prod` to test in the production environment.
  6. Format your code with prettier (`yarn prettier`).
  7. Make sure your code lints (`yarn lint`).
  8. Run the Flow type checks (`yarn flow`).
  9. If you haven't already, complete the CLA.

  Learn more about contributing: https://reactjs.org/docs/how-to-contribute.html
-->

## Summary

## How did you test this change?
```

### 3. twbs/bootstrap (174K stars, 79K forks) — Balanced

```markdown
### Description

<!-- Describe your changes in detail -->

### Motivation & Context

<!-- Why is this change required? What problem does it solve? -->

### Type of changes

- [ ] Bug fix (non-breaking change which fixes an issue)
- [ ] New feature (non-breaking change which adds functionality)
- [ ] Refactoring (non-breaking change)
- [ ] Breaking change (fix or feature that would change existing functionality)

### Checklist

- [ ] I have read the contributing guidelines
- [ ] My code follows the code style of the project (using `npm run lint`)
- [ ] My change introduces changes to the documentation
- [ ] I have updated the documentation accordingly
- [ ] I have added tests to cover my changes
- [ ] All new and existing tests passed

### Related issues
```

### 4. tomav/docker-mailserver (18K stars, 2K forks) — Clean balanced + changelog

```markdown
# Description

<!--
  Include a summary of the change.
  Please also include relevant motivation and context.
-->

Fixes #

## Type of change

- [ ] Bug fix (non-breaking change which fixes an issue)
- [ ] New feature (non-breaking change which adds functionality)
- [ ] Improvement (non-breaking change that does improve existing functionality)
- [ ] Breaking change (fix or feature that would cause existing functionality to not work as expected)
- [ ] This change requires a documentation update

## Checklist

- [ ] My code follows the style guidelines of this project
- [ ] I have performed a self-review of my code
- [ ] I have commented my code, particularly in hard-to-understand areas
- [ ] I have made corresponding changes to the documentation
- [ ] If necessary, I have added tests that prove my fix is effective or that my feature works
- [ ] New and existing unit tests pass locally with my changes
- [ ] I have added information about changes made in this PR to CHANGELOG.md
```

### 5. kamilmysliwiec/nest (74K stars, 8K forks) — Structured comprehensive

```markdown
## PR Checklist

- [ ] The commit message follows our guidelines
- [ ] Tests for the changes have been added (for bug fixes / features)
- [ ] Docs have been added / updated (for bug fixes / features)

## PR Type

- [ ] Bugfix
- [ ] Feature
- [ ] Code style update (formatting, local variables)
- [ ] Refactoring (no functional changes, no api changes)
- [ ] Build related changes
- [ ] CI related changes
- [ ] Documentation content changes
- [ ] Other... Please describe:

## What is the current behavior?

Issue Number: N/A

## What is the new behavior?

## Does this PR introduce a breaking change?

- [ ] Yes
- [ ] No
```

### 6. deepchem/deepchem (6.5K stars, 2K forks) — Python-specific, CI-heavy

```markdown
## Description

Fix #(issue)

## Type of change

- [ ] Bug fix (non-breaking change which fixes an issue)
- [ ] New feature (non-breaking change which adds functionality)
- [ ] Breaking change (fix or feature that would cause existing functionality to not work as expected)
- [ ] Documentations (modification for documents)

## Checklist

- [ ] My code follows the style guidelines of this project
  - [ ] Run `yapf -i <modified file>` and check no errors (yapf version must be 0.32.0)
  - [ ] Run `mypy -p deepchem` and check no errors
  - [ ] Run `flake8 <modified file> --count` and check no errors
  - [ ] Run `python -m doctest <modified file>` and check no errors
- [ ] I have performed a self-review of my own code
- [ ] I have commented my code, particularly in hard-to-understand areas
- [ ] I have made corresponding changes to the documentation
- [ ] I have added tests that prove my fix is effective or that my feature works
- [ ] New unit tests pass locally with my changes
- [ ] I have checked my code and corrected any misspellings
```

## My Current Template

See the attached file `POLLUX_PULL_REQUEST_TEMPLATE.md`.

## My Project Context

**Project:** Pollux (v0.9.0, pre-1.0) — a Python library for multimodal orchestration on LLM APIs. Provides source patterns, context caching, and an async pipeline for analyzing text, PDFs, images, videos, and YouTube URLs. MIT license. Originated as a GSoC 2025 project with Google DeepMind.

**Maintainer situation:** Solo maintainer. The project is public but has no external contributors yet. I want the template to be low-friction for myself (I fill this out for most PRs) but clear enough that a newcomer could follow it without asking questions.

**Quality gates:** `make check` runs ruff format, ruff lint, mypy --strict, and pytest. CI runs these on every push and PR. The project uses conventional commits and python-semantic-release for versioning.

**What exists:** Contributing guide at docs site. Changelog maintained. MkDocs documentation.

## Request

Draft an improved PR template for Pollux. Specifically:

1. **The template itself** — valid GitHub PR template markdown, ready to use.
2. **Per-section rationale** — for each section or checklist item, briefly cite which finding supports its inclusion. Reference the data (e.g., "78% of top-tier projects include this") or a specific exemplar pattern.
3. **What I'm skipping and why** — explicitly list features from the findings that I am _not_ including, with a brief justification tied to my context (solo maintainer, low PR volume, existing CI coverage, pre-1.0 stage).
4. **What I'm changing from my current template** — a brief diff summary: what was added, removed, or reworded, and why.

Design constraints:
- **Low friction first.** I fill this out myself 90%+ of the time. Every required field must earn its place.
- **Graceful for newcomers.** A first-time contributor should understand what's expected without reading a separate document, but the template shouldn't be intimidating.
- **No decorative sections.** If CI already enforces something (linting, type checking), a checklist item reminding me to run it is noise. Checklist items should cover things that require human judgment.
- **Neutral tone, concise.** Match the 84% baseline. No emojis, no "thanks for contributing!" preamble.
