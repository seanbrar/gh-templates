"""
Step 4: Extract features from cleaned templates using Gemini API.

Processes templates concurrently and outputs structured feature data.

Usage: uv run python -m src.extract
Input:  data/pr_templates_clean/
Output: data/features.jsonl, data/processed_filenames.txt, data/extraction_failed.csv
"""

import asyncio
import csv
import json
from pathlib import Path
from typing import IO

from google import genai

from .config import (
    EXTRACTION_FAILED_LOG,
    FEATURES_OUTPUT,
    GEMINI_API_KEY,
    PR_TEMPLATES_CLEAN_DIR,
    PROCESSED_LOG,
    require,
)
from .schema import PRTemplateFeatures

require("GEMINI_API_KEY")

CONCURRENT_REQUESTS = 40
MAX_TRANSIENT_RETRIES = 2

EXTRACTION_PROMPT = """Analyze this GitHub Pull Request template and extract its features.

Focus on what the template ASKS contributors to provide, not what it tells them about the project.
If a section is ambiguous, make your best judgment based on the apparent intent.

Template:
---
{template_content}
---"""


def classify_api_error(err: Exception) -> str:
    """
    Classify API failures as transient/permanent/unknown.

    Policy: unknown errors are treated as retryable to avoid silent data loss.
    """
    text = str(err).lower()
    transient_markers = (
        "timeout",
        "timed out",
        "rate limit",
        "429",
        "503",
        "unavailable",
        "temporar",
        "connection reset",
        "connection aborted",
        "network",
    )
    permanent_markers = (
        "invalid",
        "schema",
        "validation",
        "bad request",
        "not found",
        "404",
        "forbidden",
        "permission",
        "unauthorized",
    )

    if any(marker in text for marker in transient_markers):
        return "transient"
    if any(marker in text for marker in permanent_markers):
        return "permanent"
    return "unknown"


async def process_file(
    idx: int,
    total: int,
    client: genai.Client,
    file_path: Path,
    write_lock: asyncio.Lock,
    outfile: IO[str],
    processed_out: IO[str],
    failed_out: IO[str],
):
    """Process a single template file."""
    filename = file_path.name

    try:
        try:
            content = file_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            print(f"Encoding error for {filename}: not valid UTF-8")
            async with write_lock:
                csv.writer(failed_out).writerow([filename, "encoding_error"])
                failed_out.flush()
                processed_out.write(filename + "\n")
                processed_out.flush()
            return

        if len(content.strip()) < 10:
            async with write_lock:
                processed_out.write(filename + "\n")
                processed_out.flush()
            return

        prompt = EXTRACTION_PROMPT.format(template_content=content)

        try:
            response = None
            for attempt in range(MAX_TRANSIENT_RETRIES + 1):
                try:
                    response = await client.aio.models.generate_content(
                        model="gemini-2.5-flash-lite-preview-09-2025",
                        contents=prompt,
                        config={
                            "response_mime_type": "application/json",
                            "response_schema": PRTemplateFeatures,
                            "temperature": 0,
                            "max_output_tokens": 2000,
                        },
                    )
                    break
                except Exception as e:
                    error_class = classify_api_error(e)
                    if error_class != "transient" or attempt >= MAX_TRANSIENT_RETRIES:
                        raise
                    wait_seconds = 2**attempt
                    print(
                        f"Transient API error for {filename}; retrying in {wait_seconds}s "
                        f"({attempt + 1}/{MAX_TRANSIENT_RETRIES + 1}): {e}"
                    )
                    await asyncio.sleep(wait_seconds)

            if response is None:
                raise RuntimeError("No API response received")

            # Check for runaway token generation (Gemini bug with certain inputs)
            if (response.candidates and
                response.candidates[0].finish_reason.name == "MAX_TOKENS"):
                print(f"Skipped {filename}: MAX_TOKENS (runaway generation)")
                # Permanent skip by design: this failure mode is deterministic for a given file.
                async with write_lock:
                    csv.writer(failed_out).writerow([filename, "max_tokens"])
                    failed_out.flush()
                    processed_out.write(filename + "\n")
                    processed_out.flush()
                return

            try:
                features = PRTemplateFeatures.model_validate_json(response.text)
            except Exception as e:
                # At temperature=0 this is typically deterministic for a given input/model response.
                # Marking processed avoids endless retries on files that never validate.
                print(f"Schema error for {filename}: {e}")
                async with write_lock:
                    csv.writer(failed_out).writerow([filename, f"schema_error: {e}"])
                    failed_out.flush()
                    processed_out.write(filename + "\n")
                    processed_out.flush()
                return

            record = features.model_dump(mode="json")
            record["filename"] = filename

        except Exception as e:
            error_class = classify_api_error(e)
            reason = {
                "transient": "api_transient",
                "permanent": "api_error",
                "unknown": "api_unknown",
            }[error_class]
            print(f"API error for {filename} ({reason}): {e}")
            async with write_lock:
                csv.writer(failed_out).writerow([filename, f"{reason}: {e}"])
                failed_out.flush()
                # Processing policy:
                # - transient/unknown API failures are retryable, so do NOT mark processed
                # - deterministic failures are terminal for this file, so mark processed
                if reason == "api_error":
                    processed_out.write(filename + "\n")
                    processed_out.flush()
            return

        async with write_lock:
            outfile.write(json.dumps(record) + "\n")
            processed_out.write(filename + "\n")
            outfile.flush()
            processed_out.flush()

            if idx % 50 == 0:
                print(f"Processed {idx}/{total}: {filename}")

    except Exception as e:
        print(f"Error processing {filename}: {e}")
        async with write_lock:
            csv.writer(failed_out).writerow([filename, f"unexpected_error: {e}"])
            failed_out.flush()
            # Keep this retryable: unexpected local failures may be transient.


