"""
Step 5: Normalize checklist topics to canonical categories.

Takes the free-form checklist_topics from LLM extraction and maps them
to a fixed taxonomy for consistent analysis.

Usage: uv run python -m src.normalize
Input:  data/features.jsonl
Output: data/features_normalized.jsonl
"""

import json
import re
from collections import Counter
from pathlib import Path

from .config import FEATURES_NORMALIZED, FEATURES_OUTPUT


# =============================================================================
# CANONICAL TOPIC TAXONOMY
# =============================================================================
# Canonical checklist topic categories derived from pilot data
# Each category has primary regex patterns and example raw strings

CANONICAL_TOPICS: dict[str, list[str]] = {
    # === Testing ===
    "tests_added": [
        r"(add|write|new|create).*(test|spec)",
        r"test.*(add|writ|creat)",
        r"unit test.*(add|new)",
        r"added tests",
        r"tests? included",
        r"include tests",
        r"updated test coverage",
        r"appropriate tests",
        r"e2e tests",
        r"unit tests? (exist|provided|covered)",
        r"(include|provide|submit).*tests?",
        r"has tests",
        r"tests? are included",
        r"tests and benchmarks",
        r"accompanying.*tests?",
        r"written tests",
        r"pull request has tests",
        r"changes have tests",
        r"changes covered by tests",
        r"code covered with tests",
        r"tests? covered",
    ],
    "tests_pass": [
        r"test.*(pass|succeed|green)",
        r"all test",
        r"test suite pass",
        r"run.*(test|spec)",
        r"(code|test).*coverage",
        r"changes tested",
        r"unit tests pass",
        r"tested locally",
        r"test.*local",
        r"local testing performed",
        r"run yarn",
        r"test production",
        r"lint.*pass",
        r"static analysis",
        r"circleci",
        r"tests? ran\b",
        r"ran.*(test|spec)",
        r"code tested",
        r"manual.*test",
        r"testing performed",
        r"tested manually",
        r"passes automated",
        r"submission passes",
        r"test suite (run|execut)",
        r"ran npm test",
        r"development testing",
        r"full test suite",
        r"tests? run\b",
        r"tests? executed",
        r"change is tested",
        r"code is tested",
        r"my code is tested",
        r"this pr has been tested",
        r"code.*has been tested",
        r"local build successful",
        r"github actions passing",
        r"build successful",
        r"run build",
    ],
    "tests_updated": [
        r"test.*(updat|modif|chang)",
        r"relevant tests",
        r"integration tests updated",
        r"template tests updated",
        r"update tests",
        r"update test suite",
    ],
    # === Documentation ===
    "docs_updated": [
        r"doc.*(updat|add|modif|chang)",
        r"updat.*doc",
        r"add.*doc",
        r"readme updated",
        r"documentation contribution",
        r"documentation required",
        r"external facing docs",
        r"lint documentation",
        r"javadoc",
        r"write documentation",
        r"code documented",
        r"fully documented",
        r"code well documented",
        r"api.*documented",
        r"documented new",
        r"new.*documented",
        r"example.*(updat|add)",
        r"examples? added",
        r"wiki updated",
        r"user guide updated",
        r"documentation included",
        r"update readme",
        r"documentation (complete|compliant|up.?to.?date)",
        r"documentation (reviewed|checked|tested|proofread)",
        r"new functionality documented",
        r"functions documented",
        r"parameters documented",
        r"public api documented",
        r"documentation (written|extended|adjusted)",
        r"documentation is up to date",
        r"known issues documented",
    ],
    "changelog_updated": [
        r"changelog",
        r"release note",
        r"upgrade note",
        r"fontlog",
        r"news fragment",
        r"change log updated",
        r"changes? file included",
        r"authors?.*(file|updat|list|table)",
        r"contributors?.*(list|table|file).*updat",
        r"(add|added|listed).*contributors",
        r"version (updat|bump)",
        r"bump.*version",
    ],
    # === Code Quality ===
    "code_style": [
        r"code style",
        r"style guide",
        r"format.*(code|check)",
        r"code format",
        r"lint",
        r"naming convention",
        r"cargo.*fmt",
        r"code lints",
        r"prettier",
        r"rubocop",
        r"coding style followed",
        r"coding (convention|guideline|standard)s? followed",
        r"follow.*coding",
        r"adhere.*coding",
        r"respect.*coding",
        r"code.?standard",
        r"code properly formatted",
    ],
    "self_review": [
        r"self.?review",
        r"review.*(complet|done|own)",
        r"code reviewed",
        r"code quality review",
    ],
    "code_commented": [
        r"code.*(comment|annotat)",
        r"comment.*(add|code)",
    ],
    "code_quality": [
        r"validate arguments",
        r"no placeholder",
        r"code up.?to.?date",
        r"truth assertions",
        r"no junit",
        r"debugger setup",
        r"ready for review",
        r"no todos left",
        r"code quality (validated|checked)",
    ],
    # === Issues & PRs ===
    "linked_issue": [
        r"(link|match|close|fix|resolv|relat).*(issue|ticket|bug)",
        r"issue.*(link|mention|present|close|referenc|raised)",
        r"jira",
        r"trac ticket",
        r"related to an issue",
        r"associated issue",
        r"open an issue first",
        r"open issue first",
        r"dependent change.*merged",
        r"referenc.*(issue|specific issue|existing issue|closing issue)",
        r"(existing )?issue referenced",
        r"referenced issue",
        r"connect to issue",
        r"dependent pr",
    ],
    "pr_format": [
        r"pr title",
        r"pull request title",
        r"title format",
        r"title style",
        r"conventional commit",
        r"commits? squashed",
        r"squash.* commits?",
        r"squashed commits",
        r"write.*title",
        r"pr label",
        r"label.*(pull request|pr|type)",
        r"pr readiness",
        r"mark unfinished",
        r"wip title",
        r"branch name",
        r"commit message",
        r"linear history",
        r"clean.*history",
        r"descriptive title",
        r"meaningful title",
        r"meaningful commit",
        r"single (subject|change|commit|descriptive)",
        r"one.*per pr",
        r"keep.*pr.*small",
        r"pr (description|size)",
        r"detailed.*(description|pr)",
        r"commit guideline",
        r"commit convention",
        r"title guideline",
        r"specify pr kind",
        r"pr type",
        r"ready to (merge|be merged)",
        r"draft pr",
        r"work in progress",
        r"atomic commit",
        r"logical commit",
        r"clean commit",
        r"commit history cleaned",
        r"fill.*(out|in).*(template|section)",
        r"template.*(fill|required)",
        r"remove template text",
        r"copy correct template",
        r"no unrelated",
        r"only.*relevant",
        r"contains only relevant",
        r"separate changes",
        r"addresses? one",
    ],
    "pr_description": [
        r"description.*(provid|updat|keep)",
        r"keep.*description",
        r"descriptive.*text",
        r"describe (changes|change|pull request|pr)",
        r"description of change",
        r"changes (described|explained|listed)",
        r"explanation (provided|of change)",
        r"summary of changes",
        r"clear title and description",
        r"provide.*description",
        r"short summary provided",
    ],
    # === Legal & Compliance ===
    "legal_signoff": [
        r"cla",
        r"contributor.*(agreement|license)",
        r"sign.*(agreement|contributor|off|all commit)",
        r"icla",
        r"dco",
        r"license (acknowledged|agreement|compliance|acceptance|confirmed|consent|confirmation|statement)",
        r"licens.*(info|header|complete|file)",
        r"permission.*grant",
        r"original work",
        r"copyright (header|agreement)",
        r"developer certificate",
        r"commits? signed",
        r"signed all commits",
    ],
    "contributor_guidelines": [
        r"contributor.*(guide|guideline|doc)",
        r"(follow|read|review).*(contribut|guide)",
        r"contributing guide",
        r"contributing document",
        r"contribution guideline",
        r"code of conduct",
        r"contribution guide (read|followed)",
        r"familiar with guidelines",
        r"adhere.*guidelines",
        r"comply with guidelines",
        r"contributor standards",
        r"read.*documentation",
    ],
    "author_info": [
        r"author.*info",
        r"i am.*author",
        r"checked by.*author",
        r"identity work",
        r"author credit",
    ],
    # === Build & CI ===
    "build_passes": [
        r"build.*(pass|succeed|green|local|successful|related|change)",
        r"ci.*(pass|check|green|related|change)",
        r"pre.?commit",
        r"cargo dev",
        r"built.*locally",
        r"check.*pass",
        r"cmake build",
        r"conventional build",
        r"code compiles",
        r"run.*(basic check|build)",
        r"project builds",
        r"code works correctly",
        r"all projects build",
        r"compile and build",
    ],
    "no_warnings": [
        r"no.*(warning|error)",
        r"warning.*(fix|resolv|no)",
        r"no secrets committed",
        r"analyzer clean",
    ],
    # === Branch & Target ===
    "target_branch": [
        r"pull request against (main|master|dev)",
        r"target.*branch",
        r"merge branch",
        r"source branch",
        r"branch.*(updat|up.?to.?date|correct|creat|rebas)",
        r"base branch",
        r"against (main|master|latest)",
        r"correct branch",
        r"right branch",
        r"rebas",
        r"submit.*(correct|right).*branch",
        r"submitted to.* branch",
        r"(use|based on).*(topic|develop|dev) branch",
        r"no merge conflicts",
        r"merge conflicts? resolved",
        r"feature branch",
        r"created? .*branch",
        r"use separate branch",
        r"updated with.*(main|master)",
    ],
    "change_type": [
        r"bug ?fix",
        r"new feature",
        r"feature complete",
        r"feature type",
        r"bug fix type",
        r"enhancement",
        r"refactor",
        r"change type",
        r"label.*change",
        r"feature selected",
        r"build changes selected",
        r"ci changes selected",
        r"issue type selected",
        r"specify.*kind",
        r"typo fix",
    ],
    "backport": [
        r"backport",
    ],
    # === Breaking Changes ===
    "breaking_changes": [
        r"breaking",
        r"backwards?.?compat",
        r"user.?facing change",
        r"material change",
        r"deprecation",
    ],
    # === Type System ===
    "types_added": [
        r"type.*(add|check|annot)",
        r"flow type",
        r"typescript.*(defin|updat)",
        r"typings?.*(add|updat)",
        r"types? updated",
    ],
    # === Security & Compliance ===
    "security_review": [
        r"security",
        r"pci",
        r"not.*security concern",
        r"pii handling",
    ],
    # === Project-Specific & Environment ===
    "environment_details": [
        r"browser",
        r"device",
        r"operating system",
        r"os version",
        r"tested on",
        r"environment",
    ],
    "schema_updated": [
        r"schema",
    ],
    "config_updated": [
        r"config.*(updat|add|chang)",
        r"default config",
    ],
    "logging_metrics": [
        r"logging",
        r"metric",
    ],
    "localization": [
        r"localiz",
        r"i18n",
        r"translat",
    ],
    # === AI Disclosure ===
    "ai_disclosure": [
        r"ai.*(tool|assist|disclos)",
        r"generative ai",
        r"ai policy",
    ],
    # === Process ===
    "revert_plan": [
        r"revert",
        r"rollback",
    ],
    "reproduction_steps": [
        r"reproduc",
        r"verification",
        r"how to test",
        r"input deck",
        r"manual test steps",
        r"testing (steps|instructions)",
    ],
    "maintainer_review": [
        r"(discuss|talk).*(maintainer|contributor|core)",
        r"allow maintainer edit",
        r"enable maintainer edit",
        r"maintainer edits? enabled",
        r"reviewer (assign|mention|request|notes)",
        r"assign.* reviewer",
        r"request.* review",
        r"notes for reviewer",
    ],
    # === Platform-specific ===
    "platform_check": [
        r"supported.*os",
        r"cross.?platform",
        r"architecture",
        r"compatibility (confirm|test|check)",
    ],
    "assets_updated": [
        r"image asset",
        r"binary",
        r"assets updated",
    ],
    # === Screenshots ===
    "screenshots_provided": [
        r"screenshot",
        r"screen.?shot",
        r"screen.?capture",
        r"gifs? (attach|provid|includ|added)",
        r"visual (appearance|evidence)",
    ],
    # === Duplicate Check ===
    "no_duplicate_pr": [
        r"(check|search).*(duplicate|similar|existing).*(pr|pull)",
        r"no duplicate",
        r"no overlapping",
        r"not a duplicate",
        r"duplicate.*(pr|pull|check)",
        r"checked (for )?(existing|open) (pr|pull)",
    ],
}

