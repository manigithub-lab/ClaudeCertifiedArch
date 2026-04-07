# Ex1 — Multi-Tool Agent with Escalation Logic
## Visual Explanation for Certification Preparation

---

## What Was Built

A **banking AI agent** where Claude doesn't just chat — it calls real code to check balances, move money, and enforce business rules. Think of it as Claude being given a set of "buttons" it can press, and your Python code controlling what those buttons actually do.

---

## The 4 Milestones at a Glance

```mermaid
graph LR
    M1["Milestone 1<br/>Tool Design"] --> M2["Milestone 2<br/>Agentic Loop"]
    M2 --> M3["Milestone 3<br/>Structured Errors + Retry"]
    M3 --> M4["Milestone 4<br/>Escalation Hook"]

    style M1 fill:#dbeafe,stroke:#3b82f6
    style M2 fill:#dcfce7,stroke:#22c55e
    style M3 fill:#fef9c3,stroke:#eab308
    style M4 fill:#fee2e2,stroke:#ef4444
```

---

## Milestone 1 — Tool Design (`tools.py`)

### What it is
You define a "menu" of 4 actions Claude is allowed to take. Each tool has:
- A **name** (Claude uses this to call it)
- A **description** (tells Claude WHEN and WHEN NOT to use it)
- An **input schema** (what parameters are required)

### The 4 Tools

```mermaid
graph TD
    Tools[4 Banking Tools]

    Tools --> T1["get_account_balance<br/>Read one account"]
    Tools --> T2["get_account_summary<br/>Read ALL accounts"]
    Tools --> T3["transfer_between_accounts<br/>Move money internally"]
    Tools --> T4["initiate_external_payment<br/>Pay external person/vendor"]

    T1 -.->|never modifies state| ReadOnly([Read-Only])
    T2 -.->|never modifies state| ReadOnly
    T3 -.->|both accounts must be yours| Internal([Internal Transfer])
    T4 -.->|sending to someone else| External([External Payment])
```

### Why Tool Descriptions Matter

Two tools do similar things (transfer money). Claude must choose the right one.
The description acts as the decision rule:

```mermaid
flowchart TD
    User["User: 'Pay my landlord $800'"]
    User --> Read[Claude reads both tool descriptions]

    Read --> T3Desc["transfer_between_accounts:<br/>'DO NOT use for external parties'"]
    Read --> T4Desc["initiate_external_payment:<br/>'USE when paying external person ✓'"]

    T3Desc --> Wrong([Wrong tool — rejected by description])
    T4Desc --> Right([Correct tool selected])

    style Wrong fill:#fee2e2
    style Right fill:#dcfce7
```

> **Certification key point:** Tool description precision IS the guardrail. There is no separate filter — the words in the description directly shape Claude's behavior.

---

## Milestone 2 — The Agentic Loop (`banking_agent.py`)

### What it is
The engine that keeps Claude working until a task is fully done. Claude loops through steps until it signals it's finished.

### The Loop

```mermaid
flowchart TD
    Start([User sends a message]) --> Init["messages = [{role: user, content: user_message}]"]
    Init --> API[Send messages list to Claude API]

    API --> Stop{stop_reason?}

    Stop -->|"end_turn"| Extract[Extract text from response]
    Extract --> Return([Return final answer to user])

    Stop -->|"tool_use"| Append1["Append assistant response<br/>to messages list"]
    Append1 --> Execute[Execute each requested tool]
    Execute --> Results["Append tool results<br/>as role: 'user' turn"]
    Results --> API

    Stop -->|"max_tokens or other"| Error([Return error])
```

### The Messages List — How the Agent "Remembers"

There is no separate memory system. The `messages` list IS the memory.
It grows each iteration, giving Claude full context of everything that happened:

