"""
Centralized configuration for gh-templates.

Environment variables are loaded from .env file.
All paths are defined here to ensure consistency across modules.
"""

import os
from pathlib import Path
from urllib.parse import quote, unquote

from dotenv import load_dotenv

load_dotenv()

# =============================================================================
# ENVIRONMENT VARIABLES
# =============================================================================
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
BQ_PROJECT = os.getenv("BQ_PROJECT")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# =============================================================================
# PATHS
# =============================================================================
PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"
QUERIES_DIR = PROJECT_ROOT / "queries"

# Pipeline stage directories
PR_TEMPLATES_DIR = DATA_DIR / "pr_templates"
PR_TEMPLATES_CLEAN_DIR = DATA_DIR / "pr_templates_clean"
ISSUE_TEMPLATES_DIR = DATA_DIR / "issue_templates"
CONTRIBUTING_DIR = DATA_DIR / "contributing"
READMES_DIR = DATA_DIR / "readmes"

# Pipeline output files
BQ_REPOS_CSV = DATA_DIR / "bq_pr_templates.csv"
COLLECTION_MANIFEST = DATA_DIR / "collection_manifest.csv"
COLLECTION_FAILED = DATA_DIR / "collection_failed.csv"
CLEAN_MANIFEST = DATA_DIR / "clean_manifest.csv"
DUPLICATES_LOG = DATA_DIR / "duplicates_log.csv"
FEATURES_OUTPUT = DATA_DIR / "features.jsonl"
FEATURES_NORMALIZED = DATA_DIR / "features_normalized.jsonl"
PROCESSED_LOG = DATA_DIR / "processed_filenames.txt"
EXTRACTION_FAILED_LOG = DATA_DIR / "extraction_failed.csv"
COLLECTION_PROGRESS = DATA_DIR / "collection_progress.txt"

# Analysis outputs
ANALYSIS_DIR = DATA_DIR / "analysis"

# =============================================================================
# VALIDATION
# =============================================================================
def require(*names: str) -> None:
    """Validate that required environment variables are set."""
    missing = [n for n in names if not globals().get(n)]
    if missing:
        raise ValueError(f"Missing required environment variables: {', '.join(missing)}")


# =============================================================================
# REPO SLUG HELPERS
# =============================================================================
_REPO_SLUG_DELIM = ":"


def make_repo_slug(owner: str, name: str) -> str:
    """Build a reversible, filesystem-safe repo slug."""
    return f"{quote(owner, safe='')}{_REPO_SLUG_DELIM}{quote(name, safe='')}"


def parse_repo_slug(slug: str) -> tuple[str, str] | None:
    """Parse a repo slug into (owner, name). Returns None if invalid."""
    if _REPO_SLUG_DELIM not in slug:
        return None
    owner_enc, name_enc = slug.split(_REPO_SLUG_DELIM, 1)
    return unquote(owner_enc), unquote(name_enc)


def parse_repo_from_filename(filename: str, fallback_to_slug: bool = False) -> str:
    """
    Extract owner/repo from '<repo_slug>__<file>' names.

    If parsing fails, returns the original slug when fallback_to_slug=True,
    otherwise returns an empty string.
    """
    slug = filename.split("__", 1)[0]
    parsed = parse_repo_slug(slug)
    if not parsed:
        return slug if fallback_to_slug else ""
    owner, repo = parsed
    return f"{owner}/{repo}"


# =============================================================================
# DATA LOADING
# =============================================================================
def load_normalized_features() -> list[dict]:
    """Load normalized features from JSONL."""
    import json

    records = []
    skipped_invalid = 0
    with open(FEATURES_NORMALIZED) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                skipped_invalid += 1
    if skipped_invalid:
        print(f"Warning: skipped {skipped_invalid} invalid JSONL lines in {FEATURES_NORMALIZED}")
    return records
