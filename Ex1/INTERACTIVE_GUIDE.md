# Interactive Banking Agent — Live Customer Simulation

## Overview

The **interactive agent** lets you chat with the banking assistant in real-time as a customer. You type queries, watch the agentic loop execute, and see tool calls, errors, and escalations unfold.

**Model:** `claude-haiku-4-5-20251001` (fast, efficient, perfect for agentic loops)

## Quick Start

```bash
# Set API key
export ANTHROPIC_API_KEY="sk-ant-..."

# Start interactive mode
python interactive_agent.py
```

You'll see:
```
===========================================================================
INTERACTIVE BANKING AGENT — Customer Simulation Mode
===========================================================================

Authenticated as: Alice
Accessible accounts:
  • ACC001 (checking): $5000.00
  • ACC002 (savings): $12000.00

Commands:
  • Type your query and press Enter
  • 'show accounts' — display current account balances
  • 'show history' — show conversation history
  • 'show escalations' — list pending escalations
  • 'show stats' — show session statistics
  • 'verbose' / 'quiet' — toggle iteration logging
  • 'quit' or 'exit' — end session
```

Then just start typing!

## Example Interactions

### 1. Simple Balance Query
```
> What's my balance in ACC001?

[AGENT]
[ITERATION 1]
    Stop reason: tool_use
    [TOOLS] Calling 1 tool(s)
      → get_account_balance
        Input: {"account_id": "ACC001"}
        [OK]

[ITERATION 2]
    Stop reason: end_turn
    [DONE] Agent finished

Your checking account (ACC001) currently has a balance of $5,000.00.
```

### 2. Transfer with Confirmation
```
> Transfer $500 from my savings to my checking

[AGENT]
[ITERATION 1]
    Stop reason: tool_use
    [TOOLS] Calling 1 tool(s)
      → transfer_between_accounts
        Input: {"source_account_id": "ACC002", "destination_account_id": "ACC001", "amount": 500}
        [OK]

[ITERATION 2]
    Stop reason: end_turn
    [DONE] Agent finished

I've successfully transferred $500 from your savings account (ACC002) to your checking account (ACC001). 
Your savings balance is now $11,500.00 and your checking balance is now $5,500.00.
```

### 3. Multi-Concern Query
```
> Show me all my accounts and transfer $300 from savings to checking

[AGENT]
[ITERATION 1]
    Stop reason: tool_use
    [TOOLS] Calling 2 tool(s)
      → get_account_summary
        [OK]
      → transfer_between_accounts
        [OK]

[ITERATION 2]
    Stop reason: end_turn
    [DONE] Agent finished

Here are your accounts:
- ACC001 (Checking): $5,800.00
- ACC002 (Savings): $11,200.00

I've also transferred $300 from your savings to your checking as requested. 
Your new balances are ACC001: $6,100.00 and ACC002: $10,900.00.
```

### 4. Large Transfer (Escalation)
```
> I need to transfer $8000 from savings to checking

[AGENT]
[ITERATION 1]
    Stop reason: tool_use
    [TOOLS] Calling 1 tool(s)
      → transfer_between_accounts
        [ESCALATED] 3F7X2Q9K

[ITERATION 2]
    Stop reason: end_turn
    [DONE] Agent finished

This transfer of $8,000.00 exceeds our automated approval limit of $3,000.00. 
Your request has been flagged for manual review. Reference number: 3F7X2Q9K. 
A bank representative will contact you within 2 business hours to authorize this transaction.

[PENDING] 1 escalation(s) awaiting approval
```

### 5. Error Handling
```
> Transfer $15000 from savings to checking

[AGENT]
[ITERATION 1]
    Stop reason: tool_use
    [TOOLS] Calling 1 tool(s)
      → transfer_between_accounts
        [ERROR] INSUFFICIENT_FUNDS

[ITERATION 2]
    Stop reason: end_turn
    [DONE] Agent finished

I'm unable to transfer $15,000 because your savings account only has $10,900.00 available. 
Would you like to transfer a smaller amount instead?
```

## Commands

| Command | Purpose | Example |
|---------|---------|---------|
| Any query | Send to agent | `Transfer $500 to Bob` |
| `show accounts` | View current balances | Shows all accessible accounts |
| `show history` | View conversation | Shows all your queries & responses |
| `show escalations` | List pending approvals | Shows escalations awaiting review |
| `show stats` | Session statistics | Turns, tool calls, escalations, errors |
| `verbose` | Show loop iterations | Detailed output for learning |
| `quiet` | Hide loop iterations | Cleaner, simpler output |
| `help` | Show command list | Lists all available commands |
| `quit` or `exit` | End session | Exits with final stats |

## Verbose Mode (Default)

When `verbose` is ON, you see each iteration of the agentic loop:

```
[ITERATION 1]
    Stop reason: tool_use
    [TOOLS] Calling 1 tool(s)
      → tool_name
        Input: {...}
        [OK] or [ERROR] or [ESCALATED]

[ITERATION 2]
    Stop reason: end_turn
    [DONE]
```

This shows:
- **Iteration number:** How many times the loop ran
- **Stop reason:** Why the model stopped (tool_use or end_turn)
- **Tool calls:** Which tools were called and with what inputs
- **Outcomes:** Success, error, or escalation

