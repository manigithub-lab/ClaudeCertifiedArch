# Ex2 — Configure Claude Code for a Team Development Workflow
## Visual Explanation for Certification Preparation

---

## What Was Built

Unlike Ex1 (which built an AI agent), **Ex2 teaches you to configure Claude Code itself** — how it
behaves, what it knows, what it's allowed to do, and how it connects to external tools. You are
shaping Claude's behavior for an entire team working on a TypeScript REST API project.

Think of Ex1 as "building a robot." Ex2 is "training the robot how to behave at your company."

---

## The 5 Milestones at a Glance

```mermaid
graph LR
    M1["Milestone 1<br/>CLAUDE.md Hierarchy<br/>What Claude always knows"] --> M2
    M2["Milestone 2<br/>Path-Specific Rules<br/>What Claude knows per file type"] --> M3
    M3["Milestone 3<br/>Custom Skills<br/>Reusable slash commands"] --> M4
    M4["Milestone 4<br/>MCP Servers<br/>External tool connections"] --> M5
    M5["Milestone 5<br/>Plan Mode<br/>Think before acting"]

    style M1 fill:#dbeafe,stroke:#3b82f6
    style M2 fill:#dcfce7,stroke:#22c55e
    style M3 fill:#fef9c3,stroke:#eab308
    style M4 fill:#fee2e2,stroke:#ef4444
    style M5 fill:#f3e8ff,stroke:#a855f7
```

---

## Milestone 1 — CLAUDE.md Hierarchy

### What it is
`CLAUDE.md` files are **persistent memory** for Claude. Unlike a chat message (forgotten next
session), a `CLAUDE.md` is loaded every time Claude opens a file in that folder. It's like a
team handbook that Claude always has open.

### The Hierarchy — Additive, Not Replacing

```mermaid
graph TD
    Root["ClaudePractice/CLAUDE.md<br/>─────────────────────<br/>Universal team rules:<br/>• Commit format [ExN-MileX]<br/>• No hardcoded secrets<br/>• All exercises: Python + TypeScript<br/>Loaded for EVERY exercise"]

    Ex2["Ex2/CLAUDE.md<br/>─────────────────────<br/>TypeScript REST specifics:<br/>• Strict mode, no implicit any<br/>• REST naming conventions<br/>• Response envelope shape<br/>Loaded ONLY when inside Ex2/"]

    Local["Ex2/CLAUDE.local.md<br/>─────────────────────<br/>Your machine only:<br/>• Local DB path<br/>• Personal port settings<br/>Gitignored — never committed"]

    Root -->|"+ appends"| Ex2
    Ex2 -->|"+ appends"| Local
```

**The stack when you edit a file in `Ex2/src/api/users.ts`:**

```
ClaudePractice/CLAUDE.md    ← loaded 1st (universal)
      +
Ex2/CLAUDE.md               ← appended (TypeScript rules)
      +
Ex2/CLAUDE.local.md         ← appended last (your machine)
```

### Scope is Directory-Based

```mermaid
flowchart LR
    subgraph Ex1 folder
        F1["Ex1/banking_agent.py<br/>editing this file"]
    end
    subgraph Ex2 folder
        F2["Ex2/src/api/users.ts<br/>editing this file"]
    end

    Root["Root CLAUDE.md<br/>(always loaded)"]
    Ex2CLAUDE["Ex2/CLAUDE.md<br/>(TypeScript rules)"]

    F1 --> Root
    F1 -. "Ex2/CLAUDE.md NOT loaded (wrong directory)" .-> Ex2CLAUDE

    F2 --> Root
    F2 --> Ex2CLAUDE

    style Ex2CLAUDE fill:#dcfce7
```

> **Certification key point:** CLAUDE.md scope is controlled by WHERE the file lives, not what
> it says. Files only affect Claude when you're editing files inside (or under) their directory.

### Three Scopes of Configuration

| File | Scope | Committed to Git? | Who sees it? |
|---|---|---|---|
| `ClaudePractice/CLAUDE.md` | All exercises, all team members | Yes | Everyone |
| `Ex2/CLAUDE.md` | Ex2 only, all team members | Yes | Everyone |
| `Ex2/CLAUDE.local.md` | Ex2 only, this machine | No (gitignored) | You only |

