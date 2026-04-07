# Ex4 — Multi-Agent Research Pipeline
## Visual Explanation for Certification Preparation

---

## What Was Built

A multi-agent research pipeline where a **Coordinator** (Sonnet) delegates research tasks to
specialized **Subagents** (Haiku), runs them in parallel, then feeds all findings into a
**Synthesis** agent (Sonnet) that produces a structured report — including detecting when two
credible sources contradict each other.

**The key concept progression across all exercises:**

| Exercise | Pattern | Role of Claude |
|---|---|---|
| Ex1 | Agentic loop | Claude requests tools; you execute them |
| Ex2 | Configuration | You configure Claude Code's behavior |
| Ex3 | Extraction pipeline | You define schemas; Claude fills them in |
| **Ex4** | **Multi-agent orchestration** | **Claude coordinates other Claude instances** |

---

## Architecture at a Glance

```mermaid
graph TD
    User([User Research Query]) --> Coordinator

    subgraph "Coordinator — claude-sonnet-4-6"
        Coordinator["coordinator.py<br/>Breaks query into subtasks<br/>Emits delegate_task calls"]
    end

    Coordinator -->|"delegate_task agent_type: web_search"| WS
    Coordinator -->|"delegate_task agent_type: document_analysis"| DA

    subgraph "Subagents — claude-haiku-4-5 (run in parallel)"
        WS["WebSearch Subagent<br/>Mock search results<br/>Extract structured Findings"]
        DA["DocumentAnalysis Subagent<br/>Local research documents<br/>Extract structured Findings"]
    end

    WS -->|"SubagentResult (success + FindingList)"| Coordinator
    DA -->|"SubagentResult (success + FindingList)"| Coordinator

    Coordinator --> Synthesis

    subgraph "Synthesis — claude-sonnet-4-6"
        Synthesis["synthesis.py<br/>Group established findings<br/>Detect conflicts → ContestedFindings<br/>Build SynthesisReport"]
    end

    Synthesis --> Report([SynthesisReport<br/>Established + Contested + Gaps])
```

**Model selection rationale:**

| Agent | Model | Why |
|---|---|---|
| Coordinator | claude-sonnet-4-6 | Needs complex reasoning to decompose queries and delegate strategically |
| WebSearch Subagent | claude-haiku-4-5 | Speed + cost optimized; task is narrow and well-defined |
| DocumentAnalysis Subagent | claude-haiku-4-5 | Same — focused extraction from known documents |
| Synthesis | claude-sonnet-4-6 | Needs nuanced conflict detection across sources |

---

## Milestone 1 — Coordinator + Basic Delegation (`coordinator.py`, `subagents.py`)

### The `delegate_task` Tool — The Coordinator's Only Tool

The coordinator has exactly one tool: `delegate_task`. It uses this to spawn subagents.
This is the key inversion from Ex1: in Ex1, Claude chose tools from a toolbox.
Here, the coordinator's "toolbox" IS the ability to dispatch other agents.

```mermaid
graph LR
    CoordinatorTool["DELEGATE_TASK_TOOL<br/>─────────────────<br/>agent_type: enum<br/>  web_search<br/>  document_analysis<br/><br/>task_description: string<br/>  (required — self-contained task)<br/><br/>context: string<br/>  (additional constraints)<br/><br/>target_sources: array of strings<br/>  (for document_analysis: filenames)"]
```

### The Explicit Context Injection Rule

This is the most important architectural principle in Ex4:

```mermaid
flowchart TD
    subgraph "❌ WRONG: Assume context inheritance"
        C1["Coordinator knows:<br/>'User asked about renewables,<br/>IEA says 510GW, focus on 2023'"]
        S1["Subagent receives only:<br/>task_description: 'Analyze energy trends'"]
        C1 -->|"Subagent does NOT see coordinator history"| S1
        S1 --> W1["Subagent has no context<br/>Produces generic output"]
    end

    subgraph "✓ CORRECT: Explicit context passing"
        C2["Coordinator knows:<br/>'User asked about renewables,<br/>IEA says 510GW, focus on 2023'"]
        S2["Subagent receives:<br/>task_description: 'Analyze renewable energy growth in 2023'<br/>context: 'Focus on capacity statistics. User wants comparison between IEA and IRENA figures.'"]
        C2 -->|"context field carries everything needed"| S2
        S2 --> R2["Subagent produces<br/>targeted, useful output"]
    end

    style W1 fill:#fee2e2
    style R2 fill:#dcfce7
```

