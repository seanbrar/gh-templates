"""
Step 6: Statistical analysis of normalized PR template features.

Computes univariate stats, stratified analysis by fork tiers,
and correlation analysis with FDR correction.

Usage: uv run python -m src.analyze
Input:  data/features_normalized.jsonl, data/collection_manifest.csv,
        data/clean_manifest.csv
Output: data/analysis/
"""

import csv
import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy import stats as scipy_stats

from .config import (
    ANALYSIS_DIR,
    CLEAN_MANIFEST,
    COLLECTION_MANIFEST,
    FEATURES_NORMALIZED,
    load_normalized_features,
    parse_repo_from_filename,
)

BOOL_FIELDS = [
    "has_checklist",
    "has_placeholder_text",
    "asks_for_description",
    "asks_for_motivation",
    "asks_for_related_issues",
    "asks_for_testing",
    "asks_for_screenshots",
    "asks_for_breaking_changes",
    "asks_for_documentation",
    "asks_for_change_type",
    "asks_for_reviewers_or_notes",
]
NUM_FIELDS = ["section_count", "estimated_word_count", "checklist_item_count"]


# =============================================================================
# DATA LOADING
# =============================================================================


def load_features() -> list[dict]:
    """Load normalized features from JSONL."""
    return load_normalized_features()

def load_manifest() -> dict[str, dict]:
    """Load repo metadata from collection manifest CSV."""
    repos = {}
    if not COLLECTION_MANIFEST.exists():
        return repos

    with open(COLLECTION_MANIFEST) as f:
        reader = csv.DictReader(f)
        for row in reader:
            repos[row["repo"]] = {
                "stars": int(row.get("stars") or 0),
                "forks": int(row.get("forks") or 0),
                "watchers": int(row.get("watchers") or 0),
            }
    return repos


def load_clean_manifest() -> dict[str, str]:
    """Map template filename to repo name from clean manifest."""
    mapping: dict[str, str] = {}
    if not CLEAN_MANIFEST.exists():
        return mapping

    with open(CLEAN_MANIFEST) as f:
        reader = csv.DictReader(f)
        for row in reader:
            filename = row.get("filename")
            repo_name = row.get("repo_name")
            if filename and repo_name and "/" in repo_name:
                mapping[filename] = repo_name
    return mapping


# =============================================================================
# STATISTICS
# =============================================================================


@dataclass
class UnivariateStats:
    """Container for univariate statistics."""

    boolean_prevalence: dict[str, float] = field(default_factory=dict)
    categorical_distributions: dict[str, dict[str, float]] = field(default_factory=dict)
    numeric_stats: dict[str, dict[str, float]] = field(default_factory=dict)
    canonical_topic_freq: dict[str, int] = field(default_factory=dict)


def compute_univariate_stats(records: list[dict]) -> UnivariateStats:
    """Compute univariate statistics for all features."""
    stats = UnivariateStats()
    n = len(records)
    if n == 0:
        return stats

    # Boolean fields
    for field_name in BOOL_FIELDS:
        count = sum(1 for r in records if r.get(field_name, False))
        stats.boolean_prevalence[field_name] = count / n if n > 0 else 0

    # Categorical fields
    cat_fields = ["tone", "friction_level", "specificity"]

    for field_name in cat_fields:
        values = [r.get(field_name) for r in records if r.get(field_name) is not None]
        counter = Counter(values)
        total = len(values)
        stats.categorical_distributions[field_name] = {k: v / total for k, v in counter.items()} if total else {}

    # Numeric fields
    for field_name in NUM_FIELDS:
        values = [r.get(field_name, 0) for r in records]
        arr = np.array(values)
        stats.numeric_stats[field_name] = {
            "mean": float(np.mean(arr)),
            "std": float(np.std(arr)),
            "median": float(np.median(arr)),
            "min": float(np.min(arr)),
            "max": float(np.max(arr)),
            "p25": float(np.percentile(arr, 25)),
            "p75": float(np.percentile(arr, 75)),
        }

    # Canonical topic frequencies
    topic_counter = Counter()
    for r in records:
        for topic in r.get("canonical_topics", []):
            topic_counter[topic] += 1

    stats.canonical_topic_freq = dict(topic_counter.most_common())

    return stats


def get_fork_tier(forks: int) -> str:
    """Assign fork tier based on count."""
    if forks < 50:
        return "tier1_10-49"
    elif forks < 200:
        return "tier2_50-199"
    elif forks < 1000:
        return "tier3_200-999"
    else:
        return "tier4_1000+"


