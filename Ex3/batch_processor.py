"""
Message Batches API workflow for bulk document extraction.

Synchronous vs batch:
  Synchronous: 100 docs × ~3s each = 5+ min sequential, blocks your process
  Batches API: submit all 100 at once, Anthropic processes them in parallel
  Cost:        50% cheaper per token

The custom_id contract:
  You assign a custom_id to each request before submission.
  Every result comes back with that same custom_id.
  When some fail, you know WHICH ones — by their custom_id.
  Without custom_id, partial failures are unrecoverable.

API flow:
  1. client.messages.batches.create(requests=[...]) → batch_id
  2. client.messages.batches.retrieve(batch_id) → poll processing_status
  3. client.messages.batches.results(batch_id)  → iterate results by custom_id
"""
import re
import time
from dataclasses import dataclass, field

from extractor import TOOL_DEFINITION, SYSTEM_PROMPT, MODEL, client

# Self-imposed word budget per request.
# Documents above this are split into chunks before submission.
MAX_WORDS_PER_REQUEST = 1000


@dataclass
class BatchProcessingResult:
    batch_id: str
    total_submitted: int
    succeeded: int
    failed: int
    processing_time_seconds: float
    extractions: dict = field(default_factory=dict)  # custom_id → raw extraction dict
    errors: dict = field(default_factory=dict)        # custom_id → error message


def prepare_requests(documents: dict[str, str]) -> list[dict]:
    """Convert {custom_id: document_text} to the Batches API request format."""
    return [
        {
            "custom_id": custom_id,
            "params": {
                "model": MODEL,
                "max_tokens": 1024,
                "system": SYSTEM_PROMPT,
                "tools": [TOOL_DEFINITION],
                "tool_choice": {"type": "tool", "name": "extract_paper_metadata"},
                "messages": [{"role": "user", "content": document}],
            },
        }
        for custom_id, document in documents.items()
    ]


def chunk_document(document: str, max_words: int = MAX_WORDS_PER_REQUEST) -> list[str]:
    """Split a long document into sections at header boundaries.

    Each chunk prepends the paper header (title/authors/doi) so the model
    has context regardless of which section it's processing.

    Strategy: split at all-caps section headers (METHODS, RESULTS, etc.).
    """
    if len(document.split()) <= max_words:
        return [document]

    lines = document.split("\n")
    header_lines = [
        line for line in lines[:8]
        if any(kw in line.upper() for kw in ["TITLE", "AUTHORS", "DOI", "JOURNAL", "PUBLISHED", "BY:"])
    ] or lines[:5]
    header = "\n".join(header_lines)

    # Split at lines that look like section headers (all caps, ≥3 chars)
    sections = re.split(r"\n(?=[A-Z][A-Z ]{2,}(?:\s*[\(:]\s*|\n))", document)

    chunks = []
    current = header + "\n"
    current_words = len(header.split())

    for section in sections:
        section_words = len(section.split())
        if current_words + section_words > max_words and current.strip() != header.strip():
            chunks.append(current.strip())
            current = header + "\n\n" + section
            current_words = len(header.split()) + section_words
        else:
            current += "\n\n" + section
            current_words += section_words

    if current.strip() and current.strip() != header.strip():
        chunks.append(current.strip())

    return chunks or [document]


def submit_batch(requests: list[dict]) -> str:
    """Submit requests to the Batches API. Returns the batch_id."""
    batch = client.messages.batches.create(requests=requests)
    return batch.id


def wait_for_batch(batch_id: str, poll_interval_sec: int = 10) -> object:
    """Poll until the batch finishes processing. Prints live progress.

    Returns the final batch status object.
    Batch processing_status transitions: "in_progress" → "ended"
    """
    print(f"  Polling {batch_id} every {poll_interval_sec}s...")
    while True:
        batch = client.messages.batches.retrieve(batch_id)
        counts = batch.request_counts
        print(
            f"  [{batch.processing_status:12s}] "
            f"processing={counts.processing:4d}  "
            f"succeeded={counts.succeeded:4d}  "
            f"errored={counts.errored:4d}"
        )
        if batch.processing_status == "ended":
            return batch
        time.sleep(poll_interval_sec)


def retrieve_results(batch_id: str) -> tuple[dict, dict]:
    """Retrieve all results from a completed batch.

    Streams results from the API — each item has a custom_id matching
    what you sent, plus the model's response.

    Returns:
        extractions: {custom_id: raw_extraction_dict}  (succeeded)
        errors:      {custom_id: error_message}         (failed)
    """
    extractions = {}
    errors = {}

    for result in client.messages.batches.results(batch_id):
        cid = result.custom_id

        if result.result.type == "succeeded":
            for block in result.result.message.content:
                if block.type == "tool_use":
                    extractions[cid] = block.input
                    break
        else:
            errors[cid] = str(result.result.error)

    return extractions, errors


def resubmit_failures(
    failed_ids: list[str],
    original_documents: dict[str, str],
) -> str | None:
    """Chunk oversized failed documents and resubmit them as a new batch.

    Chunk IDs use the pattern "{original_id}-chunk{n}" so you can
    reassemble per-chunk results into a per-document extraction.

    Returns a new batch_id, or None if there are no failures to resubmit.
    """
    if not failed_ids:
        return None

    print(f"\n  Resubmitting {len(failed_ids)} failed IDs with chunking...")

    retry_docs: dict[str, str] = {}
    for doc_id in failed_ids:
        if doc_id not in original_documents:
            continue
        chunks = chunk_document(original_documents[doc_id])
        for i, chunk in enumerate(chunks):
            retry_docs[f"{doc_id}-chunk{i}"] = chunk

    if not retry_docs:
        return None

    print(f"  Split {len(failed_ids)} docs → {len(retry_docs)} chunks")
    requests = prepare_requests(retry_docs)
    return submit_batch(requests)


def run_pipeline(
    documents: dict[str, str],
    poll_interval_sec: int = 10,
) -> BatchProcessingResult:
    """Run the full batch extraction pipeline end-to-end.

    Steps:
      1. Separate oversized documents and chunk them
      2. Submit all (normal + chunks) as a single batch
      3. Poll until the batch finishes
      4. Retrieve and return results
    """
    start = time.time()

    normal = {k: v for k, v in documents.items() if len(v.split()) <= MAX_WORDS_PER_REQUEST}
    oversized = {k: v for k, v in documents.items() if len(v.split()) > MAX_WORDS_PER_REQUEST}

    all_docs: dict[str, str] = dict(normal)

    if oversized:
        print(f"  {len(oversized)} docs exceed {MAX_WORDS_PER_REQUEST} words — chunking first")
        for doc_id, doc in oversized.items():
            chunks = chunk_document(doc)
            for i, chunk in enumerate(chunks):
                all_docs[f"{doc_id}-chunk{i}"] = chunk
        print(f"  After chunking: {len(all_docs)} total requests ({len(normal)} normal + chunks)")

    print(f"\n  Submitting {len(all_docs)} requests...")
    batch_id = submit_batch(prepare_requests(all_docs))
    print(f"  Batch ID: {batch_id}")

    wait_for_batch(batch_id, poll_interval_sec)
    elapsed = time.time() - start

    extractions, errors = retrieve_results(batch_id)

    return BatchProcessingResult(
        batch_id=batch_id,
        total_submitted=len(all_docs),
        succeeded=len(extractions),
        failed=len(errors),
        processing_time_seconds=elapsed,
        extractions=extractions,
        errors=errors,
    )