> **Certification key point:** Subagents are isolated — they do NOT inherit the coordinator's
> conversation history. ALL needed context must be passed explicitly via `task_description`
> and `context` fields. This is explicit, controlled context passing.

### The Coordinator Loop

```mermaid
flowchart TD
    Start(["run_coordinator(query)"]) --> Init["messages = [{user: query}]"]
    Init --> API["Call Claude Sonnet<br/>with delegate_task tool"]
    API --> Stop{stop_reason?}

    Stop -->|"end_turn"| Synth["Run synthesis on all collected findings"]
    Synth --> Return([Return SynthesisReport])

    Stop -->|"tool_use"| Extract["Extract all delegate_task calls<br/>from response.content"]
    Extract --> Execute["Execute subagents<br/>(parallel or sequential)"]
    Execute --> Collect["For each SubagentResult:<br/>• success=True → extend all_findings<br/>• success=False → append to all_errors"]
    Collect --> Append["Append tool_results to messages<br/>as role: 'user'"]
    Append --> API
```

### The `SubagentResult` Union Type

Every subagent returns exactly one type — either success with findings or a structured error.
The coordinator never receives exceptions across the boundary.

```mermaid
graph TD
    SR["SubagentResult"]
    SR --> S["success: True<br/>findings: FindingList<br/>error: None"]
    SR --> F["success: False<br/>findings: None<br/>error: SubagentError"]

    S --> Use["Coordinator extends<br/>all_findings list"]
    F --> Gap["Coordinator appends<br/>to all_errors list<br/>→ becomes coverage_gap in report"]
```

---

## Milestone 2 — Parallel Execution + Latency Measurement (`coordinator.py`)

### How Parallel Execution Works

The coordinator naturally emits **multiple `delegate_task` calls in one response** when given
a query that requires multiple sources. Python then executes them simultaneously with
`ThreadPoolExecutor`.

```mermaid
sequenceDiagram
    participant Coord as Coordinator (Python)
    participant Claude as Claude Sonnet
    participant WS as WebSearch Subagent
    participant DA as DocAnalysis Subagent

    Coord->>Claude: "Research renewable energy trends"
    Claude-->>Coord: stop_reason=tool_use with delegate_task(web_search) and delegate_task(document_analysis)
    Note over Claude: Both calls emitted in ONE response — parallel execution possible

    par Parallel execution via ThreadPoolExecutor
        Coord->>WS: run_web_search_subagent(task, context)
    and
        Coord->>DA: run_document_analysis_subagent(task, context)
    end

    WS-->>Coord: SubagentResult (500ms later)
    DA-->>Coord: SubagentResult (500ms later)
    Note over Coord: Total time ≈ 500ms (not 1000ms)

    Coord->>Claude: tool_results for both calls
    Claude-->>Coord: stop_reason=end_turn
```

### Sequential vs Parallel — The Time Math

```mermaid
graph TD
    subgraph "Sequential (parallel=False)"
        A1["WebSearch<br/>500ms"] --> A2["DocAnalysis<br/>500ms"]
        A2 --> AT["Total: ~1000ms"]
    end

    subgraph "Parallel (parallel=True)"
        B1["WebSearch<br/>500ms"]
        B2["DocAnalysis<br/>500ms"]
        B1 & B2 --> BT["Total: ~500ms<br/>(max of both, not sum)"]
    end

    style AT fill:#fee2e2
    style BT fill:#dcfce7
```

### The `ThreadPoolExecutor` Pattern

```python
with ThreadPoolExecutor(max_workers=len(tool_calls)) as executor:
    future_to_id = {
        executor.submit(_execute_subagent, tc): tc.id
        for tc in tool_calls          # one thread per tool call
    }
    for future in as_completed(future_to_id):
        tc_id, result = future.result()
        results[tc_id] = result
```

```mermaid
graph LR
    TC1["delegate_task call 1<br/>(web_search)"] --> F1["Future 1<br/>Thread 1"]
    TC2["delegate_task call 2<br/>(doc_analysis)"] --> F2["Future 2<br/>Thread 2"]

    F1 & F2 --> Pool["ThreadPoolExecutor<br/>(max_workers=2)"]
    Pool --> Results["as_completed()<br/>First result back → process<br/>Second result back → process<br/>Both done → continue loop"]
```

