#!/usr/bin/env python3
"""
Sample Variance Analysis for BigQuery TABLESAMPLE Estimation

Runs the template file count query multiple times to empirically measure
the stability of block-based sampling. Calculates confidence intervals
for population estimates.

Usage:
    python examples/sample_variance_analysis.py [--runs N] [--percent P]
"""

from google.cloud import bigquery
from dataclasses import dataclass
from pathlib import Path
import argparse
import statistics
import math


@dataclass
class SampleResult:
    """Result from a single sampling run."""
    run_number: int
    file_type: str
    count: int
    unique_repos: int


@dataclass
class AggregateStats:
    """Aggregate statistics across multiple runs."""
    file_type: str
    mean_repos: float
    std_dev: float
    std_error: float
    cv_percent: float  # Coefficient of variation
    ci_lower: float    # 95% CI lower bound
    ci_upper: float    # 95% CI upper bound
    population_estimate: float
    population_ci_lower: float
    population_ci_upper: float


QUERY_TEMPLATE = """
SELECT
  CASE
    WHEN STRPOS(LOWER(path), 'pull_request_template') > 0 THEN 'pr_template'
    WHEN STRPOS(LOWER(path), 'contributing') > 0 THEN 'contributing'
    WHEN STRPOS(LOWER(path), 'issue_template') > 0 THEN 'issue_template'
  END AS file_type,
  COUNT(*) as count,
  COUNT(DISTINCT repo_name) as unique_repos
FROM `bigquery-public-data.github_repos.files`
TABLESAMPLE SYSTEM ({percent} PERCENT)
WHERE
  path LIKE '%.md'
  AND (
    STRPOS(LOWER(path), 'pull_request_template') > 0
    OR STRPOS(LOWER(path), 'contributing') > 0
    OR STRPOS(LOWER(path), 'issue_template') > 0
  )
GROUP BY file_type
ORDER BY file_type
"""


def run_single_query(client: bigquery.Client, percent: float, run_number: int) -> list[SampleResult]:
    """Execute a single sampling query and return results."""
    query = QUERY_TEMPLATE.format(percent=percent)
    
    # Disable query cache to ensure fresh samples each run
    job_config = bigquery.QueryJobConfig(use_query_cache=False)
    
    results = client.query_and_wait(query, job_config=job_config)
    
    return [
        SampleResult(
            run_number=run_number,
            file_type=row.file_type,
            count=row.count,
            unique_repos=row.unique_repos
        )
        for row in results
    ]


def calculate_stats(results: list[SampleResult], sample_percent: float) -> list[AggregateStats]:
    """Calculate aggregate statistics for each file type across all runs."""
    # Group by file type
    by_type: dict[str, list[int]] = {}
    for r in results:
        if r.file_type not in by_type:
            by_type[r.file_type] = []
        by_type[r.file_type].append(r.unique_repos)
    
    stats = []
    scale_factor = 100 / sample_percent
    
    for file_type, repo_counts in sorted(by_type.items()):
        n = len(repo_counts)
        mean = statistics.mean(repo_counts)
        
        if n > 1:
            std_dev = statistics.stdev(repo_counts)
            std_error = std_dev / math.sqrt(n)
        else:
            std_dev = 0.0
            std_error = 0.0
        
        cv = (std_dev / mean * 100) if mean > 0 else 0.0
        
        # 95% CI (using z=1.96 for simplicity; t-distribution would be more accurate for small n)
        z = 1.96
        ci_lower = mean - z * std_error
        ci_upper = mean + z * std_error
        
        stats.append(AggregateStats(
            file_type=file_type,
            mean_repos=mean,
            std_dev=std_dev,
            std_error=std_error,
            cv_percent=cv,
            ci_lower=ci_lower,
            ci_upper=ci_upper,
            population_estimate=mean * scale_factor,
            population_ci_lower=ci_lower * scale_factor,
            population_ci_upper=ci_upper * scale_factor,
        ))
    
    return stats


