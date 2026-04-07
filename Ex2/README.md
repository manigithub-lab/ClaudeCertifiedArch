# Exercise 2: Configure Claude Code for a Team Development Workflow

Configure Claude Code itself — not write an agent, but shape how Claude behaves, what it knows, and what it's allowed to do across an entire team working on a TypeScript REST API project.

> Think of Ex1 as "building a robot." Ex2 is "training the robot how to behave at your company."

---

## Overview

| Milestone | Concept | What You Configure |
|-----------|---------|-------------------|
| 1 | CLAUDE.md Hierarchy | Persistent instructions at root, exercise, and machine-local scope |
| 2 | Path-Specific Rules | `.claude/rules/` files that load only for matching file types |
| 3 | Custom Skills | `.claude/skills/` — reusable slash commands (`/api-review`, `/run-tests`) |
| 4 | MCP Servers | `.mcp.json` — connect Claude to filesystem and SQLite tools |
| 5 | Plan Mode | When to use plan-before-act vs direct execution |

---

## Files

```
Ex2/
├── CLAUDE.md                          # TypeScript REST API team rules (M1)
├── .env.example                       # Credential template (M4)
├── .claude/
│   ├── rules/
│   │   ├── general-standards.md      # Always loaded — TS standards (M2)
│   │   ├── api-conventions.md        # paths: src/api/**/* (M2)
│   │   └── testing-conventions.md   # paths: **/*.test.* (M2)
│   └── skills/
│       ├── api-review/SKILL.md       # /api-review — read-only code review (M3)
│       └── run-tests/SKILL.md        # /run-tests — npm test runner (M3)
└── src/
    ├── api/
    │   ├── users.ts                  # Sample REST API file
    │   └── products.ts
    ├── services/userService.ts
    └── utils/helpers.ts
```

---

## Setup

```bash
# Install Node dependencies (for TypeScript type-checking and testing)
cd Ex2
npm install

# Set your API key
export ANTHROPIC_API_KEY="sk-ant-your-key-here"

# Copy the credential template and fill in your local values
cp .env.example .env.local
# Edit .env.local — never commit this file
```

---

## How to Explore This Exercise

**This exercise is about configuration, not running a script.** Open the folder in VS Code with the Claude Code extension active, then explore each milestone:

### Milestone 1 — CLAUDE.md Hierarchy

Open any file in `Ex2/src/` and ask Claude a question. Notice that Claude already knows:
- TypeScript strict mode rules (from `Ex2/CLAUDE.md`)
- Universal commit format and secrets policy (from root `CLAUDE.md`)

The two files stack — more specific files append to parent files, they never replace them.

### Milestone 2 — Path-Specific Rules

Open `src/api/users.ts`. Ask Claude to review the REST design. It should automatically apply `api-conventions.md` rules (plural nouns, correct status codes, response envelope shape).

Open `tests/users.test.ts`. The same review should apply `testing-conventions.md` instead (AAA pattern, no `test.only()`).

```bash
# Inspect the rules and their path triggers
cat Ex2/.claude/rules/api-conventions.md
cat Ex2/.claude/rules/testing-conventions.md
```

### Milestone 3 — Custom Skills

With Claude Code open in Ex2/:

```
/api-review        # Reviews current API file against REST conventions
/run-tests         # Runs npm test and reports results
```

Both skills run in an isolated subagent (`context: fork`) — they don't pollute the main conversation context.

### Milestone 4 — MCP Servers

```bash
# See the MCP server configuration
cat ../.mcp.json

# In Claude Code, list active servers:
/mcp
```

The `project-docs` server exposes the `docs/` folder. The `project-db` server connects to a local SQLite database using `${PROJECT_DB_PATH}` from your environment — never hardcoded.

### Milestone 5 — Plan Mode

Toggle plan mode with `Shift+Tab`, then try:
- `"Fix the comparison operator in helpers.ts"` — plan mode is overkill here
- `"Migrate all src/api/*.ts files from old-http-client to new-http-client"` — plan mode shows its value

---

## Key Concepts at a Glance

| Concept | File/Location | What it controls |
|---------|--------------|-----------------|
| CLAUDE.md hierarchy | Root + `Ex2/CLAUDE.md` | What Claude always knows, by directory scope |
| CLAUDE.local.md | `Ex2/CLAUDE.local.md` (gitignored) | Machine-local overrides, never committed |
| Path-specific rules | `.claude/rules/` with `paths:` frontmatter | What Claude knows when editing specific file types |
| Skills | `.claude/skills/<name>/SKILL.md` | Reusable slash commands with restricted tool access |
| `context: fork` | In SKILL.md frontmatter | Skill runs in isolated subagent — file reads stay there |
| `allowed-tools` | In SKILL.md frontmatter | What the skill is allowed to do (read-only vs run tests) |
| MCP servers | `.mcp.json` | External tools: filesystem, databases, APIs |
| `${ENV_VAR}` expansion | `.mcp.json` + `.env.example` | Credential safety — never hardcode paths in committed files |
| Plan mode | `Shift+Tab` | Research + propose before acting — use for multi-file or design-choice tasks |

---

## Certification Key Points

- **CLAUDE.md is additive** — root → exercise → local. More specific files append, never replace. Scope is directory-based, not content-based.
- **`paths:` in rule frontmatter** is the lazy-load trigger. No `paths:` = loaded at session start. With `paths:` = loaded on-demand when Claude edits a matching file.
- **`context: fork`** creates an isolated subagent. Only the final result returns to the main conversation — all intermediate file reads and analysis stay in the subagent.
- **`.mcp.json` is the team's tool registry.** Claude Code will never auto-edit it. Always use `${ENV_VAR}` for credentials.
- **Plan mode value scales with** (1) how many files change, (2) how many valid approaches exist, (3) how hard it would be to undo a wrong choice.

---

## In-Depth Explanation

See [Explain/Ex2-ClaudeCodeTeamWorkflow-Explain.md](../Explain/Ex2-ClaudeCodeTeamWorkflow-Explain.md) for a full visual walkthrough with Mermaid diagrams covering every milestone and certification checkpoint.

---

## Common Pitfalls

| Pitfall | Fix |
|---------|-----|
| CLAUDE.local.md shows up in `git status` | It's gitignored at the root — run `git rm --cached CLAUDE.local.md` if it was previously committed |
| MCP server fails to connect | Check `${PROJECT_DB_PATH}` is exported in your shell before starting Claude Code |
| Path rules not triggering | Verify the `paths:` glob in the rule's YAML frontmatter matches the file you're editing |
| Skill not appearing in `/help` | Ensure the SKILL.md has `user-invocable: true` in its frontmatter |
