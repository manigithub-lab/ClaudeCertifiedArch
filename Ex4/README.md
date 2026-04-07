# Ex4: Multi-Agent Research Pipeline

## Learning Objective

Build a production-grade multi-agent research pipeline that demonstrates:
- **Coordinator-subagent orchestration** with explicit context passing
- **Parallel subagent execution** with measurable latency improvements
- **Structured provenance tracking** (claim + evidence + source + date)
- **Graceful error propagation** with partial result recovery
- **Conflict detection** — preserving both values when sources disagree

---

## Quick Start

```bash
# Install dependencies
cd Ex4
pip install anthropic pydantic

# Set your API key
export ANTHROPIC_API_KEY="your-key-here"

# Run the full pipeline
python coordinator.py "What are global trends in renewable energy capacity growth?"

# Run all milestone tests
pytest test_milestone*.py -v
```

---

## Architecture

```
User Query
    │
    ▼
Coordinator (claude-sonnet-4-6)
    │  Uses: delegate_task tool
    │  Emits multiple tool calls in ONE response → parallel execution
    │
    ├─► WebSearch Subagent (claude-haiku-4-5)
    │       Returns: List[Finding] with claim/evidence/source/date
    │
    └─► DocumentAnalysis Subagent (claude-haiku-4-5)
             Returns: List[Finding] with claim/evidence/source/date
                  │
                  ▼
         Synthesis (claude-sonnet-4-6)
              Returns: SynthesisReport
                  ├── well_established_findings
                  ├── contested_findings (conflicting sources preserved)
                  └── coverage_gaps (from failed subagents)
```

**Key design principle:** Subagents are isolated. They receive only what the coordinator
explicitly passes in their prompt — no automatic context inheritance from the coordinator's
conversation history.

---

## Milestones

| # | Goal | Key Concept |
|---|------|-------------|
| 1 | Coordinator delegates to two subagents | Task tool, explicit context passing |
| 2 | Parallel vs sequential execution | ThreadPoolExecutor, latency measurement |
| 3 | Structured findings with provenance | Finding schema, attribution chain |
| 4 | Error propagation from failed subagent | SubagentError, partial results |
| 5 | Conflicting sources preserved | ContestedFinding, no arbitrary resolution |

---

## Sample Documents

The `sample_research/` folder contains three documents with intentional data conflicts:

- **iea_energy_2024.txt** — IEA says renewable capacity grew **45%** (510 GW) in 2023
- **irena_energy_2024.txt** — IRENA says renewable capacity grew **38%** (430 GW) in 2023
- **ai_compute_2024.txt** — AI compute doubling every 6 months (no conflict)

The synthesis subagent must detect the IEA/IRENA discrepancy and report both values.

---

## Running Individual Tests

```bash
# M1: Coordinator + delegation
pytest test_milestone1.py -v

# M2: Parallel vs sequential latency
pytest test_milestone2.py -v -s  # -s to see timing output

# M3: Structured output + provenance
pytest test_milestone3.py -v

# M4: Error propagation (simulated timeout)
pytest test_milestone4.py -v

# M5: Conflicting source handling
pytest test_milestone5.py -v
```

---

## Domains Reinforced

- **Domain 1** (Agentic Architecture): Coordinator-subagent pattern, explicit context passing
- **Domain 2** (Tool Design): `delegate_task` schema, structured output contracts
- **Domain 5** (Context Management): Provenance tracking, partial result recovery