COMPILED_CANONICAL_TOPICS: dict[str, list[re.Pattern[str]]] = {
    canonical: [re.compile(pattern) for pattern in patterns]
    for canonical, patterns in CANONICAL_TOPICS.items()
}


def normalize_topic(raw_topic: str) -> str | None:
    """
    Map a raw checklist topic to its canonical category.

    Returns the canonical topic name or None if no match.
    """
    raw_lower = raw_topic.lower().strip()

    for canonical, patterns in COMPILED_CANONICAL_TOPICS.items():
        for pattern in patterns:
            if pattern.search(raw_lower):
                return canonical

    return None


def normalize_features(input_path: Path, output_path: Path) -> dict:
    """
    Process features.jsonl and add canonical_topics field.

    Returns statistics about the normalization.
    """
    stats = {
        "total_records": 0,
        "records_with_topics": 0,
        "total_raw_topics": 0,
        "matched_topics": 0,
        "unmatched_topics": 0,
        "non_string_topics": 0,
        "invalid_json_lines": 0,
        "canonical_counts": Counter(),
        "unmatched_examples": [],
    }

    unmatched_tracker = Counter()

    with open(input_path) as infile, open(output_path, "w") as outfile:
        for line in infile:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                stats["invalid_json_lines"] += 1
                continue
            stats["total_records"] += 1

            raw_topics = record.get("checklist_topics", [])
            if raw_topics:
                stats["records_with_topics"] += 1

            canonical_topics = []
            for raw in raw_topics:
                stats["total_raw_topics"] += 1
                if not isinstance(raw, str):
                    stats["non_string_topics"] += 1
                    continue
                canonical = normalize_topic(raw)

                if canonical:
                    stats["matched_topics"] += 1
                    stats["canonical_counts"][canonical] += 1
                    if canonical not in canonical_topics:
                        canonical_topics.append(canonical)
                else:
                    stats["unmatched_topics"] += 1
                    unmatched_tracker[raw] += 1

            record["canonical_topics"] = canonical_topics
            outfile.write(json.dumps(record) + "\n")

    # Get most common unmatched for review
    stats["unmatched_examples"] = unmatched_tracker.most_common(20)

    return stats