def print_raw_results(all_results: list[SampleResult]) -> None:
    """Print per-run results in a table format."""
    print("\n" + "=" * 70)
    print("RAW RESULTS BY RUN")
    print("=" * 70)
    
    # Get unique file types
    file_types = sorted(set(r.file_type for r in all_results))
    max_runs = max(r.run_number for r in all_results)
    
    # Header
    header = f"{'Run':<5}"
    for ft in file_types:
        header += f"{ft:>20}"
    print(header)
    print("-" * 70)
    
    # Data rows
    for run in range(1, max_runs + 1):
        row = f"{run:<5}"
        for ft in file_types:
            matching = [r.unique_repos for r in all_results 
                       if r.run_number == run and r.file_type == ft]
            value = matching[0] if matching else 0
            row += f"{value:>20,}"
        print(row)


def print_statistics(stats: list[AggregateStats], sample_percent: float, num_runs: int) -> None:
    """Print summary statistics and population estimates."""
    print("\n" + "=" * 70)
    print(f"AGGREGATE STATISTICS ({num_runs} runs at {sample_percent}% sample)")
    print("=" * 70)
    
    for s in stats:
        print(f"\n{s.file_type}:")
        print(f"  Sample mean:     {s.mean_repos:,.1f} unique repos")
        print(f"  Std deviation:   {s.std_dev:,.1f}")
        print(f"  Std error:       {s.std_error:,.1f}")
        print(f"  CV:              {s.cv_percent:.1f}%")
        print(f"  95% CI (sample): [{s.ci_lower:,.0f}, {s.ci_upper:,.0f}]")
        print()
        print(f"  POPULATION ESTIMATE: {s.population_estimate:,.0f} repos")
        print(f"  95% CI (population): [{s.population_ci_lower:,.0f}, {s.population_ci_upper:,.0f}]")
    
    # Interpretation guidance
    print("\n" + "=" * 70)
    print("INTERPRETATION")
    print("=" * 70)
    max_cv = max(s.cv_percent for s in stats)
    if max_cv < 5:
        print("✓ Excellent stability (CV < 5%). Estimates are highly reliable.")
    elif max_cv < 10:
        print("✓ Good stability (CV < 10%). Estimates are reasonably reliable.")
    elif max_cv < 20:
        print("⚠ Moderate variability (CV 10-20%). Consider increasing sample % or runs.")
    else:
        print("✗ High variability (CV > 20%). Results may be unreliable. Increase sample %.")


def main():
    parser = argparse.ArgumentParser(
        description="Analyze variance in BigQuery TABLESAMPLE estimates"
    )
    parser.add_argument(
        "--runs", "-n",
        type=int,
        default=5,
        help="Number of sampling runs (default: 5)"
    )
    parser.add_argument(
        "--percent", "-p",
        type=float,
        default=1.0,
        help="Sample percentage for TABLESAMPLE (default: 1.0)"
    )
    args = parser.parse_args()
    
    print(f"BigQuery TABLESAMPLE Variance Analysis")
    print(f"Runs: {args.runs}, Sample: {args.percent}%")
    print("-" * 40)
    
    client = bigquery.Client(project='gh-templates-pull-release')
    
    all_results: list[SampleResult] = []
    
    for i in range(1, args.runs + 1):
        print(f"Running query {i}/{args.runs}...", end=" ", flush=True)
        try:
            results = run_single_query(client, args.percent, i)
            all_results.extend(results)
            print(f"done ({len(results)} file types)")
        except Exception as e:
            print(f"ERROR: {e}")
            continue
    
    if not all_results:
        print("No results collected. Exiting.")
        return
    
    # Print raw data
    print_raw_results(all_results)
    
    # Calculate and print statistics
    stats = calculate_stats(all_results, args.percent)
    print_statistics(stats, args.percent, args.runs)


if __name__ == "__main__":
    main()

# Results