async def extract_features():
    """Main extraction pipeline."""
    client = genai.Client(api_key=GEMINI_API_KEY)

    if not PR_TEMPLATES_CLEAN_DIR.exists():
        print(f"Input directory not found: {PR_TEMPLATES_CLEAN_DIR}")
        print("Run clean.py first.")
        return

    files = list(PR_TEMPLATES_CLEAN_DIR.glob("*.md"))
    print(f"Found {len(files)} templates.")

    # Load already-processed files
    processed: set[str] = set()

    if PROCESSED_LOG.exists():
        for line in PROCESSED_LOG.read_text().splitlines():
            if line.strip():
                processed.add(line.strip())
    elif FEATURES_OUTPUT.exists():
        print("Rebuilding index from features.jsonl...")
        skipped_invalid_lines = 0
        for line in FEATURES_OUTPUT.read_text().splitlines():
            try:
                data = json.loads(line)
                processed.add(data["filename"])
            except (json.JSONDecodeError, KeyError):
                skipped_invalid_lines += 1
        if skipped_invalid_lines:
            print(f"Warning: skipped {skipped_invalid_lines} invalid lines in {FEATURES_OUTPUT}")
        PROCESSED_LOG.write_text("\n".join(sorted(processed)) + "\n")

    print(f"Already processed: {len(processed)}")

    files_to_process = [f for f in files if f.name not in processed]
    print(f"Remaining: {len(files_to_process)}")

    if not files_to_process:
        print("Nothing to do.")
        return

    write_lock = asyncio.Lock()

    with open(FEATURES_OUTPUT, "a", encoding="utf-8") as outfile, \
         open(PROCESSED_LOG, "a", encoding="utf-8") as processed_out, \
         open(EXTRACTION_FAILED_LOG, "a", encoding="utf-8", newline="") as failed_out:

        if failed_out.tell() == 0:
            csv.writer(failed_out).writerow(["filename", "reason"])
            failed_out.flush()

        queue: asyncio.Queue[tuple[int, Path] | None] = asyncio.Queue()
        total = len(files_to_process)
        worker_count = min(CONCURRENT_REQUESTS, total)

        async def worker() -> None:
            while True:
                item = await queue.get()
                if item is None:
                    queue.task_done()
                    break

                idx, file_path = item
                try:
                    await process_file(
                        idx=idx,
                        total=total,
                        client=client,
                        file_path=file_path,
                        write_lock=write_lock,
                        outfile=outfile,
                        processed_out=processed_out,
                        failed_out=failed_out,
                    )
                finally:
                    queue.task_done()

        workers = [asyncio.create_task(worker()) for _ in range(worker_count)]
        for i, file_path in enumerate(files_to_process, start=1):
            await queue.put((i, file_path))
        for _ in range(worker_count):
            await queue.put(None)

        await queue.join()
        await asyncio.gather(*workers)

    print("Done.")


if __name__ == "__main__":
    asyncio.run(extract_features())
