# Ex3 — Structured Data Extraction Pipeline
## Visual Explanation for Certification Preparation

---

## What Was Built

A Python pipeline that reads research papers and extracts structured metadata fields
(title, authors, methodology type, DOI, etc.) using Claude's `tool_use` feature — not to
call real tools, but as a **schema enforcement trick** that guarantees typed, validated JSON output.

**The key insight separating Ex3 from Ex1:**

| Ex1 (Agentic Loop) | Ex3 (Extraction Pipeline) |
|---|---|
| Claude decides which tool to call | YOU define the schema; Claude fills it in |
| Tools do real work (transfer money) | The "tool" is never executed — it's a schema |
| You react to what Claude requests | Claude reacts to your schema definition |
| Output is text + side effects | Output is guaranteed structured data |

---

## The 5 Milestones at a Glance

```mermaid
graph LR
    M1["Milestone 1<br/>Tool Schema Design<br/>Force structured output"] --> M2
    M2["Milestone 2<br/>Validation-Retry Loop<br/>Catch and fix bad output"] --> M3
    M3["Milestone 3<br/>Few-Shot Examples<br/>Teach by showing"] --> M4
    M4["Milestone 4<br/>Message Batches API<br/>Scale to 100 documents"] --> M5
    M5["Milestone 5<br/>Confidence Scores<br/>Route uncertain results"]

    style M1 fill:#dbeafe,stroke:#3b82f6
    style M2 fill:#dcfce7,stroke:#22c55e
    style M3 fill:#fef9c3,stroke:#eab308
    style M4 fill:#fee2e2,stroke:#ef4444
    style M5 fill:#f3e8ff,stroke:#a855f7
```

---

## Milestone 1 — Tool Schema Design for Structured Output (`extractor.py`, `schemas.py`)

### The Core Pattern: Tool Use as Schema Trick

You define a tool with a JSON schema describing the exact fields you want. Claude is forced to
call this tool. The result is guaranteed structured JSON — not a blob of prose.

```mermaid
flowchart TD
    subgraph "What Claude thinks is happening"
        A["User gives me a paper<br/>I should call the tool<br/>to extract its metadata"]
    end

    subgraph "What is actually happening"
        B["Developer defines a schema<br/>Claude must fill in EVERY field<br/>Python receives typed JSON<br/>Tool is never executed"]
    end

    Schema["TOOL_DEFINITION<br/>(JSON Schema)<br/><br/>title: string<br/>authors: array of strings<br/>publication_year: integer<br/>methodology_type: enum<br/>doi: string|null<br/>..."] --> Claude["Claude API call<br/>tool_choice: force this tool"]
    Claude --> Output["Guaranteed output:<br/>{ title: string, authors: [...], doi: null or string, ... }"]
```

### `tool_choice` — The Forcing Mechanism

```python
response = client.messages.create(
    tools=[TOOL_DEFINITION],
    tool_choice={"type": "tool", "name": "extract_paper_metadata"},  # FORCE it
    messages=[{"role": "user", "content": document}]
)
```

```mermaid
graph TD
    subgraph "tool_choice options"
        Auto["type: auto<br/>Claude decides whether to use a tool<br/>(or just respond in text)"]
        Any["type: any<br/>Claude MUST call a tool<br/>(picks which one)"]
        Specific["type: tool + name<br/>Claude MUST call THIS specific tool<br/>✓ Used in Ex3 — guarantees schema"]
    end

    style Specific fill:#dcfce7,stroke:#22c55e
```

> **Certification key point:** `tool_choice: {"type": "tool", "name": "..."}` forces Claude
> to call that exact tool, guaranteeing structured output every time. Without it, Claude
> might just respond in text.

### Why `tool_use` Instead of Asking for JSON in Prose?

