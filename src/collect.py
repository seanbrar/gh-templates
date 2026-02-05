"""
Step 2: Collect repository content via GitHub GraphQL API.

Fetches metadata and documentation files in batched queries.
Applies quality filtering and saves qualified files to type-specific directories.

Usage: uv run python -m src.collect
Input:  data/bq_pr_templates.csv (optional, uses test repos if missing)
Output: data/pr_templates/, data/issue_templates/, data/contributing/, data/readmes/
        data/collection_manifest.csv, data/collection_failed.csv
"""

import csv
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import requests
from tqdm import tqdm

from .config import (
    BQ_REPOS_CSV,
    COLLECTION_FAILED,
    COLLECTION_MANIFEST,
    COLLECTION_PROGRESS,
    CONTRIBUTING_DIR,
    GITHUB_TOKEN,
    ISSUE_TEMPLATES_DIR,
    PR_TEMPLATES_DIR,
    READMES_DIR,
    make_repo_slug,
    require,
)

require("GITHUB_TOKEN")

# =============================================================================
# CONSTANTS
# =============================================================================
GITHUB_API_URL = "https://api.github.com/graphql"
BATCH_SIZE = 40  # 75+ causes 502 errors occasionally
# Delay between requests. Higher values reduce 403 secondary rate limit errors.
# Runtime tradeoff: 0.75s → ~4h for 36k repos, 1.0s → ~5.3h (+33%)
RATE_LIMIT_DELAY = 1.0

# Quality thresholds
MIN_STARS = 100
MIN_WATCHERS = 10
MIN_FORKS = 20


def classify_collection_error(err: Exception) -> str:
    """
    Classify collection failures as transient/permanent/unknown.

    Policy: unknown errors are treated as retryable to avoid silent data loss.
    """
    text = str(err).lower()
    transient_markers = (
        "timeout",
        "timed out",
        "rate limit",
        "429",
        "500",
        "502",
        "503",
        "504",
        "temporar",
        "connection reset",
        "connection aborted",
        "network",
    )
    permanent_markers = (
        "not found",
        "404",
        "forbidden",
        "permission",
        "unauthorized",
        "bad request",
        "invalid",
        "schema",
        "validation",
    )

    if any(marker in text for marker in transient_markers):
        return "transient"
    if any(marker in text for marker in permanent_markers):
        return "permanent"
    return "unknown"


# =============================================================================
# DATA CLASSES
# =============================================================================
@dataclass
class RepoInput:
    """Repository identifier with optional BigQuery path hint."""

    owner: str
    name: str
    bq_path: str | None = None

    @classmethod
    def from_repo_name(cls, repo_name: str, path: str | None = None):
        owner, name = repo_name.split("/", 1)
        return cls(owner=owner, name=name, bq_path=path)

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.name}"

    @property
    def slug(self) -> str:
        return make_repo_slug(self.owner, self.name)


@dataclass
class RepoResult:
    """Collection result for a single repository."""

    owner: str
    name: str
    stars: int = 0
    forks: int = 0
    watchers: int = 0
    persisted_pr_count: int = 0
    pr_templates: list[dict] = field(default_factory=list)
    issue_templates: list[dict] = field(default_factory=list)
    contributing: str | None = None
    readme: str | None = None
    error: str | None = None

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.name}"

    @property
    def slug(self) -> str:
        return make_repo_slug(self.owner, self.name)

    @property
    def pr_count(self) -> int:
        """Canonical PR template count for manifests."""
        return len(self.pr_templates) if self.pr_templates else self.persisted_pr_count

    @property
    def qualified(self) -> bool:
        """Meets quality filter: Stars >= 100 AND (Watchers >= 10 OR Forks >= 20)."""
        if self.error:
            return False
        return self.stars >= MIN_STARS and (self.watchers >= MIN_WATCHERS or self.forks >= MIN_FORKS)


