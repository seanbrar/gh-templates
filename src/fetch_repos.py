"""
Step 1: Fetch repository list from BigQuery.

Reads SQL query and saves matching repos to CSV for downstream collection.

Usage: uv run python -m src.fetch_repos
Output: data/bq_pr_templates.csv
"""

import csv
import time

from google.cloud import bigquery

from .config import BQ_PROJECT, BQ_REPOS_CSV, QUERIES_DIR, require

require("BQ_PROJECT")


def fetch_repos(output_path=None, use_cache=True):
    """
    Execute BigQuery query and save results to CSV.

    Returns the number of rows fetched.
    """
    output_path = output_path or BQ_REPOS_CSV
    output_path.parent.mkdir(parents=True, exist_ok=True)

    query_path = QUERIES_DIR / "fetch_repos.sql"
    if not query_path.exists():
        raise FileNotFoundError(f"Query file not found: {query_path}")

    query = query_path.read_text()
    print(f"Query: {query_path}")

    client = bigquery.Client(project=BQ_PROJECT)
    print("Executing BigQuery...")
    start_time = time.time()

    job_config = bigquery.QueryJobConfig(use_query_cache=use_cache)
    job = client.query(query, job_config=job_config)
    print(f"Job ID: {job.job_id}")
    
    # Wait for the query to complete
    results = job.result()
    duration = time.time() - start_time

    # Job statistics
    bytes_processed = job.total_bytes_processed or 0
    print(f"Query complete in {duration:.2f}s")
    print(f"Bytes processed: {bytes_processed / 1024 / 1024:.2f} MB")

    count = 0
    with open(output_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["repo_name", "path"])

        for row in results:
            writer.writerow([row.repo_name, row.path])
            count += 1
            if count <= 5:
                print(f"  {row.repo_name}: {row.path}")
            elif count == 6:
                print("  ...")

    print(f"\nTotal rows: {count}")
    print(f"Saved to: {output_path}")
    return count


if __name__ == "__main__":
    fetch_repos()