## Quiet Mode

When `quiet` is ON:

```
[AGENT]
I've transferred $500 from savings to checking. Your new balance is $5,500.00.
```

Much cleaner — just the response, no loop details. Toggle with `quiet` command.

## Real-Time Simulation Features

### 1. Account State Changes
Each transaction modifies account balances in real-time:
```
> show accounts
[ACCOUNT BALANCES]
  ACC001 (checking  ): $    5000.00
  ACC002 (savings   ): $   12000.00
  Total               : $   17000.00

> Transfer $500 from ACC002 to ACC001

> show accounts
[ACCOUNT BALANCES]
  ACC001 (checking  ): $    5500.00
  ACC002 (savings   ): $   11500.00
  Total               : $   17000.00
```

### 2. Escalation Tracking
Large transfers stay pending until approved:
```
> Transfer $8000 from savings to checking
[Reference: 3F7X2Q9K]

> show escalations
[ESCALATIONS] 1 pending
  • 3F7X2Q9K: $8000 (awaiting approval)
```

### 3. Transaction Log
All transactions are recorded:
```
TRANSACTION_LOG = [
  {"type": "internal_transfer", "from": "ACC002", "to": "ACC001", "amount": 500, ...},
  {"type": "external_payment", "to": "Bob", "amount": 200, ...},
  ...
]
```

### 4. Conversation History
The agent remembers everything you've said:
```
> show history
[CONVERSATION HISTORY]
  1. [USER] What's my balance in ACC001?
  2. [ASSISTANT] Your checking account (ACC001) currently has...
  3. [USER] Transfer $500 from my savings to my checking
  4. [ASSISTANT] I've successfully transferred...
```

### 5. Session Statistics
Track what happened during your session:
```
> show stats
[SESSION STATISTICS]
  Turns: 5
  Tool calls: 7
  Escalations: 1
  Errors: 1
  Transactions logged: 3
```

## Model Choice: Haiku

This interactive agent uses **`claude-haiku-4-5-20251001`** (not Opus). Why?

| Aspect | Haiku | Opus |
|--------|-------|------|
| Speed | ⚡ Very fast | 🐢 Slower |
| Cost | 💰 Cheap | 💸 Expensive |
| Agentic loops | ✓ Great | ✓ Excellent |
| Tool use | ✓ Excellent | ✓ Best |
| Reasoning | ✓ Good | ✓ Better |

For **agentic systems**, Haiku is the sweet spot — fast enough for interactive loops, capable enough for real work.

## Learning Scenarios

Try these scenarios to understand the agent:

### Scenario 1: Tool Selection
```
> What's my savings balance?
```
Agent chooses `get_account_balance` (single account) instead of `get_account_summary` (all accounts).

### Scenario 2: Multi-Round Loop
```
> Show me my balances and transfer $400 from savings to checking and then tell me my new total
```
Agent makes multiple tool calls, processes results, and synthesizes a final answer.

### Scenario 3: Error Recovery
```
> Transfer $50000 from savings to checking
```
Agent catches the error (insufficient funds) and explains it naturally.

### Scenario 4: Escalation
```
> Transfer $5000 from savings to checking
```
Agent blocks it, gives you a reference number, explains next steps.

### Scenario 5: Complex Request
```
> Check my balance, then pay Bob $200 for dinner, then show me my accounts again, and tell me if I can afford a $1000 transfer
```
Agent decomposes into multiple concerns, executes all, synthesizes one coherent response.

## Tips for Exploration

1. **Start simple:** "What's my balance?" → move to complex multi-concern queries
2. **Watch verbose mode** on the first few queries to see how the loop works
3. **Test errors:** Try impossible transfers, invalid accounts, etc.
4. **Trigger escalations:** Use amounts > $3000
5. **Check state:** Use `show accounts` and `show history` frequently
6. **Read error messages:** They explain what went wrong and why

## Common Patterns

**Pattern 1: Confirmation-style requests**
```
> I want to transfer $500 from savings to checking
```
Agent will ask for confirmation or directly execute depending on clarity.

**Pattern 2: Multi-part requests**
```
> First, show me my accounts. Second, transfer $300. Third, confirm the new balance.
```
Agent breaks into multiple tool calls across multiple iterations.

**Pattern 3: Hypotheticals**
```
> If I transfer $1000, will I still have enough for a $2000 transfer next week?
```
Agent can reason about the numbers and your intentions.

## Debugging the Agent

If something seems wrong:

1. **Enable verbose mode:** `verbose` → see loop iterations
2. **Check account state:** `show accounts` → verify balances are as expected
3. **Review history:** `show history` → see what you asked and what it said
4. **Check escalations:** `show escalations` → see if requests are blocked
5. **View stats:** `show stats` → see tool call counts and errors

## Exit & Save State

```
> quit

[SESSION ENDED]
[SESSION STATISTICS]
  Turns: 12
  Tool calls: 18
  Escalations: 2
  Errors: 1
  Transactions logged: 8

Goodbye!
```

At exit, a summary is printed. The conversation history and transaction log are stored in the Python session — they'll be lost on next run (add database persistence for real systems).

---

**Enjoy exploring the agent!** Type `help` anytime for a command list.
