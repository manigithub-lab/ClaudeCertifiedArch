# Quick Start — Exercise 1

## 1. Install & Setup (1 min)
```bash
cd "c:/MyFiles/Other Solution Lineups POC/ClaudePractice/Ex1"
pip install anthropic
export ANTHROPIC_API_KEY="sk-ant-your-api-key"
```

## 2. Run Each Milestone

### M1: Tool Definitions ✓ (no API key needed)
```bash
python tools.py
```
Shows 4 tool definitions with clear, differentiating descriptions.

### M2: Agentic Loop (needs API key)
```bash
python banking_agent.py
```
Agent queries tools, loop checks `stop_reason`, returns final answer.

### M3: Error Handling (needs API key)
Same as M2 — now with structured error responses & retry logic.

### M4: Escalation Hook ✓ (no API key needed)
```bash
python escalation.py
```
Large transfers ($>3000) trigger escalation; smaller ones proceed.

### M5: Multi-Concern Test Suite (needs API key)
```bash
python test_scenarios.py
```
Runs 5 complex scenarios. Verifies agent handles multiple concerns end-to-end.
**Takes ~60 seconds.**

## 3. Test Manually (needs API key)
```python
# In Python shell
from banking_agent import run_agent

# Success
run_agent("Transfer $500 from ACC001 to ACC002")

# Error (insufficient funds)
run_agent("Transfer $9999 from ACC001 to ACC002")

# Escalation
run_agent("Transfer $8000 from ACC002 to ACC001")

# Multi-concern
run_agent("Show me all my accounts and transfer $300 from savings to checking")
```

## File Overview

| File | Lines | Purpose |
|------|-------|---------|
| `tools.py` | ~250 | 4 tool definitions + error helpers + real handlers |
| `banking_agent.py` | ~250 | Agentic loop + retry logic + escalation integration |
| `escalation.py` | ~200 | Pre-execution hook + escalation workflow |
| `test_scenarios.py` | ~300 | 5 multi-concern test scenarios |
| `README.md` | ~400 | Full learning guide |

**Total: ~1400 lines of well-commented learning code**

## Key Files to Review

1. **Start here:** `README.md` (concepts overview)
2. **Understand the loop:** `banking_agent.py` lines 45-95 (the while True loop)
3. **See tool contracts:** `tools.py` lines 20-150 (TOOL_DEFINITIONS)
4. **Grasp error handling:** `tools.py` lines 200-250 (structured errors)
5. **Study escalation:** `escalation.py` lines 20-60 (check_escalation_threshold)
6. **Run comprehensive tests:** `test_scenarios.py`

## Verify Everything Works

```bash
# Test M1
python tools.py

# Test M4
python escalation.py

# Test M2-3-5 (needs API key)
# Set API key first, then:
python test_scenarios.py --verbose  # verbose output for first scenario
```

## Common Issues

**"Could not resolve authentication"**
→ Set `export ANTHROPIC_API_KEY="sk-ant-..."`

**Tool returns raw JSON instead of natural text**
→ System prompt issue; see banking_agent.py line ~31

**Escalation doesn't trigger on large transfers**
→ Hook integration; see banking_agent.py line ~80

**Tests fail with API errors**
→ Check API key is valid; ensure no $ balance used up

## Next: Exercises 2-4

This folder structure repeats for Ex2/, Ex3/, Ex4/ with different domains:
- Ex2: Maybe an IT helpdesk ticketing system
- Ex3: Maybe an e-commerce order system
- Ex4: Maybe a document/compliance system

Each follows the same 5-milestone pattern but teaches new tool design challenges.

---

**Good luck!** Read README.md for the full learning context.