---

## Milestone 2 — Path-Specific Rules (`.claude/rules/`)

### The Problem it Solves

If ALL team rules go into `CLAUDE.md`, it becomes large and expensive — every token costs API
calls on every request. Worse, REST API naming rules are irrelevant noise when editing a test file.

**Path-specific rules load only when Claude is editing a matching file.**

### The Rules Directory Structure

```
Ex2/.claude/rules/
├── general-standards.md      ← No paths: ALWAYS loaded
├── api-conventions.md        ← paths: src/api/**/*
└── testing-conventions.md   ← paths: **/*.test.*, **/*.spec.*
```

### The YAML Frontmatter Controls When a Rule Loads

```mermaid
graph LR
    subgraph "general-standards.md"
        GS["---<br/>description: General TS standards<br/>(no paths key)<br/>---<br/><br/>Always loaded for all files"]
    end

    subgraph "api-conventions.md"
        AC["---<br/>description: REST API conventions<br/>paths:<br/>  - src/api/**/*<br/>---<br/><br/>Only loads for API files"]
    end

    subgraph "testing-conventions.md"
        TC["---<br/>description: Testing conventions<br/>paths:<br/>  - **/*.test.*<br/>  - **/*.spec.*<br/>---<br/><br/>Only loads for test files"]
    end
```

### Which Rules Load per File

```mermaid
flowchart TD
    File{What file are you editing?}

    File -->|"src/utils/helpers.ts"| A[general-standards only]
    File -->|"src/api/users.ts"| B["general-standards<br/>+ api-conventions"]
    File -->|"tests/users.test.ts"| C["general-standards<br/>+ testing-conventions"]
    File -->|"src/api/users.test.ts"| D["general-standards<br/>+ api-conventions<br/>+ testing-conventions"]

    style A fill:#e0f2fe
    style B fill:#dcfce7
    style C fill:#fef9c3
    style D fill:#fee2e2
```

### What Each Rule Contains

**`general-standards.md`** (always active):
- No implicit `any` — all types explicit
- Import ordering: external → internal → relative
- `unknown` instead of `any` for truly dynamic types
- No `console.log` in production (use a proper logger)

**`api-conventions.md`** (active only in `src/api/**`):
- Plural noun routes: `GET /users`, not `GET /getUser`
- No verbs in routes — the HTTP method IS the verb
- Correct status codes: `201` for POST, `204` for DELETE, `400` for validation
- Standard response envelope `{ data, error, meta }`
- Auth check before business logic

**`testing-conventions.md`** (active only in `*.test.ts`):
- AAA pattern: Arrange → Act → Assert
- No `test.only()` — breaks CI
- No `test.skip()` — ignored tests rot
- Mock external dependencies, never mock what you're testing

> **Certification key point:** `paths:` in the YAML frontmatter is the trigger mechanism.
> No `paths:` = loads at session start (like CLAUDE.md). With `paths:` = on-demand only.

---

## Milestone 3 — Custom Skills (`.claude/skills/`)

### What is a Skill?

A **skill** is a reusable slash command you define. When you type `/api-review`, Claude runs
a specific prompt with specific tools. Skills live in `.claude/skills/<name>/SKILL.md`.

### The Two Skills Built

```
Ex2/.claude/skills/
├── api-review/SKILL.md     ← /api-review  (read-only code review)
└── run-tests/SKILL.md      ← /run-tests   (run Jest, report results)
```

### Skill YAML Frontmatter — All Fields

```mermaid
graph TD
    Skill["SKILL.md frontmatter"]

    Skill --> Name["name: api-review<br/>The slash command trigger"]
    Skill --> Desc["description: ...<br/>What it does (shown in /help)"]
    Skill --> Context["context: fork<br/>Isolation mode"]
    Skill --> Tools["allowed-tools: Read Grep Glob<br/>What tools the skill can use"]
    Skill --> Invoke["user-invocable: true<br/>User can trigger with /api-review"]

    Context --> Fork["fork = runs in separate<br/>subagent context window<br/>Main conversation untouched"]
    Context --> None["(omit) = runs in current<br/>conversation context<br/>File reads add to context"]
```

