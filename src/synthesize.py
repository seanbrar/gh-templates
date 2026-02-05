"""
Step 7: Synthesize analysis findings into actionable recommendations.

Applies the prevalence × fork-tier framework to categorize features
and identifies exemplar templates.

Usage: uv run python -m src.synthesize
Input:  data/analysis/summary_stats.json, data/analysis/stratified_stats.json,
        data/features_normalized.jsonl
Output: data/analysis/recommendations.json, data/analysis/exemplars.json
"""

import json
from dataclasses import dataclass, field
from .config import ANALYSIS_DIR, FEATURES_NORMALIZED, load_normalized_features


@dataclass
class Recommendation:
    """A feature recommendation with evidence."""

    category: str  # must_have, strongly_recommended, context_dependent, optional
    feature: str
    overall_prevalence: float
    tier4_prevalence: float  # High-fork projects
    evidence: str


@dataclass
class Exemplar:
    """An exemplar template."""

    filename: str
    archetype: str  # minimal, comprehensive, ci_focused
    description: str
    key_features: list[str] = field(default_factory=list)


def load_stats() -> tuple[dict, dict]:
    """Load summary and stratified stats."""
    with open(ANALYSIS_DIR / "summary_stats.json") as f:
        summary = json.load(f)
    with open(ANALYSIS_DIR / "stratified_stats.json") as f:
        stratified = json.load(f)
    return summary, stratified


def load_features() -> list[dict]:
    """Load normalized features."""
    return load_normalized_features()


def categorize_features(summary: dict, stratified: dict) -> list[Recommendation]:
    """
    Categorize features using prevalence × fork-tier framework.

    Categories:
    - must_have: >70% in tier4 (high-fork projects), or overall if tier4 is unavailable
    - strongly_recommended: 50-70% in tier4, or overall if tier4 is unavailable
    - context_dependent: <50% overall but notable in certain contexts
    - optional: Low prevalence even in high-fork projects
    """
    recommendations = []

    tier4 = stratified.get("tier4_1000+", {}).get("boolean_prevalence", {})
    overall = summary.get("boolean_prevalence", {})

    use_overall_only = not tier4 and overall

    for feature, prev in overall.items():
        t4_prev = tier4.get(feature, 0)
        basis = prev if use_overall_only else t4_prev

        if basis >= 0.70:
            category = "must_have"
            evidence = (
                f"{prev*100:.0f}% overall (tier4 unavailable)"
                if use_overall_only
                else f"{t4_prev*100:.0f}% of high-fork projects include this"
            )
        elif basis >= 0.50:
            category = "strongly_recommended"
            evidence = (
                f"{prev*100:.0f}% overall (tier4 unavailable)"
                if use_overall_only
                else f"{t4_prev*100:.0f}% of high-fork projects include this"
            )
        elif prev >= 0.30:
            category = "context_dependent"
            evidence = f"{prev*100:.0f}% overall; consider for specific use cases"
        else:
            category = "optional"
            evidence = f"Only {prev*100:.0f}% of projects include this"

        recommendations.append(
            Recommendation(
                category=category,
                feature=feature,
                overall_prevalence=prev,
                tier4_prevalence=t4_prev,
                evidence=evidence,
            )
        )

    # Sort by the metric used for categorization.
    if use_overall_only:
        recommendations.sort(key=lambda r: (-r.overall_prevalence, -r.tier4_prevalence))
    else:
        recommendations.sort(key=lambda r: (-r.tier4_prevalence, -r.overall_prevalence))

    return recommendations