```mermaid
sequenceDiagram
    participant U as User
    participant A as Agent (Python)
    participant C as Claude API
    participant T as Tools

    U->>A: "Transfer $500 from ACC001 to ACC002"
    Note over A: messages = [user: "Transfer..."]

    A->>C: Send messages + tool definitions
    C-->>A: stop_reason=tool_use, calls transfer_between_accounts

    Note over A: messages grows: + assistant turn (tool call)

    A->>T: execute transfer_between_accounts(500)
    T-->>A: {"status":"success", "transaction_id":"TXN0001"}

    Note over A: messages grows: + user turn (tool result)

    A->>C: Send updated messages (now 3 turns)
    C-->>A: stop_reason=end_turn, "Your transfer of $500 is complete!"

    A->>U: "Your transfer of $500 is complete!"
```

### The Critical Rule — Tool Results go in `user` Role

```mermaid
graph LR
    Wrong["❌ WRONG<br/>messages.append<br/>role: assistant<br/>content: tool_result"] 
    Right["✓ CORRECT<br/>messages.append<br/>role: user<br/>content: tool_result"]

    style Wrong fill:#fee2e2,stroke:#ef4444
    style Right fill:#dcfce7,stroke:#22c55e
```

> **Certification key point:** Only Claude writes `assistant` turns. Tool results, user messages, and everything else is `user` role. This is a required API contract — getting it wrong breaks the loop.

---

## Milestone 3 — Structured Errors + Retry (`tools.py` + `banking_agent.py`)

### What it is
Instead of returning plain text errors, every tool returns a machine-readable JSON error that tells the agent *what went wrong and what to do next*.

### The Error Contract

```mermaid
graph TD
    Error[Tool Error Response]

    Error --> Cat["errorCategory<br/>(what kind of error)"]
    Error --> Retry["isRetryable<br/>(should agent try again?)"]
    Error --> Code["code<br/>(machine-readable label)"]
    Error --> Desc["description<br/>(human-readable, for Claude to relay)"]

    Cat --> T["transient<br/>Temp issue, retry"]
    Cat --> V["validation<br/>Bad input, user must fix"]
    Cat --> P["permission<br/>Not authorized, blocked"]

    T -.->|isRetryable: true| RetryPath([Agent retries automatically])
    V -.->|isRetryable: false| UserPath([Claude explains to user])
    P -.->|isRetryable: false| UserPath
```

### The Three Error Categories

| Category | Retryable | Real-world example | What agent does |
|---|---|---|---|
| `transient` | Yes | Database timeout | Waits 1 sec, retries up to 2 times |
| `validation` | No | Insufficient funds | Claude tells user what's wrong |
| `permission` | No | Accessing Bob's account | Claude explains it's not allowed |

### Retry Flow

```mermaid
flowchart TD
    Call[dispatch_tool_with_retry called] --> Execute[Run tool handler]
    Execute --> Parse[Parse JSON result]

    Parse --> Check{"Error with<br/>isRetryable=true?"}

    Check -->|No - success or non-retryable| Return([Return result to Claude])

    Check -->|Yes AND attempts remaining| Sleep[Wait 1 second]
    Sleep --> Execute

    Check -->|Yes AND attempts exhausted| Return
```

> **Certification key point:** Structured errors give the orchestrator a *protocol* for recovery. Plain text errors force Claude to guess what to do — structured errors make the decision deterministic.

---

## Milestone 4 — Escalation Hook (`escalation.py`)

### What it is
A **pre-execution interceptor** — code that runs *before* the tool handler. It can block a tool call entirely and return a different result. The model never knows the difference.

### The Rule
Any transfer or payment **above $3,000** is blocked and flagged for human review.

### The Hook Position

```mermaid
flowchart TD
    Claude[Claude requests a tool call] --> Hook{"check_escalation_threshold<br/>runs BEFORE handler"}

    Hook -->|"amount ≤ $3000 returns None"| Handler[Run actual tool handler]
    Hook -->|"amount > $3000 returns escalation dict"| Block[Tool handler is NEVER called]

    Handler --> NormalResult[Success or error JSON]
    Block --> EscResult["Escalation JSON<br/>{status: escalated, escalation_id: ABC123}"]

    NormalResult --> Claude2[Claude sees result, responds to user]
    EscResult --> Claude2

    Claude2 --> User[User gets response]
```