### `context: fork` — The Key Isolation Concept

```mermaid
sequenceDiagram
    participant User
    participant MainConversation as Main Conversation
    participant Subagent as Skill Subagent (forked)

    User->>MainConversation: /api-review

    Note over MainConversation: Forks a new subagent
    MainConversation->>Subagent: Launch with skill prompt + allowed-tools

    Subagent->>Subagent: Read users.ts (file contents stay here)
    Subagent->>Subagent: Read api-conventions.md
    Subagent->>Subagent: Analyze violations
    Subagent->>Subagent: Build review report

    Note over Subagent: Subagent terminates
    Subagent-->>MainConversation: Return final report only

    MainConversation->>User: Show review report

    Note over MainConversation: All file reads, analysis, intermediate steps are GONE. Only the result remains.
```

### `allowed-tools` — Capability Restriction

```mermaid
graph TD
    subgraph "/api-review skill"
        AT1["allowed-tools: Read Grep Glob"]
        AT1 --> R1["✓ Can read files"]
        AT1 --> R2["✓ Can search code"]
        AT1 --> X1["✗ Cannot run Bash"]
        AT1 --> X2["✗ Cannot edit files"]
        AT1 --> X3["✗ Cannot run npm"]
    end

    subgraph "/run-tests skill"
        AT2["allowed-tools: Bash(npm test *) Read"]
        AT2 --> R3["✓ Can run npm test commands"]
        AT2 --> R4["✓ Can read files"]
        AT2 --> X4["✗ Cannot run other Bash commands (git, rm, curl, etc.)"]
        AT2 --> X5["✗ Cannot edit files"]
    end
```

> **Certification key point:** `context: fork` + `allowed-tools` together create safe,
> predictable, reusable commands. Fork isolates the context. `allowed-tools` restricts
> what the skill can touch. Together, they make automation safe.

### Skill vs CLAUDE.md — When to Use Each

| Question | Use CLAUDE.md | Use a Skill |
|---|---|---|
| "What standards always apply?" | Yes | No |
| "Run an analysis on demand" | No | Yes |
| "Enforce a naming rule passively" | Yes | No |
| "Run a multi-step automated workflow" | No | Yes |
| "Something every team member should know" | Yes | No |
| "Something invoked explicitly with a command" | No | Yes |

---

## Milestone 4 — MCP Server Configuration (`.mcp.json`)

### What MCP Is

**MCP (Model Context Protocol)** servers give Claude access to external tools beyond file reading
— databases, APIs, documentation systems, custom scripts. Each MCP server exposes tools that
Claude can call like any other tool.

### Two Places to Configure MCP Servers

```mermaid
graph TD
    Personal["~/.claude.json<br/>─────────────────<br/>Your personal servers<br/>Active for ALL projects<br/>Never committed to git"]
    Project[".mcp.json (project root)<br/>─────────────────<br/>Team servers<br/>Shared via git<br/>Active for this project only"]

    Both["Claude Code loads BOTH simultaneously"]

    Personal --> Both
    Project --> Both

    Both --> Claude["Claude sees all tools<br/>from both sources"]

    Note["If both define a server named 'docs'<br/>the project .mcp.json wins"]
```

### The `.mcp.json` Structure

```json
{
  "mcpServers": {
    "project-docs": {
      "type": "stdio",
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-filesystem", "docs/"]
    },
    "project-db": {
      "type": "stdio",
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-sqlite", "${PROJECT_DB_PATH}"],
      "env": {
        "PROJECT_DB_PATH": "${PROJECT_DB_PATH}"
      }
    }
  }
}
```

### The Credential Safety Pattern