def identify_exemplars(records: list[dict]) -> list[Exemplar]:
    """
    Identify exemplar templates for different archetypes via single-pass scoring.

    Archetypes:
    - minimal: Low friction, few sections, quick to fill
    - comprehensive: High friction, many sections, thorough coverage
    - ci_focused: Emphasizes testing, linting, automation
    """
    CI_TOPICS = {"tests_pass", "tests_added", "build_passes", "code_style"}
    MAX_CANDIDATES = 5

    # Track top candidates per archetype: list of (score, record)
    candidates: dict[str, list[tuple[int, dict]]] = {
        "minimal": [],
        "comprehensive": [],
        "ci_focused": [],
    }

    def add_candidate(archetype: str, score: int, record: dict) -> None:
        """Keep a small, sorted list of top candidates per archetype."""
        bucket = candidates[archetype]
        bucket.append((score, record))
        bucket.sort(key=lambda x: x[0], reverse=True)
        if len(bucket) > MAX_CANDIDATES:
            bucket.pop()

    for r in records:
        # Minimal: low friction, ≤3 sections
        if r.get("friction_level") == "low" and r.get("section_count", 99) <= 3:
            score = sum([
                r.get("asks_for_description", False),
                r.get("asks_for_testing", False),
                r.get("asks_for_related_issues", False),
            ])
            add_candidate("minimal", score, r)

        # Comprehensive: high friction, many sections, or many checklist items
        if (r.get("friction_level") == "high"
                or r.get("section_count", 0) >= 6
                or r.get("checklist_item_count", 0) >= 10):
            score = sum([
                r.get("asks_for_description", False),
                r.get("asks_for_motivation", False),
                r.get("asks_for_related_issues", False),
                r.get("asks_for_testing", False),
                r.get("asks_for_screenshots", False),
                r.get("asks_for_breaking_changes", False),
                r.get("asks_for_documentation", False),
                r.get("asks_for_change_type", False),
            ])
            add_candidate("comprehensive", score, r)

        # CI-focused: testing + checklist + CI topics
        topics = set(r.get("canonical_topics", []))
        if (r.get("asks_for_testing", False)
                and r.get("has_checklist", False)
                and len(topics & CI_TOPICS) >= 2
                and r.get("checklist_item_count", 0) >= 5):
            score = len(topics & CI_TOPICS)
            add_candidate("ci_focused", score, r)

    # Build exemplars from best candidates
    exemplars = []
    used_filenames: set[str] = set()

    def pick_exemplar(archetype: str) -> dict | None:
        """Pick the best available exemplar not already used."""
        for _, record in candidates.get(archetype, []):
            filename = record.get("filename")
            if filename and filename not in used_filenames:
                used_filenames.add(filename)
                return record
        return None

    r = pick_exemplar("minimal")
    if r:
        exemplars.append(Exemplar(
            filename=r["filename"],
            archetype="minimal",
            description="Low-friction template that covers essentials without overhead",
            key_features=[
                f"friction_level: {r.get('friction_level')}",
                f"section_count: {r.get('section_count')}",
                f"word_count: {r.get('estimated_word_count')}",
            ],
        ))

    r = pick_exemplar("comprehensive")
    if r:
        exemplars.append(Exemplar(
            filename=r["filename"],
            archetype="comprehensive",
            description="Thorough template covering all aspects of a contribution",
            key_features=[
                f"section_count: {r.get('section_count')}",
                f"checklist_items: {r.get('checklist_item_count')}",
                f"word_count: {r.get('estimated_word_count')}",
            ],
        ))

    r = pick_exemplar("ci_focused")
    if r:
        exemplars.append(Exemplar(
            filename=r["filename"],
            archetype="ci_focused",
            description="Template emphasizing testing, builds, and code quality automation",
            key_features=[
                f"canonical_topics: {r.get('canonical_topics', [])}",
                f"checklist_items: {r.get('checklist_item_count')}",
            ],
        ))

    return exemplars


def generate_topic_recommendations(summary: dict, record_count: int) -> dict:
    """Generate recommendations for checklist topics."""
    topic_freq = summary.get("canonical_topic_frequencies", {})
    total_records = record_count

    categories = {
        "essential": [],
        "recommended": [],
        "optional": [],
    }

    if total_records == 0:
        return categories

    for topic, count in topic_freq.items():
        prevalence = count / total_records

        if prevalence >= 0.30:
            categories["essential"].append({
                "topic": topic,
                "prevalence": prevalence,
                "count": count,
            })
        elif prevalence >= 0.10:
            categories["recommended"].append({
                "topic": topic,
                "prevalence": prevalence,
                "count": count,
            })
        else:
            categories["optional"].append({
                "topic": topic,
                "prevalence": prevalence,
                "count": count,
            })

    return categories