# % uv run examples/sample_variance_analysis.py
# BigQuery TABLESAMPLE Variance Analysis
# Runs: 5, Sample: 1.0%
# ----------------------------------------
# Running query 1/5... done (3 file types)
# Running query 2/5... done (3 file types)
# Running query 3/5... done (3 file types)
# Running query 4/5... done (3 file types)
# Running query 5/5... done (3 file types)

# ======================================================================
# RAW RESULTS BY RUN
# ======================================================================
# Run          contributing      issue_template         pr_template
# ----------------------------------------------------------------------
# 1                   1,762                 365                 245
# 2                   2,468                 513                 345
# 3                   1,417                 302                 197
# 4                   1,803                 375                 259
# 5                   1,548                 330                 224

# ======================================================================
# AGGREGATE STATISTICS (5 runs at 1.0% sample)
# ======================================================================

# contributing:
#   Sample mean:     1,799.6 unique repos
#   Std deviation:   405.5
#   Std error:       181.4
#   CV:              22.5%
#   95% CI (sample): [1,444, 2,155]

#   POPULATION ESTIMATE: 179,960 repos
#   95% CI (population): [144,412, 215,508]

# issue_template:
#   Sample mean:     377.0 unique repos
#   Std deviation:   81.4
#   Std error:       36.4
#   CV:              21.6%
#   95% CI (sample): [306, 448]

#   POPULATION ESTIMATE: 37,700 repos
#   95% CI (population): [30,568, 44,832]

# pr_template:
#   Sample mean:     254.0 unique repos
#   Std deviation:   56.0
#   Std error:       25.0
#   CV:              22.0%
#   95% CI (sample): [205, 303]

#   POPULATION ESTIMATE: 25,400 repos
#   95% CI (population): [20,493, 30,307]

# ======================================================================
# INTERPRETATION
# ======================================================================
# ✗ High variability (CV > 20%). Results may be unreliable. Increase sample %.
# % uv run examples/sample_variance_analysis.py -p 5
# BigQuery TABLESAMPLE Variance Analysis
# Runs: 5, Sample: 5.0%
# ----------------------------------------
# Running query 1/5... done (3 file types)
# Running query 2/5... done (3 file types)
# Running query 3/5... done (3 file types)
# Running query 4/5... done (3 file types)
# Running query 5/5... done (3 file types)

# ======================================================================
# RAW RESULTS BY RUN
# ======================================================================
# Run          contributing      issue_template         pr_template
# ----------------------------------------------------------------------
# 1                  12,639               2,651               1,754
# 2                  12,942               2,801               1,914
# 3                  13,133               2,785               1,878
# 4                  12,264               2,502               1,712
# 5                  12,296               2,606               1,747

# ======================================================================
# AGGREGATE STATISTICS (5 runs at 5.0% sample)
# ======================================================================

# contributing:
#   Sample mean:     12,654.8 unique repos
#   Std deviation:   385.0
#   Std error:       172.2
#   CV:              3.0%
#   95% CI (sample): [12,317, 12,992]

#   POPULATION ESTIMATE: 253,096 repos
#   95% CI (population): [246,347, 259,845]

# issue_template:
#   Sample mean:     2,669.0 unique repos
#   Std deviation:   125.6
#   Std error:       56.2
#   CV:              4.7%
#   95% CI (sample): [2,559, 2,779]

#   POPULATION ESTIMATE: 53,380 repos
#   95% CI (population): [51,179, 55,581]

# pr_template:
#   Sample mean:     1,801.0 unique repos
#   Std deviation:   89.1
#   Std error:       39.8
#   CV:              4.9%
#   95% CI (sample): [1,723, 1,879]

#   POPULATION ESTIMATE: 36,020 repos
#   95% CI (population): [34,458, 37,582]

# ======================================================================
# INTERPRETATION
# ======================================================================
# ✓ Excellent stability (CV < 5%). Estimates are highly reliable.