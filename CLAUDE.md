# ClaudePractice Repository

## Overview

This repository contains exercises in building Claude-powered agentic systems and configuring
Claude Code for team development workflows.

- **Language:** Multi-language (Python for Ex1, Ex3, Ex4; TypeScript for Ex2)
- **Team:** Solo practice for now; extensible to teams
- **Purpose:** Learning step-by-step how to architect robust Claude integrations

## Universal Coding Standards (All Exercises)

These standards apply EVERYWHERE in this repository, regardless of language or exercise.

### Git & Commits
- Commit message format: `[ExN-MileX] Brief description — Why this change matters`
  Example: `[Ex1-M2] Add retry logic for transient errors — improves resilience`
- No force pushes to main/master
- All work happens on branches, merged via clean commits (no merge commits for small changes)

### Secrets & Credentials
- NEVER hardcode secrets, API keys, or credentials in source code
- Use environment variables (`export VAR_NAME="value"`) or `.env.local` files
- Add `.env.local`, `*.key`, `*.pem`, `secrets/` to `.gitignore`
- Document required env vars in `.env.example` (template file, no secrets)

### Code Quality
- No commented-out code (delete it, it's in git history)
- No TODO comments without context (who? when? why?)
- No console.log in production code (use proper logging)
- Aim for clarity over cleverness

### Testing
- New features should include tests
- Run tests before committing: `npm test` (TypeScript) or `pytest` (Python)
- Test file naming convention:
  - TypeScript: `*.test.ts` or `*.spec.ts`
  - Python: `test_*.py` or `*_test.py`

### Documentation
- Each exercise has a README.md explaining the learning objective
- Code comments explain WHY, not WHAT (readers can read code; they need context)

---

## Exercises

This repo contains multiple exercises (Ex1, Ex2, Ex3, Ex4). Each exercise is standalone.

**How to navigate:**
- Each exercise lives in its own folder: `Ex1/`, `Ex2/`, `Ex3/`, `Ex4/`
- Each exercise has its own plan, README, and CLAUDE.md with domain-specific rules
- Start with `Ex1/README.md` to understand the first exercise
- The root `CLAUDE.md` (this file) applies to ALL exercises

**Ex1: Build a Multi-Tool Agent with Escalation Logic**
- Location: `Ex1/`
- Language: Python
- Run: `cd Ex1 && python banking_agent.py` (or `python interactive_agent.py`)

**Ex2: Configure Claude Code for a Team Development Workflow**
- Location: `Ex2/`
- Language: TypeScript (configuration focus)

**Ex3: Structured Data Extraction Pipeline**
- Location: `Ex3/`
- Language: Python
- Run: `cd Ex3 && pytest test_milestone1.py` through `test_milestone5.py`

**Ex4: Multi-Agent Research Pipeline**
- Location: `Ex4/`
- Language: Python
- Run: `cd Ex4 && python coordinator.py "your research query"`

---

## Rules for This Repository

### Structure
- Root `CLAUDE.md` = universal team rules (you're reading it)
- Root `.mcp.json` = team MCP server configuration (if present)
- Each exercise folder:
  - `Exercise/CLAUDE.md` = exercise-specific rules (appended to root)
  - `Exercise/CLAUDE.local.md` = machine-local overrides (gitignored)
  - `Exercise/.claude/rules/` = path-specific rules that load on demand
  - `Exercise/.claude/skills/` = reusable slash commands scoped to the exercise

### Gitignore Rules
Always gitignore:
```
.env.local
*.key
*.pem
secrets/
.venv/
venv/
node_modules/
__pycache__/
*.pyc
.pytest_cache/
dist/
build/
CLAUDE.local.md
```

---

## How Claude Code Works with This Repository

Claude Code automatically discovers and loads:
1. **CLAUDE.md hierarchy** — walked from current directory up to root
2. **.claude/rules/** — triggered by glob patterns matching the file you're editing
3. **.claude/skills/** — available as `/skill-name` commands
4. **.mcp.json** — MCP servers registered at project level
5. **~/.claude.json** — your personal MCP servers (user-level, all projects)

The hierarchy is "additive" — more specific files add to parent files, they don't replace them.

---

## Common Commands in Claude Code

- `/help` — Show Claude Code help
- `/mcp` — List available MCP servers
- Press `Shift+Tab` — Toggle plan mode
- `/plan` — Explicitly enter plan mode for the current task

---

## Questions?

Each exercise has detailed README and inline documentation. Start with the exercise's README
to understand the learning objective, then follow along.

For in-depth explanations of each exercise's architecture and milestones, see the `Explain/` folder.