### Escalation Lifecycle

```mermaid
stateDiagram-v2
    [*] --> pending_approval: Amount exceeds $3000

    pending_approval --> approved: Bank officer approves
    pending_approval --> denied: Bank officer denies

    approved --> [*]: Transaction can now proceed
    denied --> [*]: Transaction cancelled
```

### What the Model Sees vs What Actually Happened

```mermaid
sequenceDiagram
    participant U as User
    participant A as Agent
    participant Hook as Escalation Hook
    participant Handler as Tool Handler
    participant C as Claude

    U->>A: "Transfer $9000 from ACC001 to ACC002"
    A->>C: Send message
    C-->>A: tool_use: transfer_between_accounts(amount=9000)

    A->>Hook: check_escalation_threshold("transfer", {amount: 9000})
    Note over Hook: 9000 > 3000 → BLOCK
    Hook-->>A: {status: "escalated", escalation_id: "ABC123"}

    Note over Handler: Handler is NEVER called

    A->>C: tool_result: {status: "escalated", escalation_id: "ABC123"}
    C-->>A: end_turn: "Your $9,000 transfer needs approval. Ref: ABC123..."
    A->>U: "Your $9,000 transfer needs approval. Ref: ABC123..."
```

> **Certification key point:** The orchestrator (Python) has hard authority. The model cannot override it, cannot see around it, and cannot retry it. This is how you enforce business rules that **must not** be delegated to the model.

---

## Full System Architecture

```mermaid
graph TD
    User([User]) -->|query| RunAgent["run_agent()<br/>banking_agent.py"]

    RunAgent --> ClaudeAPI["Claude API<br/>claude-haiku-4-5"]

    ClaudeAPI -->|"stop_reason: tool_use"| ToolDispatch[dispatch_tool_with_retry]
    ClaudeAPI -->|"stop_reason: end_turn"| FinalText([Final text response])

    ToolDispatch --> EscHook{"check_escalation<br/>_threshold()"}

    EscHook -->|blocked| EscResult[Escalation Result]
    EscHook -->|allowed| Handlers

    subgraph tools.py
        Handlers[Tool Handlers]
        Handlers --> B1[handle_get_account_balance]
        Handlers --> B2[handle_get_account_summary]
        Handlers --> B3[handle_transfer_between_accounts]
        Handlers --> B4[handle_initiate_external_payment]
    end

    B1 & B2 & B3 & B4 --> StructuredResult["Structured JSON<br/>{status, errorCategory, isRetryable...}"]

    StructuredResult --> RetryCheck{"isRetryable<br/>& attempts left?"}
    RetryCheck -->|yes| ToolDispatch
    RetryCheck -->|no| MessageList

    EscResult --> MessageList
    MessageList["messages list<br/>append as user role"] --> ClaudeAPI

    FinalText --> User
```

---

## Certification Summary Card

| Concept | What to Know |
|---|---|
| **Agentic loop** | `while True` driven by `stop_reason`: `tool_use` → execute tools → loop; `end_turn` → return |
| **Messages list** | IS the agent's memory. Grows every iteration. Full history sent every API call |
| **Tool results role** | Always `"role": "user"` — never `"role": "assistant"` |
| **Tool descriptions** | `USE WHEN` / `DO NOT USE WHEN` directly controls Claude's tool selection |
| **Structured errors** | Machine-readable JSON with `errorCategory` and `isRetryable` tells agent what to do |
| **Three error types** | `transient` (retry), `validation` (user must fix), `permission` (blocked) |
| **Pre-execution hook** | Runs before the handler; model cannot see or override it; enforces hard business rules |
| **Orchestrator authority** | Python code is the authority; Claude is the reasoner. Hard rules live in code, not prompts |
| **Escalation pattern** | Block tool → generate reference ID → return as tool result → Claude explains to user |