```mermaid
flowchart LR
    subgraph "❌ WRONG — Never do this"
        Bad[".mcp.json<br/><br/>'PROJECT_DB_PATH':<br/>'/c/Users/alice/prod.db'"]
        Bad --> BadResult["Hardcoded path committed<br/>Different on every machine<br/>May expose sensitive paths"]
    end

    subgraph "✓ CORRECT — Environment variable expansion"
        Good[".mcp.json<br/><br/>'PROJECT_DB_PATH':<br/>'${PROJECT_DB_PATH}'"]
        Env[".env.example (committed)<br/>PROJECT_DB_PATH=/path/to/your.db"]
        EnvLocal[".env.local (gitignored)<br/>PROJECT_DB_PATH=/c/Users/alice/real.db"]

        Good --> Shell["${PROJECT_DB_PATH} substituted<br/>from shell environment at runtime"]
        Env --> EnvLocal
        EnvLocal --> Shell
    end

    style Bad fill:#fee2e2
    style Good fill:#dcfce7
```

### MCP Server Types

| Type | How it communicates | Use case |
|---|---|---|
| `stdio` | stdin/stdout with a child process | Most common: filesystem, DB, npm packages |
| `sse` | HTTP Server-Sent Events | Remote servers, APIs |
| `http` | HTTP POST requests | Web-based MCP servers |

### How a Team Onboards with MCP

```mermaid
flowchart TD
    Clone[New dev clones the repo] --> HasMCP[".mcp.json is committed<br/>Team servers are defined"]
    HasMCP --> CopyEnv["Copy .env.example to .env.local<br/>Fill in personal paths/secrets"]
    CopyEnv --> Start["Start Claude Code<br/>All MCP servers load automatically"]
    Start --> Verify["Run /mcp in Claude Code<br/>Verify servers are listed"]
```

> **Certification key point:** `.mcp.json` is the team's tool registry. It is protected —
> Claude Code will never auto-edit it even in permissive modes. Credentials always use
> `${ENV_VAR}` expansion, never hardcoded values.

---

## Milestone 5 — Plan Mode vs Direct Execution

### What Plan Mode Is

Plan mode is **NOT a safety feature** — it's a **research mode**. Claude reads files, explores
the codebase, and proposes changes WITHOUT executing them. You see the full plan, then approve.

### When Plan Mode Helps vs Hurts

```mermaid
quadrantChart
    title Plan Mode Usefulness
    x-axis "Few files affected" --> "Many files affected"
    y-axis "Obvious approach" --> "Multiple valid approaches"
    quadrant-1 Use Plan Mode
    quadrant-2 Strong Plan Mode
    quadrant-3 Direct Mode
    quadrant-4 Consider Plan Mode
    Single-file bug fix: [0.1, 0.1]
    Typo correction: [0.05, 0.05]
    New feature with design choices: [0.7, 0.9]
    Multi-file migration: [0.85, 0.4]
    Add pagination: [0.5, 0.85]
    Fix a known config value: [0.15, 0.1]
```

### The Three Test Scenarios

```mermaid
flowchart TD
    subgraph "Task A: Single-file bug fix"
        A1["Bug in src/utils/helpers.ts<br/>Wrong comparison operator"] --> A2["Direct Mode<br/>✓ Claude fixes in one shot<br/>Plan mode = overkill"]
        style A1 fill:#dbeafe
        style A2 fill:#dcfce7
    end

    subgraph "Task B: Multi-file migration"
        B1["Migrate all src/api/*.ts<br/>from old-http-client<br/>to new-http-client"] --> B2["Direct Mode<br/>Risk: changes files mid-stream<br/>without seeing full scope"]
        B1 --> B3["Plan Mode ✓<br/>Lists ALL files it will touch<br/>BEFORE starting any changes"]
        style B1 fill:#dbeafe
        style B2 fill:#fee2e2
        style B3 fill:#dcfce7
    end

    subgraph "Task C: Feature with design choices"
        C1["Add pagination<br/>to users API"] --> C2["Direct Mode<br/>Picks one approach silently<br/>You may disagree later"]
        C1 --> C3["Plan Mode ✓<br/>Surfaces: cursor vs offset?<br/>query params vs headers?<br/>You choose the approach"]
        style C1 fill:#dbeafe
        style C2 fill:#fee2e2
        style C3 fill:#dcfce7
    end
```

