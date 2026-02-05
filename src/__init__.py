# gh-templates source package
#
# Pipeline stages (run in order):
#   1. fetch_repos   - Query BigQuery for repo list
#   2. collect       - Fetch templates via GitHub API
#   3. clean         - Deduplicate and filter
#   4. extract       - LLM feature extraction
#   5. normalize     - Map topics to taxonomy
#   6. analyze       - Statistical analysis
#   7. synthesize    - Recommendations and exemplars
#
# Usage: uv run python -m src.<module_name>
