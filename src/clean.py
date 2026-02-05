"""
Step 3: Clean and deduplicate collected templates.

Applies size filter, SHA-256 deduplication, and encoding validation.

Usage: uv run python -m src.clean
Input:  data/pr_templates/
Output: data/pr_templates_clean/, data/clean_manifest.csv, data/duplicates_log.csv
"""

import csv
import hashlib

from .config import (
    CLEAN_MANIFEST,
    DUPLICATES_LOG,
    PR_TEMPLATES_CLEAN_DIR,
    PR_TEMPLATES_DIR,
    parse_repo_from_filename,
)

MIN_SIZE_BYTES = 200  # Files smaller than this are considered trivial


def compute_sha256(content: bytes) -> str:
    """Compute SHA-256 hash of content."""
    return hashlib.sha256(content).hexdigest()

def clean_templates():
    """Main cleaning pipeline."""
    PR_TEMPLATES_CLEAN_DIR.mkdir(parents=True, exist_ok=True)

    if not PR_TEMPLATES_DIR.exists():
        print(f"Error: {PR_TEMPLATES_DIR} not found. Run collect.py first.")
        return

    # Sort for deterministic dedupe winners across runs.
    files = sorted((f for f in PR_TEMPLATES_DIR.iterdir() if f.suffix == ".md"), key=lambda p: p.name)
    print(f"Found {len(files)} files to process.")

    seen_hashes: dict[str, str] = {}  # hash -> first filename
    stats = {"total": len(files), "kept": 0, "too_small": 0, "duplicate": 0, "encoding_error": 0}

    with open(CLEAN_MANIFEST, "w", newline="") as manifest_file, \
         open(DUPLICATES_LOG, "w", newline="") as dupes_file:

        manifest_writer = csv.writer(manifest_file)
        manifest_writer.writerow(["filename", "sha256", "size_bytes", "repo_name"])

        dupes_writer = csv.writer(dupes_file)
        dupes_writer.writerow(["duplicate_filename", "original_filename", "sha256"])

        for file_path in files:
            filename = file_path.name

            try:
                raw_content = file_path.read_bytes()
            except Exception as e:
                print(f"Error reading {filename}: {e}")
                stats["encoding_error"] += 1
                continue

            if len(raw_content) < MIN_SIZE_BYTES:
                stats["too_small"] += 1
                continue

            try:
                raw_content.decode("utf-8")
            except UnicodeDecodeError:
                stats["encoding_error"] += 1
                continue

            content_hash = compute_sha256(raw_content)

            if content_hash in seen_hashes:
                dupes_writer.writerow([filename, seen_hashes[content_hash], content_hash])
                stats["duplicate"] += 1
                continue

            seen_hashes[content_hash] = filename

            output_path = PR_TEMPLATES_CLEAN_DIR / filename
            output_path.write_bytes(raw_content)

            repo_name = parse_repo_from_filename(filename)
            manifest_writer.writerow([filename, content_hash, len(raw_content), repo_name])
            stats["kept"] += 1

    print("\nCleaning complete:")
    print(f"  Total: {stats['total']}")
    print(f"  Kept: {stats['kept']}")
    print(f"  Too small (<{MIN_SIZE_BYTES}b): {stats['too_small']}")
    print(f"  Duplicates: {stats['duplicate']}")
    print(f"  Encoding errors: {stats['encoding_error']}")
    print(f"\nOutputs: {PR_TEMPLATES_CLEAN_DIR}, {CLEAN_MANIFEST}")


if __name__ == "__main__":
    clean_templates()