| Approach | What you get | Problem |
|---|---|---|
| "Return JSON" in prompt | JSON blob in text | Claude chooses the structure; fields vary |
| JSON mode (if available) | Valid JSON | Still Claude's chosen structure |
| `tool_use` + schema | **Your exact fields, your types, required/optional enforced** | None — this is the right tool |

### Three Critical Schema Patterns

**Pattern 1 — Nullable fields in `required` list**

```json
"required": ["title", "authors", "doi", "sample_size", "dataset_name"]
```

Putting nullable fields in `required` forces Claude to make an **explicit decision**:
either return a value or return `null`. Without it, Claude might just omit the field entirely,
making `null` and "absent" indistinguishable.

```mermaid
graph LR
    subgraph "❌ doi NOT in required"
        A["If doi not found:<br/>Claude might just<br/>omit the field<br/>→ {} has no 'doi' key<br/>→ absent = unknown"]
    end
    subgraph "✓ doi IN required (with type: string|null)"
        B["If doi not found:<br/>Claude MUST return<br/>doi: null<br/>→ explicit decision<br/>→ null = confirmed absent"]
    end
    style A fill:#fee2e2
    style B fill:#dcfce7
```

**Pattern 2 — Enum + "other" + detail**

```json
"methodology_type": {
    "enum": ["quantitative", "qualitative", "mixed", "review", "other"]
},
"methodology_detail": {
    "type": ["string", "null"],
    "description": "Required when methodology_type is 'other'. Null otherwise."
}
```

```mermaid
graph TD
    MT["methodology_type value?"]

    MT -->|"quantitative / qualitative / mixed / review"| Known["Known case<br/>methodology_detail: null"]
    MT -->|"other"| Unknown["Novel/unknown methodology<br/>methodology_detail: 'describe it here'<br/>(required — schema enforces this)"]

    style Known fill:#dbeafe
    style Unknown fill:#fef9c3
```

> This is a **standard extensible enum pattern** — known values are enumerated; unknown cases
> get `"other"` with a free-text detail field. The schema handles both without breaking.

**Pattern 3 — Field descriptions are the primary hallucination prevention mechanism**

```json
"doi": {
    "type": ["string", "null"],
    "description": "DOI if explicitly present in the document (e.g., '10.1016/j.example.2023.001'). Null if not present. Do NOT fabricate or guess a DOI."
}
```

```mermaid
flowchart TD
    Paper["Paper has no DOI section"]

    Weak["Weak description:<br/>'DOI of the paper'"] --> Hallucinate["Model invents:<br/>doi: '10.1234/fake.2023.001'<br/>Looks real, is wrong"]
    Strong["Strong description:<br/>'Null if not present. Do NOT fabricate.'"] --> Correct["Model returns:<br/>doi: null<br/>Correct — no DOI in document"]

    style Weak fill:#fee2e2
    style Strong fill:#dcfce7
    style Hallucinate fill:#fee2e2
    style Correct fill:#dcfce7
```

> **Certification key point:** The field description IS the instruction to the model.
> Phrases like "Do NOT fabricate", "Only return if explicitly stated", "Null if not present in
> source document" are what prevent hallucination. The schema type alone is not enough.

### The 11-Field Schema at a Glance

```mermaid
graph TD
    Schema["PaperExtraction Schema"]

    Schema --> Required["Always Present<br/>(must have a value)"]
    Schema --> Nullable["Sometimes Present<br/>(explicit null if absent)"]

    Required --> R1["title: string"]
    Required --> R2["authors: list of strings<br/>min 1 item"]
    Required --> R3["publication_year: integer<br/>1900-2030"]
    Required --> R4["venue: string"]
    Required --> R5["methodology_type: enum<br/>5 values"]
    Required --> R6["abstract_summary: string<br/>1-3 sentences"]
    Required --> R7["key_findings: list of strings<br/>2-5 items"]

    Nullable --> N1["methodology_detail: string|null<br/>Only when type==other"]
    Nullable --> N2["dataset_name: string|null<br/>Null for review papers"]
    Nullable --> N3["sample_size: integer|null<br/>Null if review or not stated"]
    Nullable --> N4["doi: string|null<br/>Null if not in document"]
```

