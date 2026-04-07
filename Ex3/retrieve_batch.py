"""
Retrieve results for a batch you already submitted.

Usage:
    python retrieve_batch.py msgbatch_019VPei2e5FvhkLz7TrMN2H4

If the batch is still processing, prints current status and exits.
If the batch is done, retrieves results, prints a summary, and saves
extractions to batch_results.json.
"""
import json
import sys
from pathlib import Path
from extractor import client
from batch_processor import retrieve_results

if len(sys.argv) < 2:
    print("Usage: python retrieve_batch.py <batch_id>")
    print("       batch_id looks like: msgbatch_01...")
    sys.exit(1)

batch_id = sys.argv[1]

print(f"Checking {batch_id}...")
batch = client.messages.batches.retrieve(batch_id)
counts = batch.request_counts

print(f"Status:     {batch.processing_status}")
print(f"Processing: {counts.processing}")
print(f"Succeeded:  {counts.succeeded}")
print(f"Errored:    {counts.errored}")

if batch.processing_status != "ended":
    print("\nBatch still running. Check again in a few minutes:")
    print(f"  python retrieve_batch.py {batch_id}")
    sys.exit(0)

# Batch is done — retrieve results
print("\nBatch complete. Retrieving results...")
extractions, errors = retrieve_results(batch_id)

print(f"Succeeded: {len(extractions)}")
print(f"Failed:    {len(errors)}")

# Print sample
for i, (cid, ext) in enumerate(list(extractions.items())[:3]):
    print(f"\n  {cid}: {ext.get('methodology_type')} | "
          f"sample_size={ext.get('sample_size')} | "
          f"doi={'yes' if ext.get('doi') else 'null'}")

# Save all results
out_path = Path(__file__).parent / "batch_results.json"
with out_path.open("w", encoding="utf-8") as f:
    json.dump({"batch_id": batch_id, "extractions": extractions, "errors": errors}, f, indent=2)
print(f"\nFull results saved → {out_path}")
