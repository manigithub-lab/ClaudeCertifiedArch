"""
Milestone 4: Batch processing with the Message Batches API.

Demonstrates:
  - Submitting 100 documents as a single batch (cheaper, parallel)
  - Polling for completion with live progress
  - Matching results back to documents via custom_id
  - Handling failures by custom_id and resubmitting with chunking
  - SLA calculation (target: 100 docs in < 15 minutes)

Run from Ex3/ directory:
    python test_milestone4.py
"""
import json
from pathlib import Path
from batch_processor import run_pipeline, resubmit_failures, wait_for_batch, retrieve_results

BASE_DIR = Path(__file__).parent
BATCH_FILE = BASE_DIR / "sample_documents" / "batch_100.jsonl"
SLA_MINUTES = 15


def load_batch() -> tuple[dict[str, str], dict[str, dict]]:
    """Load batch_100.jsonl. Returns (documents, expected_metadata) dicts."""
    documents: dict[str, str] = {}
    metadata: dict[str, dict] = {}

    with BATCH_FILE.open(encoding="utf-8") as f:
        for line in f:
            paper = json.loads(line)
            documents[paper["id"]] = paper["document"]
            metadata[paper["id"]] = paper["metadata"]

    return documents, metadata


def print_accuracy(extractions: dict, metadata: dict) -> None:
    """Compare extracted methodology_type against expected type."""
    correct = 0
    total = 0
    by_type: dict[str, dict[str, int]] = {}

    for cid, extraction in extractions.items():
        # Skip chunk IDs (e.g., paper-061-chunk0) — they use the base paper ID
        base_id = cid.split("-chunk")[0]
        if base_id not in metadata:
            continue

        total += 1
        expected = metadata[base_id]["type"]
        got = extraction.get("methodology_type", "missing")

        if expected not in by_type:
            by_type[expected] = {"correct": 0, "total": 0}
        by_type[expected]["total"] += 1

        if got == expected:
            correct += 1
            by_type[expected]["correct"] += 1

    if total == 0:
        return

    overall = correct / total * 100
    print(f"\n  Methodology type accuracy: {correct}/{total} ({overall:.1f}%)")
    print(f"  {'Type':<15} {'Correct':<10} {'Total':<10} {'Accuracy'}")
    print(f"  {'-'*15} {'-'*10} {'-'*10} {'-'*10}")
    for t, counts in sorted(by_type.items()):
        acc = counts["correct"] / counts["total"] * 100 if counts["total"] else 0
        print(f"  {t:<15} {counts['correct']:<10} {counts['total']:<10} {acc:.1f}%")


def main():
    # Generate batch file if missing
    if not BATCH_FILE.exists():
        print("batch_100.jsonl not found — generating...")
        import batch_generator
        batch_generator.main()

    documents, metadata = load_batch()

    types = [m["type"] for m in metadata.values()]
    oversized_count = sum(1 for m in metadata.values() if m.get("oversized"))
    no_doi_count = sum(1 for m in metadata.values() if not m.get("has_doi"))

    print(f"Loaded {len(documents)} documents:")
    print(f"  quantitative={types.count('quantitative')}  "
          f"review={types.count('review')}  "
          f"qualitative={types.count('qualitative')}")
    print(f"  oversized (need chunking): {oversized_count}")
    print(f"  no DOI (preprints):        {no_doi_count}")

    # Run the batch pipeline
    print(f"\n{'='*60}")
    print("Starting batch pipeline...")
    print("="*60)

    result = run_pipeline(documents, poll_interval_sec=10)

    # Summary
    elapsed_min = result.processing_time_seconds / 60
    sla_met = elapsed_min <= SLA_MINUTES

    print(f"\n{'='*60}")
    print("BATCH RESULTS")
    print("="*60)
    print(f"  Batch ID:         {result.batch_id}")
    print(f"  Submitted:        {result.total_submitted}")
    print(f"  Succeeded:        {result.succeeded}")
    print(f"  Failed:           {result.failed}")
    print(f"  Time:             {elapsed_min:.1f} min")
    print(f"  SLA ({SLA_MINUTES} min):     {'PASSED' if sla_met else 'FAILED'}")
    print(f"  Cost note:        Batch API charges 50% less than synchronous")

    # Sample results
    print(f"\nSample extractions (first 5):")
    for cid, extraction in list(result.extractions.items())[:5]:
        base_id = cid.split("-chunk")[0]
        meta = metadata.get(base_id, {})
        expected_type = meta.get("type", "?")
        got_type = extraction.get("methodology_type", "?")
        match = "[OK]  " if got_type == expected_type else "[DIFF]"
        print(
            f"  {match} {cid:<15}  "
            f"type={got_type:<15}  "
            f"sample_size={str(extraction.get('sample_size')):<8}  "
            f"doi={'yes' if extraction.get('doi') else 'null'}"
        )

    # Accuracy breakdown
    print_accuracy(result.extractions, metadata)

    # Handle failures
    if result.failed > 0:
        print(f"\n{result.failed} request(s) failed:")
        for cid, error in list(result.errors.items())[:5]:
            print(f"  {cid}: {str(error)[:80]}")

        # Resubmit failed docs with chunking
        retry_id = resubmit_failures(
            failed_ids=list(result.errors.keys()),
            original_documents=documents,
        )
        if retry_id:
            print(f"\nRetry batch submitted: {retry_id}")
            print("Waiting for retry batch...")
            wait_for_batch(retry_id, poll_interval_sec=10)
            retry_extractions, retry_errors = retrieve_results(retry_id)
            print(f"Retry: {len(retry_extractions)} succeeded, {len(retry_errors)} still failed")
    else:
        print("\nNo failures — all requests succeeded on first submission.")

    # Key insight
    print(f"\n{'='*60}")
    print("KEY INSIGHT:")
    print(f"""
  custom_id is the contract between submission and results.
  Each request gets a custom_id you define (e.g., "paper-042").
  Each result comes back with that same custom_id.
  Failures are identified by custom_id — you know exactly which
  documents failed and can resubmit just those, optionally with
  modifications like chunking long documents into shorter pieces.

  Batch vs synchronous for 100 papers:
    Synchronous:  sequential, blocks, full per-token price
    Batch:        parallel, async, 50% cheaper per token
    Trade-off:    results take up to 24h (in practice: minutes for 100)
    """)


if __name__ == "__main__":
    main()
