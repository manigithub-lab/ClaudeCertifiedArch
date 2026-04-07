# ClaudePractice — Claude AI Developer Certification Reference

Practice exercises for the **Claude Certified Architect – Foundations** certification. Each exercise is self-contained and builds progressively on key domains of the exam.

---

## Exercises Overview

| # | Exercise | Language | Key Concepts |
|---|----------|----------|--------------|
| Ex1 | Multi-Tool Agent with Escalation Logic | Python | Agentic loop, tool design, error handling, escalation hooks |
| Ex2 | Claude Code for Team Development Workflow | TypeScript | CLAUDE.md hierarchy, path-specific rules, custom skills, MCP servers, plan mode |
| Ex3 | Structured Data Extraction Pipeline | Python | tool_use schema trick, validation-retry loop, few-shot examples, batch API, confidence routing |
| Ex4 | Multi-Agent Research Pipeline | Python | Coordinator-subagent orchestration, parallel execution, provenance tracking, conflict detection |

---

## Prerequisites

- **Python 3.10+** (Ex1, Ex3, Ex4)
- **Node.js 18+** (Ex2)
- **Anthropic API key** — [get one here](https://console.anthropic.com/)
- **Claude Code CLI** — required for Ex2 (install via `npm install -g @anthropic-ai/claude-code`)

---

## Quick Start

```bash
# 1. Clone the repo
git clone <your-repo-url>
cd ClaudePractice

# 2. Set your API key (required for all exercises)
export ANTHROPIC_API_KEY="sk-ant-your-key-here"

# 3. Navigate to an exercise and follow its README
cd Ex1
pip install anthropic
python banking_agent.py
```

---

## Repository Layout

```
ClaudePractice/
├── Ex1/                  # Multi-Tool Agent (Python)
│   ├── README.md         ← Start here for Ex1
│   ├── banking_agent.py
│   ├── tools.py
│   ├── escalation.py
│   └── test_scenarios.py
│
├── Ex2/                  # Team Workflow Config (TypeScript)
│   ├── README.md         ← Start here for Ex2
│   ├── CLAUDE.md
│   ├── .claude/rules/    # Path-specific rules
│   ├── .claude/skills/   # Custom slash commands
│   ├── .env.example
│   └── src/
│
├── Ex3/                  # Extraction Pipeline (Python)
│   ├── README.md         ← Start here for Ex3
│   ├── extractor.py
│   ├── validator.py
│   ├── few_shot.py
│   ├── batch_processor.py
│   ├── confidence_router.py
│   └── test_milestone*.py
│
├── Ex4/                  # Multi-Agent Pipeline (Python)
│   ├── README.md         ← Start here for Ex4
│   ├── coordinator.py
│   ├── subagents.py
│   ├── synthesis.py
│   ├── schemas.py
│   └── test_milestone*.py
│
├── Explain/              # Deep-dive explanations with diagrams (certification study)
│   ├── Ex1-MultiToolAgent-Explain.md
│   ├── Ex2-ClaudeCodeTeamWorkflow-Explain.md
│   ├── Ex3-StructuredExtractionPipeline-Explain.md
│   └── Ex4-MultiAgentResearchPipeline-Explain.md
│
├── docs/                 # Reference docs
│   ├── API.md
│   └── MCP-SETUP.md
│
├── certguide/            # Official exam guide PDF
└── CLAUDE.md             # Universal coding standards for this repo
```

---

## Learning Path

**Recommended order:** Ex1 → Ex2 → Ex3 → Ex4

Each exercise covers progressively more complex orchestration patterns:

1. **Ex1** — Single agent with tools. Core of the agentic loop.
2. **Ex2** — Configuring Claude Code itself for team environments. No agent code, pure configuration.
3. **Ex3** — Batch extraction pipeline. Structured output, validation, and scale.
4. **Ex4** — Multi-agent system. Coordinator delegates to specialized subagents in parallel.

After completing each exercise, review the matching file in `Explain/` for a visual, diagram-heavy walkthrough of every milestone — ideal for certification study.

---

## Certification Exam Domains

These exercises map to the following domains in the Claude Certified Architect – Foundations exam:

| Domain | Covered By |
|--------|------------|
| Agentic Architecture & Orchestration | Ex1, Ex4 |
| Tool Design & MCP Integration | Ex1, Ex2, Ex4 |
| Claude Code Configuration | Ex2 |
| Structured Output & Extraction | Ex3 |
| Batch Processing & Scale | Ex3 |
| Context Management & Reliability | Ex1, Ex3, Ex4 |
| Multi-Agent Patterns | Ex4 |

---

## Running Tests

```bash
# Ex1
cd Ex1 && python test_scenarios.py

# Ex3 (run milestone by milestone)
cd Ex3 && pytest test_milestone1.py test_milestone2.py test_milestone3.py test_milestone4.py test_milestone5.py -v

# Ex4 (run milestone by milestone)
cd Ex4 && pytest test_milestone1.py test_milestone2.py test_milestone3.py test_milestone4.py test_milestone5.py -v
```

---

## Contributing / Extending

See `CLAUDE.md` for commit format, code quality standards, and gitignore rules.
All exercises follow the same milestone structure — add new scenarios to existing test files rather than creating new ones.