# =============================================================================
# GRAPHQL
# =============================================================================
def run_query(query: str, variables: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Execute GraphQL query with retries. Returns (json_data, headers)."""
    headers = {"Authorization": f"Bearer {GITHUB_TOKEN}"}

    for attempt in range(3):
        try:
            response = requests.post(
                GITHUB_API_URL,
                json={"query": query, "variables": variables},
                headers=headers,
                timeout=30,
            )
            response.raise_for_status()
            result = response.json()

            if "errors" in result and "data" not in result:
                raise ValueError(f"GraphQL Error: {result['errors']}")
            return result, response.headers

        except requests.exceptions.RequestException as e:
            if attempt < 2:
                wait = 2**attempt
                # Use tqdm.write if available to avoid breaking progress bars, 
                # but since this function doesn't know about the pbar, 
                # we'll stick to print, which might momentarily disrupt the bar (acceptable).
                print(f"\n  Retry {attempt + 1}/3 after {wait}s: {e}")
                time.sleep(wait)
            else:
                raise

    raise Exception("Query failed after 3 attempts")


def build_batch_query(repos: list[RepoInput]) -> tuple[str, dict[str, Any]]:
    """Build batched GraphQL query for multiple repos."""
    fragment = """
    fragment RepoFields on Repository {
        stargazerCount
        forkCount
        watchers { totalCount }
        pullRequestTemplates { filename body }
        issueTemplates { name filename body }
        contributingGuidelines { body }
        readme: object(expression: "HEAD:README.md") {
            ... on Blob { text }
        }
    }
    """

    alias_queries = []
    variables = {}

    for i, repo in enumerate(repos):
        alias_queries.append(
            f"repo{i}: repository(owner: $owner{i}, name: $name{i}) {{ ...RepoFields }}"
        )
        variables[f"owner{i}"] = repo.owner
        variables[f"name{i}"] = repo.name

        # Fallback query using BigQuery path hint
        if repo.bq_path:
            escaped_path = repo.bq_path.replace('"', '\\"')
            alias_queries.append(
                f'repo{i}_fb: repository(owner: $owner{i}, name: $name{i}) {{\n'
                f'  prFallback: object(expression: "HEAD:{escaped_path}") {{\n'
                f"    ... on Blob {{ text }}\n"
                f"  }}\n"
                f"}}"
            )

    var_defs = ", ".join(f"$owner{i}: String!, $name{i}: String!" for i in range(len(repos)))
    query = f"{fragment}\n\nquery BatchFetch({var_defs}) {{\n  " + "\n  ".join(alias_queries) + "\n}"

    return query, variables


def parse_batch_results(data: dict[str, Any], repos: list[RepoInput]) -> list[RepoResult]:
    """Parse GraphQL response into RepoResult objects."""
    results = []

    for i, repo in enumerate(repos):
        repo_data = data.get(f"repo{i}")
        fallback_data = data.get(f"repo{i}_fb")

        if repo_data is None:
            results.append(RepoResult(owner=repo.owner, name=repo.name, error="not_accessible"))
            continue

        stars = repo_data.get("stargazerCount", 0)
        forks = repo_data.get("forkCount", 0)
        watchers = (repo_data.get("watchers") or {}).get("totalCount", 0)

        # PR templates: specialized field first, then fallback
        pr_templates = []
        for t in repo_data.get("pullRequestTemplates") or []:
            if t.get("body"):
                pr_templates.append({"filename": t["filename"], "body": t["body"]})

        if not pr_templates and fallback_data:
            fb_obj = fallback_data.get("prFallback")
            if fb_obj and fb_obj.get("text"):
                filename = Path(repo.bq_path).name if repo.bq_path else "PULL_REQUEST_TEMPLATE.md"
                pr_templates.append({"filename": filename, "body": fb_obj["text"]})

        # Issue templates
        issue_templates = []
        for t in repo_data.get("issueTemplates") or []:
            if t.get("body"):
                issue_templates.append({
                    "filename": t.get("filename") or t.get("name") or "unknown.md",
                    "body": t["body"],
                })

        # Contributing and README
        contrib_obj = repo_data.get("contributingGuidelines")
        readme_obj = repo_data.get("readme")

        results.append(
            RepoResult(
                owner=repo.owner,
                name=repo.name,
                stars=stars,
                forks=forks,
                watchers=watchers,
                pr_templates=pr_templates,
                issue_templates=issue_templates,
                contributing=contrib_obj.get("body") if contrib_obj else None,
                readme=readme_obj.get("text") if readme_obj else None,
            )
        )

    return results


# =============================================================================
# FILE I/O
# =============================================================================
def save_file(directory: Path, repo_slug: str, filename: str, content: str) -> Path:
    """Save content to file."""
    safe_name = sanitize_filename(filename)
    path = directory / f"{repo_slug}__{safe_name}"
    path.write_text(content, encoding="utf-8")
    return path


def sanitize_filename(filename: str) -> str:
    """Prevent path traversal and nested paths from API filenames."""
    filename = filename.replace("\\", "/")
    parts = [p for p in filename.split("/") if p not in ("", ".", "..")]
    if not parts:
        return "unknown.md"
    return "__".join(parts)


def save_results(results: list[RepoResult]) -> dict[str, int]:
    """Save qualified results to disk. Returns counts by type."""
    counts = {"pr_templates": 0, "issue_templates": 0, "contributing": 0, "readmes": 0}

    for r in results:
        if not r.qualified:
            continue

        for i, t in enumerate(r.pr_templates):
            if t.get("body"):
                base_filename = t["filename"]
                if i > 0:
                    # Insert index before extension: foo.md -> foo_1.md
                    stem, _, ext = base_filename.rpartition(".")
                    if stem:
                        base_filename = f"{stem}_{i}.{ext}"
                    else:
                        base_filename = f"{base_filename}_{i}"
                save_file(PR_TEMPLATES_DIR, r.slug, base_filename, t["body"])
                counts["pr_templates"] += 1

        for i, t in enumerate(r.issue_templates):
            if t.get("body"):
                base_filename = t["filename"]
                if i > 0:
                    stem, _, ext = base_filename.rpartition(".")
                    if stem:
                        base_filename = f"{stem}_{i}.{ext}"
                    else:
                        base_filename = f"{base_filename}_{i}"
                save_file(ISSUE_TEMPLATES_DIR, r.slug, base_filename, t["body"])
                counts["issue_templates"] += 1

        if r.contributing:
            save_file(CONTRIBUTING_DIR, r.slug, "CONTRIBUTING.md", r.contributing)
            counts["contributing"] += 1

        if r.readme:
            save_file(READMES_DIR, r.slug, "README.md", r.readme)
            counts["readmes"] += 1

    return counts


def write_manifest(results: list[RepoResult]) -> None:
    """Write collection manifest."""
    with open(COLLECTION_MANIFEST, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["repo", "stars", "forks", "watchers", "qualified", "pr_count", "error"])
        for r in results:
            writer.writerow([r.full_name, r.stars, r.forks, r.watchers, r.qualified, r.pr_count, r.error or ""])


def write_failures(results: list[RepoResult]) -> None:
    """Write failed repos to CSV."""
    failed = [r for r in results if r.error]
    # Always rewrite so stale failures from prior runs do not linger.
    with open(COLLECTION_FAILED, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["repo", "error"])
        for r in failed:
            writer.writerow([r.full_name, r.error])


def load_existing_manifest() -> list[RepoResult]:
    """Load prior manifest rows so resumed runs do not drop earlier results."""
    if not COLLECTION_MANIFEST.exists():
        return []

    existing: list[RepoResult] = []
    with open(COLLECTION_MANIFEST, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            repo = row.get("repo", "")
            if "/" not in repo:
                continue
            owner, name = repo.split("/", 1)
            existing.append(
                RepoResult(
                    owner=owner,
                    name=name,
                    stars=int(row.get("stars") or 0),
                    forks=int(row.get("forks") or 0),
                    watchers=int(row.get("watchers") or 0),
                    persisted_pr_count=int(row.get("pr_count") or 0),
                    error=row.get("error") or None,
                )
            )
    return existing


def merge_results(existing: list[RepoResult], current: list[RepoResult]) -> list[RepoResult]:
    """Merge results by repo name, preferring current-run entries."""
    merged = {r.full_name: r for r in existing}
    for r in current:
        merged[r.full_name] = r
    return list(merged.values())


def persist_state(existing: list[RepoResult], current: list[RepoResult]) -> list[RepoResult]:
    """Persist merged manifest/failures for crash-safe resumability."""
    merged = merge_results(existing, current)
    write_manifest(merged)
    write_failures(merged)
    return merged


# =============================================================================
# MAIN
# =============================================================================
def collect(repos: list[RepoInput], batch_size: int = BATCH_SIZE) -> dict[str, Any]:
    """Process repos in batches. Returns summary statistics."""
    for d in [PR_TEMPLATES_DIR, ISSUE_TEMPLATES_DIR, CONTRIBUTING_DIR, READMES_DIR]:
        d.mkdir(parents=True, exist_ok=True)

    # Load processed repos for resumability
    processed_slugs = set()
    if COLLECTION_PROGRESS.exists():
        processed_slugs = set(COLLECTION_PROGRESS.read_text().splitlines())
    
    # Filter out already processed repos
    initial_total = len(repos)
    repos_to_process = [r for r in repos if r.slug not in processed_slugs]
    skipped_count = initial_total - len(repos_to_process)

    print(f"Total repos: {initial_total}")
    print(f"Already processed: {skipped_count}")
    print(f"Remaining: {len(repos_to_process)}")
    print(f"Batch size: {batch_size}")
    print("-" * 60)

    total_counts = {"pr_templates": 0, "issue_templates": 0, "contributing": 0, "readmes": 0}
    qualified_count = 0
    failed_count = 0
    all_results: list[RepoResult] = []
    existing_results = load_existing_manifest()

    if not repos_to_process:
        print("All repositories processed.")
        cumulative_qualified = sum(1 for r in existing_results if r.qualified)
        cumulative_failed = sum(1 for r in existing_results if r.error)
        return {
            "total": initial_total,
            "qualified": cumulative_qualified,
            "failed": cumulative_failed,
            "counts": total_counts,
        }

    # Open progress file in append mode
    with open(COLLECTION_PROGRESS, "a") as progress_file:
        
        # Initialize tqdm with total=initial_total and initial=skipped_count
        # so the bar reflects true overall progress
        pbar = tqdm(total=initial_total, initial=skipped_count, unit="repo")
        
        for batch_start in range(0, len(repos_to_process), batch_size):
            batch = repos_to_process[batch_start : batch_start + batch_size]
            
            try:
                query, variables = build_batch_query(batch)
                
                # Update description to show current batch activity
                pbar.set_description("Processing")
                
                response_json, headers = run_query(query, variables)
                
                # Metrics
                rate_limit = headers.get("X-RateLimit-Remaining", "?")
                
                data = response_json.get("data") or {}
                results = parse_batch_results(data, batch)
                counts = save_results(results)

                for k, v in counts.items():
                    total_counts[k] += v

                batch_qualified = sum(1 for r in results if r.qualified)
                batch_failed = sum(1 for r in results if r.error)
                qualified_count += batch_qualified
                failed_count += batch_failed
                all_results.extend(results)

                # Persist manifest/failures before progress markers to keep resume state consistent.
                persist_state(existing_results, all_results)

                # Save progress after state is persisted.
                for r in batch:
                    progress_file.write(f"{r.slug}\n")
                progress_file.flush()

                # Update progress bar
                pbar.update(len(batch))
                
                # Update postfix stats
                pbar.set_postfix({
                    "limit": rate_limit,
                    "qual": qualified_count,
                    "fail": failed_count,
                    "pr": total_counts["pr_templates"]
                })

            except Exception as e:
                pbar.write(f"BATCH ERROR: {e}")
                # Fallback to per-repo collection so one bad repo does not poison a whole batch.
                for repo in batch:
                    should_mark_processed = True
                    try:
                        query, variables = build_batch_query([repo])
                        response_json, _ = run_query(query, variables)
                        data = response_json.get("data") or {}
                        results = parse_batch_results(data, [repo])
                        counts = save_results(results)
                        for k, v in counts.items():
                            total_counts[k] += v

                        result = results[0]
                        all_results.append(result)
                        if result.qualified:
                            qualified_count += 1
                        if result.error:
                            failed_count += 1
                    except Exception as repo_error:
                        error_class = classify_collection_error(repo_error)
                        reason = {
                            "transient": "transient_repo_error",
                            "permanent": "repo_error",
                            "unknown": "unknown_repo_error",
                        }[error_class]
                        all_results.append(
                            RepoResult(
                                owner=repo.owner,
                                name=repo.name,
                                error=f"{reason}: {repo_error}",
                            )
                        )
                        failed_count += 1
                        if error_class != "permanent":
                            # Keep transient/unknown failures retryable in resumed runs.
                            should_mark_processed = False
                    finally:
                        persist_state(existing_results, all_results)
                        if should_mark_processed:
                            progress_file.write(f"{repo.slug}\n")
                            progress_file.flush()
                        pbar.update(1)

            if batch_start + batch_size < len(repos_to_process):
                time.sleep(RATE_LIMIT_DELAY)
        
        pbar.close()

    merged_results = persist_state(existing_results, all_results)

    cumulative_qualified = sum(1 for r in merged_results if r.qualified)
    cumulative_failed = sum(1 for r in merged_results if r.error)

    print("-" * 60)
    print(f"Complete (this run): {qualified_count} qualified, {failed_count} failed")
    print(f"Complete (cumulative): {cumulative_qualified} qualified, {cumulative_failed} failed")
    for k, v in total_counts.items():
        print(f"  {k}: {v}")

    return {
        "total": initial_total,
        "qualified": cumulative_qualified,
        "failed": cumulative_failed,
        "counts": total_counts,
    }


def load_repos_from_csv(csv_path: Path) -> list[RepoInput]:
    """Load repos from BigQuery export CSV."""
    repos_by_name: dict[str, RepoInput] = {}
    with open(csv_path, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            repo_name = row.get("repo_name", "").strip()
            if "/" not in repo_name:
                continue

            path = row.get("path")
            existing = repos_by_name.get(repo_name)
            if existing is None:
                repos_by_name[repo_name] = RepoInput.from_repo_name(repo_name, path)
            elif not existing.bq_path and path:
                # Keep the first non-empty path hint for fallback template fetches.
                existing.bq_path = path
    return list(repos_by_name.values())


if __name__ == "__main__":
    if not BQ_REPOS_CSV.exists():
        raise SystemExit(f"Input CSV not found: {BQ_REPOS_CSV}. Run fetch_repos.py first.")

    repos = load_repos_from_csv(BQ_REPOS_CSV)
    print(f"Loaded {len(repos)} repos from {BQ_REPOS_CSV}")

    collect(repos)