### Pydantic Cross-Field Validation

`schemas.py` adds a `@model_validator` that JSON schema alone cannot express:

```python
@model_validator(mode="after")
def detail_required_for_other(self) -> "PaperExtraction":
    if self.methodology_type == "other" and not self.methodology_detail:
        raise ValueError(
            "methodology_detail is required when methodology_type is 'other'"
        )
    return self
```

```mermaid
flowchart LR
    Input["methodology_type: 'other'<br/>methodology_detail: null"] --> PydanticCheck{model_validator}
    PydanticCheck -->|"type==other AND detail==null"| Fail["ValidationError:<br/>detail required for 'other'<br/>→ triggers retry loop"]
    PydanticCheck -->|"type==other AND detail present or type != other"| Pass["Valid PaperExtraction"]
```

---

## Milestone 2 — Validation-Retry Loop (`validator.py`)

### Two Failure Modes — Only One is Retryable

```mermaid
graph TD
    Output["Claude's extraction output"]

    Output --> FM1["Failure Mode 1:<br/>Format Error (RETRYABLE)<br/><br/>Data EXISTS in the document.<br/>Claude formatted it wrong:<br/>• year: '2023' (str) not 2023 (int)<br/>• authors: 'Smith, J. and Jones' (str)<br/>  not ['Smith, J.', 'Jones'] (list)<br/>• sample_size: '150 participants' (str)<br/>  not 150 (int)"]

    Output --> FM2["Failure Mode 2:<br/>Absent Data (NOT RETRYABLE)<br/><br/>Data is NOT in the document.<br/>Claude invented it:<br/>• doi: '10.1234/fake' (hallucinated)<br/>• sample_size: 42 (invented for<br/>  a review paper with no data)<br/><br/>Retrying sends same document.<br/>Same document → same hallucination."]

    FM1 --> Retry["→ Retry with error message<br/>  Claude corrects the format"]
    FM2 --> NoRetry["→ Do NOT retry<br/>  Report as low-confidence or<br/>  escalate for human review"]

    style FM1 fill:#fef9c3
    style FM2 fill:#fee2e2
    style Retry fill:#dcfce7
    style NoRetry fill:#fee2e2
```

> **Certification key point:** Retrying a hallucination doesn't fix it — it produces a
> different hallucination. Retry is only valid for format errors where the correct data
> exists in the document.

### The Retry Conversation Structure

The retry works by extending the `messages` list — the same pattern as the agentic loop in Ex1.
Claude sees its own failed attempt alongside the specific error, and corrects it.

```mermaid
sequenceDiagram
    participant A as Agent (Python)
    participant C as Claude API
    participant P as Pydantic

    A->>C: messages=[{role:user, content: document}] tool_choice: force extract_paper_metadata

    C-->>A: tool_use block with publication_year as string not int

    A->>P: validate_extraction({publication_year: "2023"})
    P-->>A: ValidationError: field 'publication_year' value is not a valid integer

    Note over A: Build retry conversation: append Claude's failed attempt as assistant turn, append error as tool_result in user turn

    A->>C: messages=[{user: document}, {assistant: tool_use(id=X, bad extraction)}, {user: tool_result(id=X, "Validation failed: year must be int...")}]

    C-->>A: tool_use block with publication_year: 2023 as int (correct)

    A->>P: validate_extraction({publication_year: 2023})
    P-->>A: PaperExtraction ✓
```

### Retry Loop Code Flow