def compute_stratified_stats(
    records: list[dict], metadata: dict[str, dict], filename_to_repo: dict[str, str]
) -> dict[str, UnivariateStats]:
    """Compute stats stratified by fork tier."""
    # Assign tiers to records
    tiered_records: dict[str, list[dict]] = {
        "tier1_10-49": [],
        "tier2_50-199": [],
        "tier3_200-999": [],
        "tier4_1000+": [],
    }

    unmapped_filenames = 0

    for r in records:
        mapped_repo = filename_to_repo.get(r["filename"])
        if not mapped_repo:
            unmapped_filenames += 1
        repo = mapped_repo or parse_repo_from_filename(r["filename"], fallback_to_slug=True)
        meta = metadata.get(repo, {})
        forks = meta.get("forks", 0)

        if forks < 10:
            continue  # Skip very small repos

        tier = get_fork_tier(forks)
        tiered_records[tier].append(r)

    print("\nRecords per tier:")
    for tier, recs in tiered_records.items():
        print(f"  {tier}: {len(recs)}")
    if unmapped_filenames:
        print(f"\nUnmapped filenames (missing in clean manifest): {unmapped_filenames}")

    # Compute stats for each tier
    return {tier: compute_univariate_stats(recs) for tier, recs in tiered_records.items()}


def phi_coefficient(x: np.ndarray, y: np.ndarray) -> float:
    """Compute phi coefficient for two binary arrays (vectorized)."""
    if len(x) == 0:
        return 0.0

    # Contingency table via element-wise operations
    n11 = np.sum(x * y)
    n10 = np.sum(x * (1 - y))
    n01 = np.sum((1 - x) * y)
    n00 = np.sum((1 - x) * (1 - y))

    denom = np.sqrt((n11 + n10) * (n01 + n00) * (n11 + n01) * (n10 + n00))
    if denom == 0:
        return 0.0

    return float((n11 * n00 - n10 * n01) / denom)


def compute_correlations(records: list[dict]) -> list[dict]:
    """Compute correlations between features using vectorized operations."""
    if not records:
        return []

    # Build matrices once for all computations
    bool_matrix = np.array(
        [[r.get(f, False) for f in BOOL_FIELDS] for r in records],
        dtype=np.float64,
    )
    num_matrix = np.array(
        [[r.get(f, 0) for f in NUM_FIELDS] for r in records],
        dtype=np.float64,
    )

    correlations = []

    # Boolean × Boolean (phi coefficient)
    for i, f1 in enumerate(BOOL_FIELDS):
        for j in range(i + 1, len(BOOL_FIELDS)):
            phi = phi_coefficient(bool_matrix[:, i], bool_matrix[:, j])
            correlations.append({
                "var1": f1,
                "var2": BOOL_FIELDS[j],
                "type": "phi",
                "coefficient": phi,
                "abs_coefficient": abs(phi),
            })

    # Numeric × Boolean (point-biserial)
    for i, num_f in enumerate(NUM_FIELDS):
        numeric = num_matrix[:, i]
        if np.std(numeric) == 0:
            continue
        for j, bool_f in enumerate(BOOL_FIELDS):
            binary = bool_matrix[:, j]
            if np.std(binary) == 0:
                continue
            r, p = scipy_stats.pointbiserialr(binary, numeric)
            correlations.append({
                "var1": num_f,
                "var2": bool_f,
                "type": "point_biserial",
                "coefficient": r,
                "abs_coefficient": abs(r),
                "p_value": p,
            })

    # Sort by absolute coefficient
    correlations.sort(key=lambda x: x["abs_coefficient"], reverse=True)

    # FDR correction (Benjamini-Hochberg)
    p_indices = [i for i, c in enumerate(correlations) if c.get("p_value") is not None]
    p_values = np.array([correlations[i]["p_value"] for i in p_indices])
    if len(p_values) > 0:
        n = len(p_values)
        sorted_order = np.argsort(p_values)
        ranks = np.arange(1, n + 1)
        # Compute adjustments in sorted order
        adjusted_sorted = p_values[sorted_order] * n / ranks
        # Enforce monotonicity in sorted order (from largest to smallest rank)
        adjusted_sorted = np.minimum.accumulate(adjusted_sorted[::-1])[::-1]
        adjusted_sorted = np.clip(adjusted_sorted, 0, 1)
        # Map back to original order
        adjusted = np.empty(n)
        adjusted[sorted_order] = adjusted_sorted

        # Assign adjusted p-values back
        for adj_idx, corr_idx in enumerate(p_indices):
            correlations[corr_idx]["p_adjusted"] = float(adjusted[adj_idx])

    return correlations


# =============================================================================
# OUTPUT
# =============================================================================


