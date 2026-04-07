# Exercise 1: Build a Multi-Tool Agent with Escalation Logic

A comprehensive learning exercise in building Claude-powered agentic systems with tool integration, error handling, and business rule enforcement.

## Overview

This exercise walks you through 5 progressive milestones, each reinforcing key concepts in agentic architecture:

| Milestone | Concept | Files | Key Learning |
|-----------|---------|-------|--------------|
| 1 | Tool Design | `tools.py` | Precise descriptions prevent tool selection confusion |
| 2 | Agentic Loop | `banking_agent.py` | Messages list grows; `stop_reason` drives control flow |
| 3 | Error Handling | `tools.py` + retry logic | Structured errors enable smart recovery strategies |
| 4 | Escalation Hook | `escalation.py` + integration | Orchestrator intercepts & blocks calls to enforce rules |
| 5 | Multi-Concern Synthesis | `test_scenarios.py` | Model decomposes complex requests & synthesizes responses |

## Files

```
Ex1/
├── tools.py              # Tool definitions (M1) + handlers with errors (M3)
├── banking_agent.py      # Agentic loop (M2) + retry logic (M3) + escalation (M4)
├── escalation.py         # Pre-execution hook (M4)
├── test_scenarios.py     # Multi-concern test suite (M5)
└── README.md             # This file
```

## Setup

```bash
# Install dependencies
pip install anthropic

# Set API key (choose one method)
# Option 1: Environment variable
export ANTHROPIC_API_KEY="sk-ant-your-key-here"

# Option 2: Create .env file in Ex1/ directory
echo "ANTHROPIC_API_KEY=sk-ant-your-key-here" > .env
pip install python-dotenv
# Then load it at the start of banking_agent.py
```

## Running Each Milestone

### Milestone 1: Tool Design
```bash
python tools.py
```
**Verify:** Output shows 4 tool definitions with clear descriptions differentiating their purposes.

**Key insight:** Read each tool description aloud. Could a non-technical colleague understand when to use each tool vs. the others?

---

### Milestone 2: Agentic Loop
```bash
python banking_agent.py
```
**Verify:** Agent responds to queries using the tool definitions. Watch how the messages list grows.

**Key insight:** The `stop_reason == "end_turn"` vs. `"tool_use"` decision is the core of agentic loops.

**Note:** Requires API key to run. First query will take ~3-5 seconds.

---

### Milestone 3: Error Handling & Retry
```bash
python banking_agent.py
```
**Verify:** Try these test queries:
- ✓ `"Transfer $500 from ACC001 to ACC002"` → succeeds
- ✗ `"Transfer $9999 from ACC001 to ACC002"` → explains insufficient funds
- ✗ `"Transfer $100 from ACC003 to ACC001"` → explains unauthorized account
- ✗ `"Transfer $200 from ACC001 to ACC999"` → explains invalid destination

**Key insight:** The model interprets structured error JSON and explains it naturally. Transient errors are retried; validation/permission errors are explained.

---

### Milestone 4: Escalation Hook
```bash
python escalation.py
```
**Verify:** Large transfers ($8000) trigger escalation; small ones ($500) proceed.

**Then in banking_agent.py:**
- `"I need to transfer $8000 from my savings to my checking"` → escalation reference ID, no execution
- `"Transfer $2999 from ACC002 to ACC001"` → succeeds normally

**Key insight:** The orchestrator blocks tool execution **before** it runs. The model cannot override this.

---

### Milestone 5: Multi-Concern Synthesis
```bash
python test_scenarios.py
```
**Verify:** All 5 scenarios run (requires API key; ~60 seconds total).

**Key insight:** Watch how the model decomposes compound requests into multiple tool calls across multiple loop iterations, then synthesizes a unified response.

---

## Domain: Banking Assistant

The exercise uses a realistic banking domain with 4 tools:

| Tool | Purpose | Example |
|------|---------|---------|
| `get_account_balance` | Single account balance | "What's in ACC001?" |
| `get_account_summary` | All accounts at once | "Show me all my accounts" |
| `transfer_between_accounts` | Internal transfer | "Move $500 from savings to checking" |
| `initiate_external_payment` | Pay external party | "Pay Bob $200 for rent" |

**Account data:**
- ACC001 (Alice, checking): $5,000
- ACC002 (Alice, savings): $12,000
- ACC003 (Bob, checking): $800

---