```mermaid
flowchart TD
    Start["extract_with_retry(document, max_retries=2)"] --> Init["messages = [{user: document}]<br/>RetryStats(attempts=0)"]
    Init --> Call["API call with tool_choice: force"]
    Call --> GetBlock{"tool_use block<br/>returned?"}
    GetBlock -->|No| NoTool["stats.final_status = 'no_tool_call'<br/>return None, stats"]
    GetBlock -->|Yes| Validate["PaperExtraction(**block.input)"]

    Validate -->|valid| Success["stats.final_status = 'success'<br/>return PaperExtraction, stats"]
    Validate -->|ValidationError| CheckAttempts{"attempts ≤<br/>max_retries?"}

    CheckAttempts -->|Yes| BuildRetry["Append assistant turn<br/>(failed tool_use block)<br/>Append user turn<br/>(tool_result with error message)"]
    BuildRetry --> Call

    CheckAttempts -->|No| Exhausted["stats.final_status = 'max_retries_exceeded'<br/>return None, stats"]
```

### RetryStats — The Observability Record

```python
@dataclass
class RetryStats:
    attempts: int = 0
    errors_seen: list[str] = []    # each error message per attempt
    resolved: bool = False
    final_status: str              # "success" | "max_retries_exceeded" | "no_tool_call"
```

After running, you can inspect what errors retry fixed:

```
Document        Attempts  Error Type                      Resolved?
tricky_a.txt    2         year: str not int               Yes
tricky_b.txt    2         authors: str not list           Yes
paper_b.txt     1         (no error — doi correctly null) N/A
```

---

## Milestone 3 — Few-Shot Examples (`few_shot.py`)

### Why Few-Shot Helps Structured Extraction

Instructions tell Claude what to do. Examples **show** Claude how to handle specific formats.
Some extraction mistakes cannot be fixed by better instructions alone:

```mermaid
graph TD
    Problem["Review paper mentions<br/>'2,104 pooled participants<br/>from 24 original studies'"]

    Instructions["Instruction alone:<br/>'Use review for literature reviews.<br/>Review papers have no sample_size.'"]
    FewShot["+ Few-shot example:<br/>Document showing similar pooled n<br/>Correct extraction: sample_size=null<br/>Comment: '2,104 are from original studies,<br/>not collected by this review'"]

    Instructions --> Wrong["Model returns:<br/>sample_size: 2104  ← WRONG<br/>It sees a number and uses it"]
    FewShot --> Right["Model returns:<br/>sample_size: null  ← CORRECT<br/>Example showed this exact case"]

    style Wrong fill:#fee2e2
    style Right fill:#dcfce7
```

### The Three Examples and What Each Teaches

```mermaid
graph TD
    FewShot["3 Few-Shot Examples"]

    FewShot --> E1["Example 1: Quantitative RCT<br/>─────────────────────────<br/>Teaches:<br/>• Correct types: int year, list authors, int sample_size<br/>• doi as a real string<br/>• dataset_name when explicitly named"]

    FewShot --> E2["Example 2: Meta-Analysis (KEY)<br/>─────────────────────────<br/>Teaches:<br/>• methodology_type: 'review'<br/>• sample_size: null EVEN when pooled n appears in text<br/>• dataset_name: null for reviews"]

    FewShot --> E3["Example 3: Informal Preprint (KEY)<br/>─────────────────────────<br/>Teaches:<br/>• doi: null when 'No DOI assigned'<br/>• authors: always a list, even from 'Written by: Suresh R, ...' format"]

    style E2 fill:#fef9c3
    style E3 fill:#fef9c3
```

### Where Few-Shot Examples Live — System Prompt, Not Conversation Turns