def save_analysis(
    univariate: UnivariateStats,
    stratified: dict[str, UnivariateStats],
    correlations: list[dict],
    output_dir: Path,
) -> None:
    """Save analysis results to files."""
    output_dir.mkdir(parents=True, exist_ok=True)

    # Summary stats
    summary = {
        "boolean_prevalence": univariate.boolean_prevalence,
        "categorical_distributions": univariate.categorical_distributions,
        "numeric_stats": univariate.numeric_stats,
        "canonical_topic_frequencies": univariate.canonical_topic_freq,
    }

    with open(output_dir / "summary_stats.json", "w") as f:
        json.dump(summary, f, indent=2)

    # Stratified stats
    stratified_output = {}
    for tier, stats in stratified.items():
        stratified_output[tier] = {
            "boolean_prevalence": stats.boolean_prevalence,
            "categorical_distributions": stats.categorical_distributions,
            "numeric_stats": stats.numeric_stats,
            "canonical_topic_frequencies": stats.canonical_topic_freq,
        }

    with open(output_dir / "stratified_stats.json", "w") as f:
        json.dump(stratified_output, f, indent=2)

    # Correlations
    with open(output_dir / "correlations.csv", "w", newline="") as f:
        if correlations:
            # Collect all fieldnames since phi and point-biserial have different fields
            all_fields: set[str] = set()
            for c in correlations:
                all_fields.update(c.keys())
            # Order: common fields first, then optional p-value fields
            ordered_fields = ["var1", "var2", "type", "coefficient", "abs_coefficient"]
            ordered_fields += sorted(all_fields - set(ordered_fields))
            writer = csv.DictWriter(f, fieldnames=ordered_fields, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(correlations)

    print(f"\nResults saved to {output_dir}/")


def print_summary(univariate: UnivariateStats, stratified: dict[str, UnivariateStats]) -> None:
    """Print summary of key findings."""
    print("\n" + "=" * 70)
    print("ANALYSIS SUMMARY")
    print("=" * 70)

    print("\n--- Boolean Feature Prevalence ---")
    for feature_name, prev in sorted(univariate.boolean_prevalence.items(), key=lambda x: -x[1]):
        print(f"  {prev*100:5.1f}%  {feature_name}")

    print("\n--- Categorical Distributions ---")
    for feature_name, dist in univariate.categorical_distributions.items():
        print(f"\n  {feature_name}:")
        for cat, pct in sorted(dist.items(), key=lambda x: -x[1]):
            print(f"    {pct*100:5.1f}%  {cat}")

    print("\n--- Numeric Stats ---")
    for feature_name, stats in univariate.numeric_stats.items():
        print(f"  {feature_name}: mean={stats['mean']:.1f}, median={stats['median']:.1f}, "
              f"range=[{stats['min']:.0f}, {stats['max']:.0f}]")

    print("\n--- Top Canonical Topics ---")
    for topic, count in list(univariate.canonical_topic_freq.items())[:15]:
        print(f"  {count:3}  {topic}")

    # Stratified comparison
    if stratified and any(s.boolean_prevalence for s in stratified.values()):
        print("\n--- Fork Tier Comparison (Boolean Prevalence) ---")
        print(f"{'Feature':<35} {'Tier1':>8} {'Tier2':>8} {'Tier3':>8} {'Tier4':>8}")
        print("-" * 70)

        fields = list(univariate.boolean_prevalence.keys())
        for field in fields:
            row = f"{field:<35}"
            for tier in ["tier1_10-49", "tier2_50-199", "tier3_200-999", "tier4_1000+"]:
                val = stratified.get(tier, UnivariateStats()).boolean_prevalence.get(field, 0)
                row += f" {val*100:7.1f}%"
            print(row)


def main():
    """Run the analysis pipeline."""
    if not FEATURES_NORMALIZED.exists():
        print(f"Input file not found: {FEATURES_NORMALIZED}")
        print("Run normalize.py first.")
        return

    print("Loading features...")
    records = load_features()
    print(f"Loaded {len(records)} records")

    # Get repo metadata from manifest
    filename_to_repo = load_clean_manifest()
    metadata = load_manifest()
    if not metadata:
        print("Warning: collection manifest not found; stratified stats may be empty.")

    # Compute statistics
    print("\nComputing univariate statistics...")
    univariate = compute_univariate_stats(records)

    print("Computing stratified statistics...")
    stratified = compute_stratified_stats(records, metadata, filename_to_repo)

    print("Computing correlations...")
    correlations = compute_correlations(records)

    # Output
    save_analysis(univariate, stratified, correlations, ANALYSIS_DIR)
    print_summary(univariate, stratified)

    # Print top correlations
    print("\n--- Top Correlations ---")
    for c in correlations[:10]:
        p_str = f" (p_adj={c['p_adjusted']:.4f})" if c.get("p_adjusted") is not None else ""
        print(f"  {c['coefficient']:+.3f}  {c['var1']} × {c['var2']}{p_str}")


if __name__ == "__main__":
    main()