## Key Concepts

### 1. Tool Descriptions (Milestone 1)
Good descriptions say both **when to use** AND **when NOT to use** a tool:
- ❌ "Transfers money" (vague, doesn't differentiate)
- ✓ "Moves funds between **your own accounts**. Use this for internal transfers. Do NOT use this for paying external people — use initiate_external_payment instead." (clear boundary)

### 2. The Agentic Loop (Milestone 2)
```
user_message → [messages] → Claude API → response
   ↓
stop_reason == "end_turn"? → return final text
   ↓
stop_reason == "tool_use"? → execute tools → append results → loop
```

The **messages list** is the agent's memory. Each iteration grows the list, giving Claude full context.

### 3. Structured Errors (Milestone 3)
Errors have a **contract** the orchestrator and model both understand:
```json
{
  "status": "error",
  "errorCategory": "validation",           // validation | transient | permission
  "isRetryable": false,                    // agent decides retry strategy
  "code": "INSUFFICIENT_FUNDS",            // machine-readable code
  "description": "Account has $500, need $1000"  // human-readable explanation
}
```

The model interprets the description and explains it naturally (never echoes JSON).

### 4. Escalation Hook (Milestone 4)
The orchestrator intercepts tool calls **before execution**:
```python
escalation = check_escalation_threshold(tool_name, tool_input)
if escalation is not None:
    # Block the call — return escalation as tool result
else:
    # Proceed normally — execute the handler
```

This is how you enforce hard business rules the model cannot override.

### 5. Multi-Concern Decomposition (Milestone 5)
Real users send compound requests. The agent should:
1. Decompose: "Pay Bob AND show balances" → 2 tool calls
2. Execute: Call both tools (potentially across multiple loop iterations)
3. Synthesize: "I paid Bob $200 [result]. Your balances are: ACC001=$4800, ACC002=$12000 [result]."

---

## Testing Tips

### Add verbose logging to see loop iterations:
```python
response = run_agent("Your query here", verbose=True)
```

Output shows:
- Each iteration number
- `stop_reason` at each step
- Tool calls and their inputs
- Escalations triggered

### Manually test error scenarios:
```python
# In banking_agent.py or interactive shell:
from banking_agent import run_agent

# Should fail with insufficient funds
print(run_agent("Transfer $15000 from ACC001 to ACC002"))

# Should fail with unauthorized
print(run_agent("Transfer $100 from ACC003 to ACC001"))

# Should escalate
print(run_agent("Transfer $5000 from ACC002 to ACC001"))
```

### Check escalation state:
```python
from escalation import PENDING_ESCALATIONS, list_pending_escalations

# After a large transfer:
pending = list_pending_escalations()
print(f"Pending escalations: {pending}")

# Approve one:
from escalation import approve_escalation
approve_escalation("ESCALATION_ID_HERE")
```

---

## Common Pitfalls

| Pitfall | Why | Fix |
|---------|-----|-----|
| API key not set | Claude API requires authentication | `export ANTHROPIC_API_KEY="sk-ant-..."` |
| Tool results in wrong role | API expects `"role": "user"` for tool results | Check banking_agent.py line ~95 |
| Model echoes raw JSON errors | Model is interpreting error dicts literally | Strengthen system prompt: "Never show raw JSON" |
| Escalation doesn't trigger | Hook runs at wrong point in code | Escalation check must be BEFORE dispatch_tool_with_retry |
| Multi-concern response incomplete | Model didn't address all concerns | Try compound query again — agentic loops are probabilistic |

---

## Domains Reinforced

- **Domain 1** (Agentic Architecture & Orchestration): How loops, stop_reason, and message management work
- **Domain 2** (Tool Design & MCP Integration): How descriptions shape model behavior
- **Domain 5** (Context Management & Reliability): How errors, retries, and escalations keep systems reliable

---

## Next Steps

Once you've completed all 5 milestones:

1. **Experiment:** Modify the escalation threshold, add new tools, create new scenarios
2. **Extend:** Add a database backend instead of in-memory ACCOUNTS dict
3. **Deploy:** Integrate into a real application (e.g., a Slack bot or web API)
4. **Advance:** Move on to Exercise 2, 3, 4 (similar structure, different domains)

---

## Questions?

Each milestone has inline comments explaining the key concepts. Read them as you work through the code. The docstrings in each file walk you through the thinking at each stage.

Happy learning!