```mermaid
graph TD
    Option1["Option A: Few-shot as conversation turns<br/><br/>messages = [<br/>  {user: example_1_doc},<br/>  {assistant: tool_use(example_1_extraction)},<br/>  {user: example_2_doc},<br/>  {assistant: tool_use(example_2_extraction)},<br/>  {user: ACTUAL_DOCUMENT}<br/>]"]

    Option2["Option B: Few-shot in system prompt ✓<br/><br/>system = BASE_PROMPT + EXAMPLES_BLOCK<br/>messages = [{user: ACTUAL_DOCUMENT}]"]

    Option1 --> Problem1["Problem: Interacts with tool_choice mechanism<br/>Claude may get confused about which<br/>tool call belongs to the actual document"]
    Option2 --> Good1["Clean: tool_choice applies only to<br/>the user turn (actual document)<br/>Examples guide without interfering"]

    style Option1 fill:#fee2e2
    style Option2 fill:#dcfce7
```

### Before/After Accuracy Impact

The tricky test: a review paper that **mentions numbers** from the studies it reviewed.

| Field | Without Few-Shot | With Few-Shot |
|---|---|---|
| `methodology_type` | `"quantitative"` (wrong — it reviewed others' studies) | `"review"` (correct) |
| `sample_size` | `2104` (pooled n from reviewed studies) | `null` (review didn't collect data) |
| `dataset_name` | `"pooled dataset"` (invented) | `null` (no original dataset) |

---

## Milestone 4 — Message Batches API (`batch_processor.py`)

### Synchronous vs Batch Processing

```mermaid
graph TD
    subgraph "Synchronous (sequential)"
        S1[Paper 1 → wait 3s] --> S2[Paper 2 → wait 3s]
        S2 --> S3[Paper 3 → wait 3s]
        S3 --> SN["...<br/>100 papers × 3s = 5+ minutes<br/>Process blocked the whole time"]
    end

    subgraph "Message Batches API"
        B1["Submit all 100 papers at once<br/>→ batch_id returned immediately<br/>Anthropic processes in parallel<br/>Your process is free to do other work"]
        B1 --> B2["Poll for status:<br/>in_progress → ended"]
        B2 --> B3["Retrieve all results<br/>100 results, each with custom_id<br/>Typical time: 5-15 minutes<br/>Cost: 50% cheaper per token"]
    end
```

### The `custom_id` Contract — Essential for Failure Recovery

Every request you submit gets a `custom_id` you choose. Every result comes back with that same `custom_id`.

```mermaid
sequenceDiagram
    participant Y as Your Code
    participant API as Batches API

    Y->>API: Submit 100 requests [{custom_id: "paper-001", ...}, {custom_id: "paper-042", ...}, {custom_id: "paper-099", ...}]

    API-->>Y: batch_id: "msgbatch_abc123" (immediate, not waiting for results)

    Note over Y,API: ... processing in parallel ...

    Y->>API: retrieve(batch_id)
    API-->>Y: results stream: {custom_id: "paper-001", result: succeeded} / {custom_id: "paper-042", result: errored} / {custom_id: "paper-099", result: succeeded}

    Note over Y: paper-042 failed. You know WHICH one. Resubmit only paper-042.
```

> **Certification key point:** Without `custom_id`, you'd get 100 results with no way to
> know which result belongs to which document, or which ones to resubmit on failure.
> `custom_id` is how partial batch failures become recoverable.

### The Full Batch Pipeline

```mermaid
flowchart TD
    Docs["100 documents<br/>{custom_id: text}"]

    Docs --> SizeCheck{"Any document<br/>> 1000 words?"}

    SizeCheck -->|No| Normal["Normal documents<br/>ready to submit"]
    SizeCheck -->|Yes| Chunk["chunk_document()<br/>Split at section headers:<br/>ABSTRACT / METHODS / RESULTS<br/>Chunk IDs: paper-007-chunk0, chunk1, ..."]

    Normal --> Merge["All requests merged"]
    Chunk --> Merge

    Merge --> Submit["client.messages.batches.create(<br/>  requests=[{custom_id, params}, ...]<br/>)<br/>→ batch_id"]

    Submit --> Poll["wait_for_batch(batch_id)<br/>Print live status every 10s:<br/>in_progress: processing=95 succeeded=5<br/>in_progress: processing=40 succeeded=60<br/>ended: succeeded=98 errored=2"]

    Poll --> Retrieve["retrieve_results(batch_id)<br/>Stream results:<br/>extractions = {custom_id: raw_dict}<br/>errors = {custom_id: error_msg}"]

    Retrieve --> Report["BatchProcessingResult:<br/>total_submitted=100<br/>succeeded=98, failed=2<br/>processing_time_seconds=..."]
```

### Document Chunking Strategy for Oversized Docs

```mermaid
graph TD
    Long["Long document<br/>> 1000 words"] --> Header["Extract header lines<br/>(TITLE, AUTHORS, DOI)"]
    Long --> Split["Split at section headers<br/>(METHODS, RESULTS, DISCUSSION)"]

    Header --> C0["Chunk 0:<br/>header + ABSTRACT<br/>custom_id: paper-007-chunk0"]
    Split --> C1["Chunk 1:<br/>header + METHODS section<br/>custom_id: paper-007-chunk1"]
    Split --> C2["Chunk 2:<br/>header + RESULTS section<br/>custom_id: paper-007-chunk2"]

    C0 & C1 & C2 --> Merge2["After extraction:<br/>Merge chunks:<br/>• title/authors/doi: from chunk0<br/>• methodology/dataset: from chunk1<br/>• key_findings: from chunk2"]
```

### Batch Status Lifecycle

```mermaid
stateDiagram-v2
    [*] --> in_progress: submit_batch() called, batch_id returned immediately

    in_progress --> in_progress: partial results ready, some requests still processing

    in_progress --> ended: all requests processed, some may have errored

    ended --> [*]: retrieve_results() stream custom_id to result pairs
```

---

## Milestone 5 — Confidence Scores & Human Review Routing (`confidence_router.py`)

### The Gap Pydantic Cannot Fill

```mermaid
graph TD
    Pydantic["Pydantic validation<br/>PaperExtraction(**raw_dict)"]

    Pydantic --> Catches["✓ Catches format errors:<br/>• year: str not int<br/>• authors: str not list<br/>• missing required fields"]

    Pydantic --> Misses["✗ Cannot catch:<br/>• Fabricated DOI (valid string format)<br/>• Guessed methodology (valid enum)<br/>• Wrong key findings (valid list of strings)<br/>→ Passes validation, may be wrong"]
```

The solution: ask Claude to self-assess its confidence per field.

### Extended Schema — Adding Confidence Scores

```python
_CONFIDENCE_FIELD = {
    "type": "object",
    "description": "Self-assessed confidence 0.0-1.0 per field...",
    "properties": {
        "title":            {"type": "number", "minimum": 0.0, "maximum": 1.0},
        "methodology_type": {"type": "number", "minimum": 0.0, "maximum": 1.0},
        "doi":              {"type": "number", "minimum": 0.0, "maximum": 1.0},
        "key_findings":     {"type": "number", "minimum": 0.0, "maximum": 1.0},
        ...
    }
}
```

The original `TOOL_DEFINITION` is deep-copied and extended — no mutation of the M1-M4 schema:

```mermaid
graph LR
    Original["TOOL_DEFINITION<br/>(M1 schema)<br/>used by M1-M4 unchanged"]
    Extended["TOOL_WITH_CONFIDENCE<br/>(M5 schema)<br/>deep copy + confidence_scores field added<br/>tool name: extract_paper_with_confidence"]

    Original -->|"copy.deepcopy()"| Extended
```

### The Confidence Scale

```
1.0 — explicitly stated in document, no interpretation needed
0.7 — clearly inferable from context
0.5 — required judgment; ambiguous
0.2 — uncertain; multiple interpretations possible
0.0 — not found; returning null or highly uncertain
```

### Routing Decision Logic

```mermaid
flowchart TD
    Scores["confidence_scores returned:<br/>{ title: 0.95, methodology_type: 0.45, doi: 0.9, key_findings: 0.6 }"]

    Scores --> Critical{"Any CRITICAL field<br/>< 0.7 threshold?<br/>Critical = methodology_type,<br/>key_findings"}

    Critical -->|Yes - methodology_type=0.45| Review["HUMAN REVIEW<br/>reason: critical field<br/>'methodology_type' confidence=0.45"]

    Critical -->|No| AvgCheck{"Average confidence<br/>< 0.7?"}

    AvgCheck -->|Yes| Review2["HUMAN REVIEW<br/>reason: avg confidence<br/>0.XX < threshold 0.70"]

    AvgCheck -->|No| Auto["AUTO APPROVE<br/>all critical fields OK<br/>avg=0.XX"]

    style Review fill:#fee2e2
    style Review2 fill:#fee2e2
    style Auto fill:#dcfce7
```

### Is Model Self-Confidence Reliable?

```mermaid
graph LR
    subgraph "What model self-confidence IS"
        A["Low scores (< 0.5)<br/>correlate with genuine uncertainty<br/>✓ Useful routing signal"]
        B["High scores (> 0.9)<br/>are generally trustworthy<br/>✓ Good for auto-approve"]
    end

    subgraph "What model self-confidence IS NOT"
        C["Not a ground-truth quality metric<br/>Models are often overconfident<br/>(rarely return truly low scores)"]
        D["Not a substitute for<br/>human review of critical decisions"]
    end
```

> **Certification key point:** Use model confidence as a **routing signal** — a way to
> prioritize which extractions need human eyes. Do not treat it as a guarantee of accuracy.
> The value is in catching the cases the model itself is unsure about.

### Expected Routing Behavior by Paper Type

| Paper Type | Expected Low Confidence Fields | Likely Routed To |
|---|---|---|
| Clear empirical study | None | Auto-approve |
| Review / meta-analysis | `methodology_type` (is it review or quantitative?) | Human review |
| Informal preprint | `doi` (absent), `venue` (arXiv vs conference?) | Human review |
| Mixed-methods paper | `methodology_type` (genuinely ambiguous) | Human review |
| Well-structured journal article | None | Auto-approve |

---

## Full Pipeline Architecture — All 5 Milestones Together

```mermaid
graph TD
    Input([Research paper text])

    subgraph "M1: Extraction"
        Input --> Extract["extractor.py<br/>extract_paper(document)<br/>tool_choice: force schema"]
        Extract --> RawDict["Raw dict from Claude<br/>{title, authors, doi, ...}"]
    end

    subgraph "M2: Validation + Retry"
        RawDict --> Validate["validator.py<br/>PaperExtraction(**raw_dict)"]
        Validate -->|ValidationError| Retry["Build retry messages:<br/>• assistant: failed tool_use<br/>• user: tool_result with error<br/>Retry up to 2x"]
        Retry --> Extract
        Validate -->|valid| Validated[PaperExtraction object]
    end

    subgraph "M3: Few-Shot (optional enhancement)"
        FewShot["few_shot.py<br/>build_few_shot_system_prompt()<br/>Examples in system prompt<br/>not in message turns"]
        FewShot -.->|"improves accuracy before extraction"| Extract
    end

    subgraph "M4: Batch Processing"
        Batch["batch_processor.py<br/>100 documents at once<br/>custom_id per document<br/>50% cheaper, parallel"]
        Batch --> BatchResults["BatchProcessingResult<br/>{custom_id: extraction}<br/>for all 100 docs"]
    end

    subgraph "M5: Confidence Routing"
        Validated --> Router["confidence_router.py<br/>extract_with_confidence()<br/>route() decision"]
        Router --> Auto([Auto-approved])
        Router --> HumanReview([Human review queue])
    end
```

---

## Certification Summary Card

| Concept | What to Know |
|---|---|
| **tool_use as schema trick** | Define a tool Claude must fill in. Tool is never executed — it's a schema enforcement mechanism for guaranteed structured output |
| **`tool_choice: force`** | `{"type": "tool", "name": "..."}` forces Claude to call that exact tool. Without it, Claude might respond in text |
| **Nullable in `required`** | Putting nullable fields in `required` forces explicit `null` vs omission. Makes "absent" unambiguous |
| **Field description = guardrail** | "Do NOT fabricate", "Null if not present in document" in the field description is what prevents hallucination — not the type alone |
| **Enum + other + detail** | Standard extensible enum pattern: known values enumerated, `"other"` + detail field handles unknowns without breaking schema |
| **Pydantic cross-field validation** | `@model_validator` catches relationships the JSON schema cannot express (e.g., `other` requires `detail`) |
| **Retryable vs non-retryable errors** | Format error (data exists, wrong type) = retryable. Absent data / hallucination = not retryable (same doc → same hallucination) |
| **Retry conversation structure** | Append failed `tool_use` as `assistant` turn + `tool_result` with error as `user` turn. Claude sees its mistake and corrects it |
| **Few-shot in system prompt** | Examples go in system prompt, not conversation turns — avoids interfering with `tool_choice` on the actual document |
| **Few-shot teaches what instructions can't** | Showing a meta-analysis example with `sample_size: null` teaches the pooled-n distinction better than any instruction |
| **Message Batches API** | Submit N requests at once. Returns `batch_id` immediately. Poll until `processing_status == "ended"`. 50% cheaper, async |
| **`custom_id`** | Your identifier attached to each batch request. Every result comes back with it. Essential for identifying and resubmitting failed requests |
| **Confidence scores** | Extend schema with `confidence_scores: {field: 0.0–1.0}`. Claude rates its own certainty. Use as routing signal, not ground truth |
| **Routing strategy** | Any critical field (methodology_type, key_findings) below 0.7 → human review. Average below 0.7 → human review. Otherwise → auto-approve |
| **Model self-confidence reliability** | Partially reliable. Low scores correlate with genuine uncertainty. High scores are generally trustworthy. Models tend to be overconfident overall |

---

## Teaching Checkpoint Questions (from the Plan)

| After | Question |
|---|---|
| M1 | "Why use tool_use for extraction instead of just asking for JSON in prose?" |
| M2 | "What's the difference between a retryable validation error and a hallucination? Why retry one but not the other?" |
| M3 | "Why do few-shot examples improve structured extraction more than just improving the instruction?" |
| M4 | "What is a custom_id and why is it essential for batch failure handling?" |
| M5 | "Is model confidence self-assessment reliable? What is it actually good for?" |

### Quick Answers

**M1:** Asking for JSON in prose gives you Claude's chosen structure. `tool_use` + schema gives
you *your* exact fields with types and required/optional enforced. You also get explicit `null`
for absent nullable fields — impossible to distinguish from omission in prose JSON.

**M2:** Format error means the data IS in the document, Claude just returned the wrong type
(string vs integer). Retry works because you're sending the same document + telling Claude
exactly what to fix. Hallucination means the data is NOT in the document — retrying with
the same document cannot produce different source data.

**M3:** Instructions are abstract rules. Examples show the exact case Claude is likely to
get wrong — like a meta-analysis mentioning pooled n from 24 studies. An instruction can say
"review papers have no sample_size"; an example proves it with the exact format Claude will see.

**M4:** Without `custom_id`, when 3 of 100 batch requests fail, you only know "3 failed" —
not which 3. `custom_id` lets you iterate results and match `result.custom_id == "paper-042"`
to know exactly which document failed and resubmit only that one.

**M5:** Partially. Models are overconfident (they rarely return very low scores). But when
they DO return a low score (< 0.5), it correlates with genuine uncertainty more than random
chance. Use it to prioritize which extractions to send for human review — not as a quality
guarantee. High confidence (> 0.9) is generally trustworthy.