def print_synthesis(
    recommendations: list[Recommendation],
    topic_recs: dict,
    exemplars: list[Exemplar],
) -> None:
    """Print synthesis results."""
    print("\n" + "=" * 70)
    print("PR TEMPLATE RECOMMENDATIONS")
    print("=" * 70)

    print("\n" + "-" * 70)
    print("FEATURE RECOMMENDATIONS (tier4 when available, else overall)")
    print("-" * 70)

    for category in ["must_have", "strongly_recommended", "context_dependent", "optional"]:
        cat_recs = [r for r in recommendations if r.category == category]
        if cat_recs:
            print(f"\n{category.upper().replace('_', ' ')}:")
            for r in cat_recs:
                print(f"  - {r.feature}: {r.evidence}")

    print("\n" + "-" * 70)
    print("CHECKLIST TOPIC RECOMMENDATIONS")
    print("-" * 70)

    for category, items in topic_recs.items():
        if items:
            print(f"\n{category.upper()}:")
            for item in items[:10]:  # Top 10 per category
                print(f"  - {item['topic']} ({item['prevalence']*100:.0f}%)")

    print("\n" + "-" * 70)
    print("EXEMPLAR TEMPLATES")
    print("-" * 70)

    for ex in exemplars:
        print(f"\n{ex.archetype.upper()}: {ex.filename}")
        print(f"  {ex.description}")
        for feat in ex.key_features:
            print(f"    - {feat}")


def save_synthesis(
    recommendations: list[Recommendation],
    topic_recs: dict,
    exemplars: list[Exemplar],
) -> None:
    """Save synthesis results."""
    # Recommendations
    rec_output = {
        "feature_recommendations": {
            cat: [
                {
                    "feature": r.feature,
                    "overall_prevalence": r.overall_prevalence,
                    "tier4_prevalence": r.tier4_prevalence,
                    "evidence": r.evidence,
                }
                for r in recommendations
                if r.category == cat
            ]
            for cat in ["must_have", "strongly_recommended", "context_dependent", "optional"]
        },
        "topic_recommendations": topic_recs,
    }

    with open(ANALYSIS_DIR / "recommendations.json", "w") as f:
        json.dump(rec_output, f, indent=2)

    # Exemplars
    ex_output = [
        {
            "filename": ex.filename,
            "archetype": ex.archetype,
            "description": ex.description,
            "key_features": ex.key_features,
        }
        for ex in exemplars
    ]

    with open(ANALYSIS_DIR / "exemplars.json", "w") as f:
        json.dump(ex_output, f, indent=2)

    print(f"\nResults saved to {ANALYSIS_DIR}/")


def main():
    """Run the synthesis pipeline."""
    required_inputs = [
        ANALYSIS_DIR / "summary_stats.json",
        ANALYSIS_DIR / "stratified_stats.json",
        FEATURES_NORMALIZED,
    ]
    missing = [p for p in required_inputs if not p.exists()]
    if missing:
        print("Missing required input files:")
        for path in missing:
            print(f"  - {path}")
        print("Run analyze.py and normalize.py first.")
        return

    print("Loading analysis results...")
    summary, stratified = load_stats()

    print("Loading features...")
    records = load_features()

    print("Categorizing features...")
    recommendations = categorize_features(summary, stratified)

    print("Generating topic recommendations...")
    topic_recs = generate_topic_recommendations(summary, len(records))

    print("Identifying exemplars...")
    exemplars = identify_exemplars(records)

    print_synthesis(recommendations, topic_recs, exemplars)
    save_synthesis(recommendations, topic_recs, exemplars)


if __name__ == "__main__":
    main()