> **Certification key point:** Claude naturally emits multiple tool calls in a single response
> when the task benefits from it. Parallel execution is an orchestrator-side optimization —
> you choose whether to run them sequentially or in parallel via `ThreadPoolExecutor`.

---

## Milestone 3 — Structured Output + Provenance (`schemas.py`, `subagents.py`, `synthesis.py`)

### The Finding Schema — Full Provenance Required

Every factual claim carries its full audit trail. No finding can exist without knowing exactly
where it came from.

```mermaid
graph TD
    F["Finding<br/>(per factual claim)"]

    F --> Claim["claim: str<br/>The specific factual assertion<br/>'Global renewables grew 45% in 2023'"]
    F --> Evidence["evidence_excerpt: str<br/>Exact quote or close paraphrase<br/>'IEA reported... 510 GW of new installations'"]
    F --> Source["source: str<br/>URL or document filename<br/>'reuters.com/sustainability/...'"]
    F --> Date["publication_date: str<br/>ISO 8601 or human-readable<br/>'February 11, 2024'"]
    F --> Conf["confidence: float 0.0-1.0<br/>Subagent's certainty<br/>0.9 = direct quote/stat<br/>0.7 = paraphrase<br/>0.5 = implied"]
```

### The Provenance Chain — Never Dropped

```mermaid
flowchart LR
    Doc["Source document<br/>or web search result"]
    Subagent["Subagent<br/>(extract_findings tool)<br/>Creates Finding with<br/>all 5 provenance fields"]
    Coordinator["Coordinator<br/>extends all_findings list<br/>(findings passed through)"]
    Synthesis["Synthesis agent<br/>(produce_synthesis_report tool)<br/>MUST preserve source attribution<br/>not just summarize"]
    Report["SynthesisReport<br/>Every finding still has<br/>claim + evidence + source + date + confidence"]

    Doc --> Subagent --> Coordinator --> Synthesis --> Report
```

### How Subagents Extract Findings

Both subagents share the same `_call_extraction_subagent()` function — they differ only
in how they gather source material:

```mermaid
graph TD
    subgraph "WebSearch Subagent"
        WS1["_get_mock_results(task)<br/>Return mock search result text<br/>based on query keywords"]
        WS2["Pass as source_material<br/>to _call_extraction_subagent()"]
        WS1 --> WS2
    end

    subgraph "DocumentAnalysis Subagent"
        DA1["Read .txt files from<br/>sample_research/<br/>(explicit file I/O)"]
        DA2["Concatenate file contents<br/>with --- Document: filename ---<br/>headers"]
        DA3["Pass as source_material<br/>to _call_extraction_subagent()"]
        DA1 --> DA2 --> DA3
    end

    subgraph "_call_extraction_subagent() — shared core"
        E1["Claude Haiku<br/>extract_findings tool<br/>tool_choice: any"]
        E2["Parse tool_use block<br/>Create Finding objects<br/>Return FindingList"]
        E1 --> E2
    end

    WS2 --> E1
    DA3 --> E1
```

---

## Milestone 4 — Error Propagation (`error_handling.py`, `coordinator.py`)

### The Error Architecture — Never Raise Across Boundaries

Subagents must never let raw exceptions propagate to the coordinator. Every failure is caught
and converted to a structured `SubagentResult(success=False, error=SubagentError(...))`.

```mermaid
flowchart TD
    SubagentCode["Subagent code runs"]

    SubagentCode --> Try{Try block}
    Try -->|success| OK["return SubagentResult(<br/>  success=True,<br/>  findings=FindingList<br/>)"]
    Try -->|TimeoutError| TE["make_timeout_error(query)<br/>return SubagentResult(<br/>  success=False,<br/>  error=SubagentError(<br/>    failure_type='timeout', ...<br/>  )<br/>)"]
    Try -->|Exception| PE["make_parse_error(query, str(exc))<br/>return SubagentResult(<br/>  success=False,<br/>  error=SubagentError(<br/>    failure_type='parse_error', ...<br/>  )<br/>)"]

    OK --> Coordinator
    TE --> Coordinator
    PE --> Coordinator
```

### The Four Error Types

