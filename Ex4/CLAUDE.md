# Ex4: Multi-Agent Research Pipeline

## Exercise-Specific Rules

These rules EXTEND the root CLAUDE.md (universal rules still apply).

### Language & Runtime
- Python 3.10+, using `anthropic` SDK
- Run: `cd Ex4 && python coordinator.py "your research query"`
- All tests: `cd Ex4 && pytest test_milestone*.py -v`

### Model Selection
- Coordinator agent: `claude-sonnet-4-6` — needs complex reasoning for delegation strategy
- Subagents (web_search, document_analysis): `claude-haiku-4-5-20251001` — speed/cost optimized
- Synthesis agent: `claude-sonnet-4-6` — needs nuanced conflict detection

### Agentic Architecture Rules
- The coordinator MUST pass all needed context explicitly in each subagent prompt
- Subagents MUST NOT receive the coordinator's full message history (no automatic inheritance)
- Every `delegate_task` tool call MUST include `task_description` and `context`
- The coordinator MUST emit multiple `delegate_task` calls in ONE response for parallel execution

### Structured Output Rules
- Every Finding MUST have: claim, evidence_excerpt, source, publication_date, confidence
- Synthesis MUST NOT drop source attribution when combining findings
- Contested findings (conflicting sources) MUST appear in `contested_findings`, NOT silently resolved
- Coverage gaps from failed subagents MUST appear in `SynthesisReport.coverage_gaps`

### Error Handling Rules
- Subagents MUST return `SubagentResult(success=False, error=SubagentError(...))` on failure
- Never raise exceptions that cross the coordinator↔subagent boundary unhandled
- Partial results from a timing-out subagent MUST be preserved in `SubagentError.partial_results`
- The coordinator MUST annotate the final report when results are incomplete

### Testing Rules
- Mock subagent delays MUST be ≥ 200ms so latency tests are meaningful
- test_milestone2.py MUST assert parallel speedup ≥ 1.5x over sequential
- test_milestone5.py MUST assert BOTH conflicting sources appear in contested_findings
- Tests MUST NOT make live API calls except when explicitly intended (use LIVE_TEST=1 env var)

### File Organization
```
Ex4/
├── coordinator.py        # Coordinator agent loop
├── subagents.py          # WebSearch + DocumentAnalysis subagent implementations
├── synthesis.py          # Synthesis subagent (conflict detection + report generation)
├── schemas.py            # All Pydantic models
├── error_handling.py     # Error utilities, timeout simulation
├── sample_research/      # Local documents for document_analysis subagent
│   ├── iea_energy_2024.txt
│   ├── irena_energy_2024.txt
│   └── ai_compute_2024.txt
├── test_milestone1.py    # Coordinator + delegation
├── test_milestone2.py    # Parallel execution + latency
├── test_milestone3.py    # Structured output + provenance
├── test_milestone4.py    # Error propagation
└── test_milestone5.py    # Conflicting sources
```
