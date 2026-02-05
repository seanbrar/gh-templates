# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

gh-templates is a research project that analyzes PR template patterns across ~3,000 high-quality open source repositories. It collects templates from GitHub, extracts structured features using Gemini LLM, and produces statistical analysis and evidence-based recommendations for PR template design.

## Development Commands

```bash
# Install dependencies
uv sync

# Run pipeline stages individually (must run in order for first-time data generation)
uv run python -m src.fetch_repos       # Stage 1: BigQuery repo discovery
uv run python -m src.collect           # Stage 2: GitHub GraphQL collection
uv run python -m src.clean             # Stage 3: Deduplication & filtering
uv run python -m src.extract           # Stage 4: Async LLM feature extraction
uv run python -m src.normalize         # Stage 5: Checklist topic normalization
uv run python -m src.analyze           # Stage 6: Statistical analysis
uv run python -m src.synthesize        # Stage 7: Recommendations & exemplars

# Linting and type checking
ruff check src/
ruff format src/
mypy src/
```

No formal test suite exists. Testing is manual via scripts in `scripts/`.

## Architecture

Seven-stage sequential data pipeline where each stage reads the previous stage's output:

1. **fetch_repos** → queries BigQuery `github_repos.files` → `data/bq_pr_templates.csv`
2. **collect** → batched GitHub GraphQL (batch=40, 1s delay) with quality filter (≥100 stars AND ≥10 watchers or ≥20 forks) → `data/pr_templates/` + manifests
3. **clean** → SHA-256 dedup, ≥200 byte minimum, UTF-8 validation → `data/pr_templates_clean/`
4. **extract** → async Gemini (`gemini-2.5-flash-lite-preview-09-2025`, 40 workers, temp=0) → `data/features.jsonl`
5. **normalize** → regex mapping of free-form `checklist_topics` to ~30 canonical categories → `data/features_normalized.jsonl`
6. **analyze** → prevalence stats, fork-tier stratification, phi/point-biserial correlations with FDR correction → `data/analysis/`
7. **synthesize** → prevalence-based categorization (must_have ≥70% in tier4, etc.) + exemplar selection by archetype → `data/analysis/recommendations.json`, `exemplars.json`

All stages are resumable (track progress in files like `collection_progress.txt`, `processed_filenames.txt`) and classify errors as transient vs. permanent.

## Key Design Decisions

- **`src/config.py`** centralizes all paths, env var access, and helper functions (`make_repo_slug`/`parse_repo_slug` use `owner:name` format). Always use these instead of constructing paths manually.
- **`src/schema.py`** defines `PRTemplateFeatures` as a Pydantic model with bounded enums (`tone`, `friction_level`, `specificity`) and 11 boolean content-category fields. This schema is what the LLM extracts into.
- **Data lives in `data/`** (gitignored). Pipeline outputs are CSVs, JSONL, and JSON files.
- **Fork tiers** are the stratification axis: tier1 (10-49 forks), tier2 (50-199), tier3 (200-999), tier4 (1000+).

## Environment Variables

Defined in `.env` (see `.env.example`): `BQ_PROJECT`, `GITHUB_TOKEN`, `GEMINI_API_KEY`.