| `failure_type` | Cause | Coverage Gap Message |
|---|---|---|
| `timeout` | Subagent exceeded time limit | "Web search timed out — online data may be incomplete" |
| `not_found` | No relevant results for query | "No results found for '...' — topic may not be covered" |
| `api_error` | External service unavailable | "API error while researching '...' — external service unavailable" |
| `parse_error` | Malformed subagent response | "Could not parse results for '...' — subagent returned malformed output" |

### The `SubagentError` Schema — Preserves Partial Results

```mermaid
graph TD
    SE["SubagentError"]
    SE --> FT["failure_type: str<br/>'timeout' | 'not_found' | 'api_error' | 'parse_error'"]
    SE --> AQ["attempted_query: str<br/>What was being searched<br/>(so coordinator knows WHAT failed)"]
    SE --> PR["partial_results: FindingList | None<br/>Any findings gathered BEFORE<br/>the failure occurred<br/>(partial information preserved)"]
    SE --> EM["error_message: str<br/>Human-readable explanation"]
    SE --> TS["timestamp: str<br/>ISO 8601 when failure occurred"]
```

> **Certification key point:** `partial_results` is critical. If a subagent times out after
> finding 3 of 8 results, those 3 results are preserved and can be included in the final
> report. Don't discard partial work on failure.

### Coordinator Handles Partial Results Gracefully

```mermaid
flowchart TD
    Results["All SubagentResults collected"]

    Results --> Loop["For each result:"]
    Loop --> Check{result.success?}

    Check -->|True| Extend["all_findings.extend(<br/>  result.findings.findings<br/>)"]
    Check -->|False| Error["all_errors.append(<br/>  result.error<br/>)"]

    Extend & Error --> Continue["Continue coordinator loop<br/>(partial results are fine)"]

    Continue --> Synthesis["synthesize_findings(<br/>  all_findings,  ← what worked<br/>  errors=all_errors  ← what failed<br/>)"]

    Synthesis --> Report["SynthesisReport<br/>• well_established_findings from successful subagents<br/>• coverage_gaps from errors<br/>  (human-readable gap descriptions)"]
```

### `build_coverage_gaps()` — Translating Errors to Human Language

```python
def build_coverage_gaps(errors: list[SubagentError]) -> list[str]:
    match err.failure_type:
        case "timeout":
            return f"Web search for '{err.attempted_query}' timed out..."
        case "not_found":
            return f"No results found for '{err.attempted_query}'..."
```

The final report always explains WHAT was researched and WHY it's missing. The reader
knows the gap exists and what it covers.

---

## Milestone 5 — Conflicting Source Handling (`synthesis.py`, `schemas.py`)

### The Problem: Two Credible Sources, Different Numbers

```mermaid
graph TD
    IEA["IEA Report (iea_energy_2024.txt)<br/>'Global renewable capacity expanded<br/>by 45% in 2023, with 510 GW<br/>of new installations'"]

    IRENA["IRENA Report (irena_energy_2024.txt)<br/>'2023 global renewable additions:<br/>430 GW (38% growth), citing<br/>different methodology'"]

    IEA & IRENA --> Q["Both are credible sources.<br/>Both are about 2023 renewables.<br/>They disagree on the numbers.<br/><br/>What should synthesis do?"]
```

### The Three Synthesis Options — Only One is Correct

```mermaid
graph TD
    Q["Two sources disagree on<br/>2023 renewable capacity growth"]

    Q --> Bad1["❌ Pick the higher number<br/>'IEA says 510 GW — use that'"]
    Q --> Bad2["❌ Pick the more recent source<br/>'IRENA is newer — use that'"]
    Q --> Bad3["❌ Average them<br/>'Let's say 470 GW'<br/>(neither source said this!)"]
    Q --> Good["✓ Preserve BOTH with attribution<br/>Contested finding:<br/>  Version 1: IEA says 45%, 510 GW<br/>  Version 2: IRENA says 38%, 430 GW<br/>  Notes: Different methodologies<br/>    (IEA includes less than 1MW projects,<br/>     IRENA uses commissioning dates)"]

    style Bad1 fill:#fee2e2
    style Bad2 fill:#fee2e2
    style Bad3 fill:#fee2e2
    style Good fill:#dcfce7
```

> **Certification key point:** Synthesis must NOT silently resolve conflicts. The reader must
> see the disagreement explicitly. Picking any single value when sources disagree is a form
> of hallucination — you would be presenting a confident answer where none exists.