### Plan Mode Flow

```mermaid
sequenceDiagram
    participant U as User
    participant C as Claude Code

    U->>C: Add pagination to users API (in Plan Mode)
    
    C->>C: Read src/api/users.ts
    C->>C: Read src/services/userService.ts
    C->>C: Identify 3 design options
    
    C-->>U: Here is the plan — approve?
    Note over C: Will modify: users.ts, userService.ts, users.test.ts
    Note over C: Design choice: cursor-based vs offset-based
    Note over C: Option A — Cursor (better for large datasets)
    Note over C: Option B — Offset (simpler, OK for small datasets)
    Note over C: Query params: ?limit=10&offset=20

    U->>C: Yes, use cursor-based
    
    C->>C: Execute plan exactly as described
    C-->>U: Done — 3 files modified
```

### How to Toggle Plan Mode

```mermaid
graph LR
    A["Press Shift+Tab<br/>during a session"] --> PlanMode[Plan Mode ON]
    B["claude --permission-mode plan<br/>at startup"] --> PlanMode
    C["Press Shift+Tab again"] --> DirectMode[Direct Mode ON]
    PlanMode --> DirectMode
```

> **Certification key point:** Plan mode value scales with: (1) how many files change,
> (2) how many valid approaches exist, (3) how hard it would be to undo a wrong choice.
> For isolated obvious fixes, plan mode wastes time.

---

## Full Configuration Architecture

```mermaid
graph TD
    subgraph "What Claude Always Knows"
        Root["ClaudePractice/CLAUDE.md<br/>Universal team rules"] --> Ex2CLAUDE["Ex2/CLAUDE.md<br/>TypeScript rules"]
        Ex2CLAUDE --> LocalCLAUDE["Ex2/CLAUDE.local.md<br/>Personal overrides"]
    end

    subgraph "What Claude Knows Per File"
        GS[".claude/rules/general-standards.md<br/>Always loaded (no paths)"]
        AC[".claude/rules/api-conventions.md<br/>paths: src/api/**/*"]
        TC[".claude/rules/testing-conventions.md<br/>paths: **/*.test.*"]
    end

    subgraph "Reusable Commands"
        S1[".claude/skills/api-review/SKILL.md<br/>/api-review — read-only, forked"]
        S2[".claude/skills/run-tests/SKILL.md<br/>/run-tests — npm only, forked"]
    end

    subgraph "External Tool Connections"
        MCP[".mcp.json<br/>project-docs (filesystem)<br/>project-db (sqlite)"]
        ENV[".env.example<br/>Credential template<br/>${PROJECT_DB_PATH}"]
    end

    All["Claude Code<br/>(Claude's effective knowledge<br/>when editing any file)"]

    Root --> All
    Ex2CLAUDE --> All
    GS --> All
    AC --> All
    TC --> All
    S1 --> All
    S2 --> All
    MCP --> All
```

---

## Claude Code Discovery Mechanism

Claude Code **automatically discovers** all configuration files by convention:

```mermaid
flowchart TD
    Start["Claude Code opens a file"] --> Step1

    Step1["1. Walk CLAUDE.md hierarchy<br/>From current dir up to git root<br/>Each level appends to parent"]

    Step1 --> Step2["2. Scan .claude/rules/<br/>Load all rules without paths (always active)<br/>Load matching rules WITH paths (triggered by current file)"]

    Step2 --> Step3["3. Register .claude/skills/<br/>Make each SKILL.md available<br/>as a slash command<br/>/api-review, /run-tests, etc."]

    Step3 --> Step4["4. Load .mcp.json<br/>Project-level MCP servers<br/>+ ~/.claude.json personal servers<br/>Both loaded simultaneously"]

    Step4 --> Step5["5. Claude is ready<br/>Full configured context<br/>no manual setup needed"]
```

> **Certification key point:** The entire configuration system is **convention-driven** —
> you create the right files in the right places, and Claude Code discovers them automatically.
> No registration, no imports, no manual linking.

---

## The `.env.example` Pattern

This is how teams safely share credential requirements without sharing actual credentials:

```mermaid
flowchart LR
    Template[".env.example<br/>(committed to git)<br/>─────────────<br/>PROJECT_DB_PATH=/path/to/your.db<br/>API_KEY=your-key-here<br/><br/>Team sees: 'you need these vars'"]

    PersonalA[".env.local (Alice's machine)<br/>─────────────<br/>PROJECT_DB_PATH=/c/Users/alice/dev.db<br/>API_KEY=ak_live_alice123<br/><br/>Gitignored — Alice only"]

    PersonalB[".env.local (Bob's machine)<br/>─────────────<br/>PROJECT_DB_PATH=/home/bob/databases/ex2.db<br/>API_KEY=ak_live_bob456<br/><br/>Gitignored — Bob only"]

    Template -->|"cp .env.example .env.local"| PersonalA
    Template -->|"cp .env.example .env.local"| PersonalB
```

---

## Certification Summary Card

| Concept | What to Know |
|---|---|
| **CLAUDE.md hierarchy** | Additive stack: root → exercise → local. More specific files APPEND, never replace. Scope is directory-based |
| **CLAUDE.local.md** | Machine-local overrides. Always gitignored. Team rules vs personal preferences separation |
| **Path-specific rules** | `.claude/rules/` files. YAML `paths:` field controls when they load. No `paths:` = always loaded |
| **Rule loading trigger** | Rules with `paths:` load only when Claude reads a file matching the glob. Not just opened — read by Claude |
| **Skills** | `.claude/skills/<name>/SKILL.md`. Reusable slash commands. Invoked with `/<name>` |
| **`context: fork`** | Skill runs in isolated subagent. File reads + analysis stay in subagent. Only final result returned to main conversation |
| **`allowed-tools`** | Restricts what a skill can do. `Read Grep Glob` = read-only. `Bash(npm test *)` = only npm test commands |
| **MCP servers** | Give Claude access to external tools. Two sources: `~/.claude.json` (personal) and `.mcp.json` (project/team) |
| **MCP credential safety** | Never hardcode values in `.mcp.json`. Use `${ENV_VAR}` expansion. `.env.example` documents what's needed |
| **Plan mode** | Research mode — reads and plans without executing. Approval required before changes. Toggle: Shift+Tab |
| **Plan mode tradeoffs** | Use for: multi-file changes, design decisions, unfamiliar codebases. Skip for: obvious single-file fixes |
| **Convention-driven discovery** | Claude Code auto-discovers all config files by path convention. No registration or imports needed |

---

## Teaching Checkpoint Questions (from the Plan)

| After | Question to be able to answer |
|---|---|
| M1 | "Why are there two CLAUDE.md files? What would happen if I put everything in one?" |
| M2 | "Why not just put all rules in CLAUDE.md? What does the `paths:` field actually do?" |
| M3 | "What's the difference between a skill and a CLAUDE.md instruction? When do you use each?" |
| M4 | "Why is `${ENV_VAR}` safer than hardcoding the value? What happens if the env var isn't set?" |
| M5 | "When does plan mode HURT rather than help? Give an example." |

### Quick Answers

**M1:** Two files keep scope clean. One universal `CLAUDE.md` would apply TypeScript rules even in Ex1's Python code. The exercise-specific file only loads when you're in that folder.

**M2:** One big `CLAUDE.md` sends every rule to every request, wasting tokens and polluting context. `paths:` makes rules lazy-loaded — they only appear when Claude is editing a file that actually needs them.

**M3:** CLAUDE.md = passive knowledge Claude always has. Skill = active workflow you trigger on-demand. Use CLAUDE.md for standards; use skills for multi-step tasks with specific tool access.

**M4:** Hardcoded paths break on other machines and may expose environment details. `${ENV_VAR}` means the `.mcp.json` is safe to commit — each developer sets the variable locally. If unset, Claude Code shows an error instead of silently failing with wrong data.

**M5:** Plan mode hurts for simple, obvious fixes (single file, clear solution). The overhead of reading, planning, and seeking approval is pure friction when there's only one sensible fix. Direct mode is faster and correct.