def print_stats(stats: dict) -> None:
    """Print normalization statistics."""
    print("\n" + "=" * 60)
    print("TOPIC NORMALIZATION STATISTICS")
    print("=" * 60)

    print(f"\nRecords processed: {stats['total_records']}")
    print(f"Records with topics: {stats['records_with_topics']}")

    total = stats["total_raw_topics"]
    matched = stats["matched_topics"]
    unmatched = stats["unmatched_topics"]
    coverage = (matched / total * 100) if total > 0 else 0

    print(f"\nRaw topics found: {total}")
    print(f"  Matched: {matched} ({coverage:.1f}%)")
    print(f"  Unmatched: {unmatched} ({100-coverage:.1f}%)")

    print("\n--- Canonical Topic Frequencies ---")
    for topic, count in sorted(stats["canonical_counts"].items(), key=lambda x: -x[1]):
        print(f"  {count:3} | {topic}")

    if stats["unmatched_examples"]:
        print("\n--- Top Unmatched Topics (review for taxonomy updates) ---")
        for topic, count in stats["unmatched_examples"][:15]:
            print(f"  {count:3} | {topic}")
    if stats["non_string_topics"]:
        print(f"\nNon-string topics skipped: {stats['non_string_topics']}")
    if stats["invalid_json_lines"]:
        print(f"Invalid JSONL lines skipped: {stats['invalid_json_lines']}")


def main():
    """Run the normalization pipeline."""
    if not FEATURES_OUTPUT.exists():
        print(f"Input file not found: {FEATURES_OUTPUT}")
        print("Run extract.py first.")
        return

    print(f"Normalizing topics from {FEATURES_OUTPUT}")
    stats = normalize_features(FEATURES_OUTPUT, FEATURES_NORMALIZED)
    print_stats(stats)
    print(f"\nOutput written to: {FEATURES_NORMALIZED}")


if __name__ == "__main__":
    main()