### The `ContestedFinding` Schema

```mermaid
graph TD
    CF["ContestedFinding"]
    CF --> T["topic: str<br/>'renewable energy capacity growth 2023'"]
    CF --> V["versions: list[Finding]<br/>MIN 2 items required<br/>One Finding per conflicting source<br/>(full provenance preserved per version)"]
    CF --> N["notes: str<br/>'Sources disagree: IEA uses financial close dates<br/>and includes less than 1MW. IRENA uses<br/>commissioning dates and excludes less than 1MW.'"]
```

### The `SynthesisReport` — Full Output Schema

```mermaid
graph TD
    SR["SynthesisReport"]

    SR --> Q2["query: str<br/>Original user question"]
    SR --> ES["executive_summary: str<br/>3-5 sentence overview"]
    SR --> WEF["well_established_findings: list[Finding]<br/>Claims consistent across sources<br/>(not contradicted by any other finding)"]
    SR --> CF["contested_findings: list[ContestedFinding]<br/>BOTH versions preserved<br/>Neither silently dropped"]
    SR --> CG["coverage_gaps: list[str]<br/>Human-readable descriptions of<br/>what failed and why"]
    SR --> SC["sources_consulted: list[str]<br/>All URLs/documents that contributed"]
    SR --> Meta["subagents_used: int<br/>successful_subagents: int<br/>timestamp: str"]
```

### The Synthesis Prompt — The Critical Instruction

The synthesis system prompt contains the hard rule against silent resolution:

```
CRITICAL RULE: When two sources report different numerical values or
contradictory claims about the same topic, you MUST place them in
contested_findings with BOTH versions preserved. Do NOT silently pick
the higher number, the more recent source, or any other heuristic.
The reader must see the disagreement explicitly.
```

```mermaid
flowchart TD
    Findings["List of all Finding objects<br/>from all subagents<br/>(serialized as JSON)"]

    Findings --> Synthesis["Synthesis Claude Sonnet<br/>produce_synthesis_report tool<br/>tool_choice: any"]

    Synthesis --> Check{"For each pair of findings:<br/>Same topic, different values?"}
    Check -->|No conflict| WEF2["→ well_established_findings"]
    Check -->|Conflict detected| CF2["→ contested_findings<br/>(BOTH versions with full provenance)"]

    WEF2 & CF2 --> Final["SynthesisReport returned<br/>to coordinator"]
```

---

## Complete Data Flow — All 5 Milestones Together

```mermaid
sequenceDiagram
    participant U as User
    participant C as Coordinator (Python)
    participant CS as Claude Sonnet
    participant WS as WebSearch Subagent
    participant DA as DocAnalysis Subagent
    participant SY as Synthesis (Claude Sonnet)

    U->>C: "Renewable energy statistics 2023?"

    C->>CS: messages=[user: query] tools=[delegate_task]
    CS-->>C: tool_use: delegate_task(web_search) and delegate_task(document_analysis)

    par Parallel via ThreadPoolExecutor
        C->>WS: run_web_search_subagent(task, context)
        Note over WS: Extract findings from mock search, return SubagentResult
        WS-->>C: SubagentResult(success=True, findings=[IEA 45%, BNEF...])
    and
        C->>DA: run_document_analysis_subagent(task, context)
        Note over DA: Read iea_energy_2024.txt and irena_energy_2024.txt, extract findings
        DA-->>C: SubagentResult(success=True, findings=[IEA 510GW, IRENA 430GW...])
    end

    C->>CS: tool_results for both calls
    CS-->>C: end_turn

    C->>SY: synthesize_findings(all_findings, errors=[], query)
    Note over SY: Detects IEA says 45%/510GW vs IRENA says 38%/430GW → contested_finding
    SY-->>C: SynthesisReport well_established: [solar record, investment record] contested: [growth rate - IEA vs IRENA] coverage_gaps: []

    C->>U: SynthesisReport printed
```

---

## Schema Relationship Map

```mermaid
graph TD
    Finding --> FindingList
    FindingList --> SubagentResult
    SubagentError --> SubagentResult

    SubagentResult -->|"success=True findings"| Coordinator
    SubagentResult -->|"success=False error"| Coordinator

    Coordinator --> SynthesisInput["all_findings: list[Finding]<br/>errors: list[SubagentError]"]

    SynthesisInput --> SynthesisReport

    Finding --> SynthesisReport
    ContestedFinding --> SynthesisReport

    Finding --> ContestedFinding
```

