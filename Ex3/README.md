# Exercise 3: Structured Data Extraction Pipeline

Build a Python pipeline that reads research papers and extracts structured metadata using Claude's `tool_use` feature as a **schema enforcement trick** — not to call real tools, but to guarantee typed, validated JSON output every time.

---

## Overview

| Milestone | Concept | Files | Key Learning |
|-----------|---------|-------|--------------|
| 1 | Tool Schema Design | `extractor.py`, `schemas.py` | `tool_choice: force` guarantees structured output |
| 2 | Validation-Retry Loop | `validator.py` | Format errors are retryable; hallucinations are not |
| 3 | Few-Shot Examples | `few_shot.py` | Examples in system prompt, not conversation turns |
| 4 | Message Batches API | `batch_processor.py` | `custom_id` makes partial failure recovery possible |
| 5 | Confidence Routing | `confidence_router.py` | Model self-confidence as a routing signal, not a guarantee |

---

## Files

```
Ex3/
├── extractor.py              # M1: tool_use extraction with forced schema
├── schemas.py                # M1: Pydantic model + cross-field validators
├── validator.py              # M2: validation-retry loop with RetryStats
├── few_shot.py               # M3: few-shot examples injected into system prompt
├── batch_processor.py        # M4: Message Batches API with custom_id tracking
├── confidence_router.py      # M5: extended schema + routing decision logic
├── retrieve_batch.py         # M4: utility to poll and retrieve batch results
├── sample_documents/         # Sample research papers for testing
│   ├── paper_a.txt
│   ├── paper_b.txt
│   └── paper_c.txt
└── test_documents/           # Tricky edge-case documents
    ├── ambiguous_meta.txt    # Review paper that mentions pooled numbers
    ├── tricky_a.txt          # Wrong type formatting (year as string)
    └── tricky_b.txt          # Authors as a string instead of list
```

---

## Setup

```bash
cd Ex3

# Install dependencies
pip install anthropic pydantic

# Set your API key
export ANTHROPIC_API_KEY="sk-ant-your-key-here"
```

---

## Running Each Milestone

### Milestone 1: Tool Schema Design

```bash
pytest test_milestone1.py -v
```

**What to observe:** Claude returns a fully typed JSON object matching the `PaperExtraction` schema — not a prose response. The `tool_choice: {"type": "tool", "name": "extract_paper_metadata"}` in `extractor.py` is what forces this.

**Key insight:** The tool is never executed. It's a schema, not a function. Defining it forces Claude to fill in your fields with your types.

---

### Milestone 2: Validation-Retry Loop

```bash
pytest test_milestone2.py -v
```

**What to observe:** `tricky_a.txt` and `tricky_b.txt` contain format errors (year as string, authors as string). The retry loop corrects them. `RetryStats` records how many attempts each document needed.

**Key insight:** Retry works only for format errors (data exists, wrong type). Hallucinations — where the data is not in the document — cannot be fixed by retrying with the same document.

---

### Milestone 3: Few-Shot Examples

```bash
pytest test_milestone3.py -v
```

**What to observe:** `ambiguous_meta.txt` is a review paper that mentions "2,104 pooled participants from 24 studies." Without few-shot, Claude may return `sample_size: 2104`. With few-shot, it correctly returns `sample_size: null` (a review didn't collect the data).

**Key insight:** Few-shot examples live in the system prompt, not as conversation turns. Putting them in conversation turns interferes with the `tool_choice` mechanism on the actual document.

---

### Milestone 4: Message Batches API

```bash
pytest test_milestone4.py -v
```

**What to observe:** 100 documents submitted as a single batch. A `batch_id` is returned immediately. The pipeline polls for `processing_status == "ended"`, then retrieves all results. Failed requests are identifiable by their `custom_id`.

**Key insight:** Without `custom_id`, you'd have no way to know which of the 100 results failed. `custom_id` is what makes partial batch failure recoverable.

---

### Milestone 5: Confidence Routing

```bash
pytest test_milestone5.py -v
```

**What to observe:** The extraction schema is extended with a `confidence_scores` field. Claude rates its certainty per field (0.0–1.0). Documents where any critical field (methodology_type, key_findings) scores below 0.7 are routed to human review. Others are auto-approved.

**Key insight:** Model confidence is a routing signal, not a quality guarantee. Low scores correlate with genuine uncertainty. Use it to prioritize what needs human eyes.

---

## Key Concepts at a Glance

| Concept | Where in Code | What it Does |
|---------|--------------|--------------|
| `tool_choice: force` | `extractor.py` | Forces Claude to call your specific tool — guarantees structured output |
| Nullable fields in `required` | `schemas.py` | Forces explicit `null` vs omission — makes "absent" unambiguous |
| Field description as guardrail | `schemas.py` | "Do NOT fabricate" in description prevents hallucination — type alone is not enough |
| Enum + "other" + detail | `schemas.py` | Standard pattern: known values enumerated, `"other"` + free-text for unknowns |
| `@model_validator` | `schemas.py` | Cross-field validation Pydantic cannot express in schema alone |
| Retry conversation structure | `validator.py` | Append failed `tool_use` as assistant turn + `tool_result` with error as user turn |
| Few-shot in system prompt | `few_shot.py` | Examples guide extraction without interfering with `tool_choice` on the actual document |
| `custom_id` | `batch_processor.py` | Maps each result back to its source document — essential for failure recovery |
| Confidence schema extension | `confidence_router.py` | `copy.deepcopy()` on original schema — never mutate M1-M4 schema |
| Routing thresholds | `confidence_router.py` | Critical fields < 0.7 → human review; avg < 0.7 → human review; else → auto-approve |

---

## Certification Key Points

- **`tool_choice: {"type": "tool", "name": "..."}` is the forcing mechanism.** Without it, Claude may respond in text instead of calling the tool.
- **Nullable fields in `required`** force Claude to return an explicit `null` — you can then distinguish "not found" from "field omitted."
- **The field description IS the hallucination prevention.** Phrases like "Do NOT fabricate", "Null if not present in source document" in the JSON schema description do the work — not the type.
- **Retry is only valid for format errors.** Retrying a hallucination sends the same document, producing a different hallucination. Detect the failure mode before deciding to retry.
- **Batch `custom_id` is not optional.** Without it, partial failures are unidentifiable and unrecoverable.

---

## In-Depth Explanation

See [Explain/Ex3-StructuredExtractionPipeline-Explain.md](../Explain/Ex3-StructuredExtractionPipeline-Explain.md) for a full visual walkthrough with Mermaid diagrams covering every milestone, schema pattern, and certification checkpoint.

---

## Common Pitfalls

| Pitfall | Why | Fix |
|---------|-----|-----|
| Claude returns text instead of JSON | `tool_choice` is `auto` not `force` | Set `tool_choice={"type": "tool", "name": "extract_paper_metadata"}` |
| Nullable field sometimes missing, sometimes null | Field not in `required` list | Add nullable fields to `required` with `"type": ["string", "null"]` |
| Retry loop runs forever | No `max_retries` guard | `validator.py` caps at 2 retries — check `RetryStats.final_status` |
| Batch results in wrong order | Assuming result order matches submission order | Always map results by `custom_id`, not by index |
| Confidence score always high | Model overconfidence is normal | Use low scores (< 0.5) as routing signal; do not expect calibrated probabilities |