---

## Certification Summary Card

| Concept | What to Know |
|---|---|
| **Coordinator pattern** | One agent (Sonnet) that decomposes queries and delegates to specialized subagents via `delegate_task` tool |
| **No context inheritance** | Subagents are isolated — they do NOT see coordinator conversation history. ALL context must be passed explicitly in `task_description` + `context` fields |
| **Parallel execution trigger** | Coordinator emits multiple `delegate_task` calls in ONE response. Python uses `ThreadPoolExecutor` to run them simultaneously |
| **Parallel time math** | Parallel total ≈ max(subagent times). Sequential total = sum(subagent times). For N equal-duration subagents: N× speedup |
| **Model selection by role** | Sonnet for reasoning-heavy roles (coordinator, synthesis). Haiku for narrow, repetitive extraction tasks (subagents). Match model to task complexity |
| **`SubagentResult` union** | Every subagent returns `SubagentResult` — either `success=True` + `findings` or `success=False` + `error`. Never raw exceptions across the boundary |
| **Partial results on error** | `SubagentError.partial_results` preserves findings gathered before failure. Partial information is better than no information |
| **Four error types** | `timeout`, `not_found`, `api_error`, `parse_error`. Each maps to a specific human-readable coverage gap in the report |
| **Coverage gaps** | Failed subagents → `coverage_gaps` in `SynthesisReport`. Report always states WHAT was researched and WHY it's missing |
| **Provenance chain** | `Finding` carries claim + evidence_excerpt + source + publication_date + confidence. This chain must never be broken or dropped during synthesis |
| **Contested findings** | When two credible sources report different values on the same topic: BOTH versions preserved with full attribution in `contested_findings`. Never silently resolved |
| **`ContestedFinding` schema** | `topic` + `versions: list[Finding]` (min 2) + `notes` explaining the discrepancy |
| **Well-established vs contested** | A finding is "well-established" only if it is NOT contradicted by any other finding in the dataset |
| **Synthesis instruction** | The critical system prompt rule: "Do NOT pick the higher number, the more recent source, or any heuristic. The reader must see the disagreement." |
| **`tool_choice: any`** | Synthesis uses `any` (must call some tool, Claude picks which). Coordinator has one tool so `auto` would also work. Subagent extraction uses `any` |

---

## Teaching Checkpoint Questions

| After | Question |
|---|---|
| M1 | "Why must subagents not receive the coordinator's full conversation history? What goes wrong if they do?" |
| M2 | "The coordinator emits two delegate_task calls in one response. What makes that different from two separate API calls?" |
| M3 | "What is provenance tracking and why can't synthesis just summarize without it?" |
| M4 | "Why does SubagentError include a `partial_results` field? When would that field have data?" |
| M5 | "Why is silently picking one of two conflicting values a form of hallucination?" |

### Quick Answers

**M1:** If subagents inherited the coordinator's full history, two problems arise: (1) context
window pollution — irrelevant coordinator turns waste tokens in every subagent call; (2) loss
of isolation — subagents might behave differently based on earlier turns they weren't intended
to see. Explicit context passing keeps each subagent focused on exactly its task.

**M2:** When the coordinator emits two tool calls in ONE response, the orchestrator
(Python) can execute them both before responding. Two separate API calls would require an
additional round-trip: call → response → call → response. One response with two tool calls
collapses that into one round-trip total.

**M3:** Provenance lets readers verify claims independently and understand confidence levels.
Summarization without provenance is the same as stating "someone said X" — if X turns out
to be wrong, you can't trace it. In research pipelines, the source IS part of the finding.

**M4:** `partial_results` is populated when a subagent starts work and then fails mid-stream
(e.g., timeout after finding 3 of 8 results). Those 3 results are still valid and useful.
Discarding them wastes information. The coordinator can include partial results in synthesis
with appropriate confidence adjustments.

**M5:** Presenting a single confident value when two credible sources disagree means you
are asserting something neither source actually says — you've created a fabricated consensus.
That's a hallucination of certainty. The honest answer when sources disagree is to surface
the disagreement, not to resolve it silently.
