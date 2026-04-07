"""
Interactive Banking Agent — Real-time Customer Simulation

This module provides a REPL (Read-Eval-Print Loop) where you can:
1. Act as a customer sending ad-hoc queries to the banking agent
2. See real-time tool calls, errors, and escalations
3. Watch the agentic loop unfold iteration by iteration
4. Interact with a Haiku model for faster, cheaper inference

Usage:
    python interactive_agent.py

Then type your queries at the prompt:
    > What's my balance in ACC001?
    > Transfer $500 from my savings to checking
    > Pay Bob $200 from my checking account
    > quit (or exit) to exit

Features:
- Real-time tool execution logging
- Escalation tracking
- Conversation history
- Model: claude-haiku-4-5-20251001 (fast, efficient)
"""

import json
import sys
from datetime import datetime
from tools import (
    TOOL_DEFINITIONS, ACCOUNTS, TRANSACTION_LOG, AUTHENTICATED_ACCOUNTS,
    handle_get_account_balance, handle_get_account_summary,
    handle_transfer_between_accounts, handle_initiate_external_payment
)
from escalation import check_escalation_threshold, PENDING_ESCALATIONS, list_pending_escalations

try:
    import anthropic
    client = anthropic.Anthropic()
except ImportError:
    print("[ERROR] anthropic package not installed. Run: pip install anthropic")
    sys.exit(1)

AUTHENTICATED_USER = "Alice"

SYSTEM_PROMPT = """
You are a helpful banking assistant for {user}.

You have access to tools for account inquiries and fund transfers.

When using tools:
1. Always confirm the details of a transaction BEFORE executing it
2. Ask the user for confirmation if the request is ambiguous
3. If a tool returns an error, explain it clearly in plain language
4. Never show raw JSON to the user
5. For multi-concern requests, handle all concerns and provide a unified response

Be friendly, clear, professional, and concise.
Respond in 2-3 sentences unless more detail is needed.
""".format(user=AUTHENTICATED_USER)

# Conversation history (grows with each turn)
CONVERSATION_HISTORY = []

# Statistics
STATS = {
    "turns": 0,
    "tool_calls": 0,
    "escalations": 0,
    "errors": 0,
}


def dispatch_tool(tool_name: str, tool_input: dict) -> str:
    """Routes a tool call to the correct handler."""
    handlers = {
        "get_account_balance": handle_get_account_balance,
        "get_account_summary": handle_get_account_summary,
        "transfer_between_accounts": handle_transfer_between_accounts,
        "initiate_external_payment": handle_initiate_external_payment,
    }

    handler = handlers.get(tool_name)
    if handler is None:
        return json.dumps({"error": f"Unknown tool: {tool_name}"})

    return handler(tool_input)


def dispatch_tool_with_retry(tool_name: str, tool_input: dict) -> str:
    """Executes tool with retry logic for transient errors."""
    import time

    MAX_RETRIES = 2

    for attempt in range(MAX_RETRIES + 1):
        result_str = dispatch_tool(tool_name, tool_input)

        try:
            result = json.loads(result_str)
        except json.JSONDecodeError:
            return result_str

        if (result.get("status") == "error" and
            result.get("isRetryable") and
            attempt < MAX_RETRIES):
            print(f"      [RETRY] Transient error, retrying... (attempt {attempt + 1}/{MAX_RETRIES})")
            time.sleep(1)
            continue

        return result_str

    return result_str


def run_agent_turn(user_message: str, show_iterations: bool = True) -> str:
    """
    Runs one complete agent turn with a user message.

    Args:
        user_message: The customer's query
        show_iterations: If True, print each loop iteration

    Returns:
        Final response from the agent
    """
    # Add user message to conversation
    CONVERSATION_HISTORY.append({"role": "user", "content": user_message})

    messages = CONVERSATION_HISTORY.copy()
    iteration = 0

    while True:
        iteration += 1

        if show_iterations:
            print(f"\n  [ITERATION {iteration}]")

        # ====================================================================
        # Step 1: Call Claude (using HAIKU model)
        # ====================================================================
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",  # Using Haiku for speed & cost
            max_tokens=2048,
            system=SYSTEM_PROMPT,
            tools=TOOL_DEFINITIONS,
            messages=messages
        )

        if show_iterations:
            print(f"    Stop reason: {response.stop_reason}")

        # ====================================================================
        # Step 2: Check stop reason
        # ====================================================================

        if response.stop_reason == "end_turn":
            # Agent is done
            final_text = extract_text(response)

            # Add assistant response to history
            CONVERSATION_HISTORY.append({"role": "assistant", "content": response.content})

            if show_iterations:
                print(f"    [DONE] Agent finished")

            return final_text

        elif response.stop_reason == "tool_use":
            # Agent wants to call tools
            messages.append({"role": "assistant", "content": response.content})

            tool_count = sum(1 for block in response.content if block.type == "tool_use")
            if show_iterations:
                print(f"    [TOOLS] Calling {tool_count} tool(s)")

            # ================================================================
            # Step 3: Execute tools (with escalation check + retry)
            # ================================================================
            tool_results = []

            for block in response.content:
                if block.type == "tool_use":
                    STATS["tool_calls"] += 1

                    if show_iterations:
                        print(f"      → {block.name}")
                        if block.input:
                            print(f"        Input: {json.dumps(block.input, indent=10)}")

                    # Check escalation BEFORE executing
                    escalation = check_escalation_threshold(block.name, block.input)

                    if escalation is not None:
                        STATS["escalations"] += 1
                        if show_iterations:
                            print(f"        [ESCALATED] {escalation.get('escalation_id')}")
                        result = json.dumps(escalation)
                    else:
                        # Execute with retry
                        result = dispatch_tool_with_retry(block.name, block.input)
                        result_obj = json.loads(result)

                        if show_iterations:
                            if result_obj.get("status") == "error":
                                STATS["errors"] += 1
                                print(f"        [ERROR] {result_obj.get('code')}")
                            else:
                                print(f"        [OK]")

                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result
                    })

            # Add tool results to messages
            messages.append({"role": "user", "content": tool_results})

            # Loop again

        else:
            return f"[ERROR] Unexpected stop reason: {response.stop_reason}"


def extract_text(response) -> str:
    """Extracts text blocks from response."""
    parts = []
    for block in response.content:
        if hasattr(block, "text"):
            parts.append(block.text)
    return "\n".join(parts)


def print_header():
    """Prints welcome header."""
    print("\n" + "=" * 75)
    print("INTERACTIVE BANKING AGENT — Customer Simulation Mode")
    print("=" * 75)
    print(f"\nAuthenticated as: {AUTHENTICATED_USER}")
    print(f"Accessible accounts:")
    for acc_id in AUTHENTICATED_ACCOUNTS:
        acc = ACCOUNTS[acc_id]
        print(f"  • {acc_id} ({acc['type']}): ${acc['balance']:.2f}")
    print(f"\nModel: claude-haiku-4-5-20251001 (fast, efficient)")
    print(f"\nCommands:")
    print(f"  • Type your query and press Enter")
    print(f"  • 'show accounts' — display current account balances")
    print(f"  • 'show history' — show conversation history")
    print(f"  • 'show escalations' — list pending escalations")
    print(f"  • 'show stats' — show session statistics")
    print(f"  • 'verbose' / 'quiet' — toggle iteration logging")
    print(f"  • 'quit' or 'exit' — end session")
    print("\n" + "=" * 75)


def print_accounts():
    """Prints current account balances."""
    print("\n[ACCOUNT BALANCES]")
    total = 0
    for acc_id in AUTHENTICATED_ACCOUNTS:
        acc = ACCOUNTS[acc_id]
        print(f"  {acc_id} ({acc['type']:10s}): ${acc['balance']:10.2f}")
        total += acc['balance']
    print(f"  {'Total':20s}: ${total:10.2f}")


def print_history():
    """Prints conversation history."""
    print("\n[CONVERSATION HISTORY]")
    if not CONVERSATION_HISTORY:
        print("  (empty)")
        return

    for i, msg in enumerate(CONVERSATION_HISTORY, 1):
        role = msg["role"].upper()
        content = msg["content"]

        if isinstance(content, str):
            preview = content[:100]
            if len(content) > 100:
                preview += "..."
            print(f"  {i}. [{role}] {preview}")
        elif isinstance(content, list):
            tool_count = sum(1 for c in content if isinstance(c, dict) and c.get("type") == "tool_result")
            print(f"  {i}. [{role}] {len(content)} tool result(s)")


def print_escalations():
    """Prints pending escalations."""
    pending = list_pending_escalations()
    if not pending:
        print("\n[ESCALATIONS] None pending")
        return

    print(f"\n[ESCALATIONS] {len(pending)} pending")
    for esc in pending:
        esc_id = esc.get("id")
        amount = esc.get("tool_input", {}).get("amount", "?")
        print(f"  • {esc_id}: ${amount} (awaiting approval)")


def print_stats():
    """Prints session statistics."""
    print("\n[SESSION STATISTICS]")
    print(f"  Turns: {STATS['turns']}")
    print(f"  Tool calls: {STATS['tool_calls']}")
    print(f"  Escalations: {STATS['escalations']}")
    print(f"  Errors: {STATS['errors']}")
    print(f"  Transactions logged: {len(TRANSACTION_LOG)}")


def main_loop():
    """Main REPL loop."""
    print_header()

    verbose = True  # Show iterations by default

    while True:
        try:
            # Get user input
            query = input("\n> ").strip()

            if not query:
                continue

            # Handle commands
            if query.lower() in ("quit", "exit"):
                print("\n[SESSION ENDED]")
                print_stats()
                print("\nGoodbye!")
                break

            elif query.lower() == "show accounts":
                print_accounts()
                continue

            elif query.lower() == "show history":
                print_history()
                continue

            elif query.lower() == "show escalations":
                print_escalations()
                continue

            elif query.lower() == "show stats":
                print_stats()
                continue

            elif query.lower() == "verbose":
                verbose = True
                print("[VERBOSE MODE ON] — showing loop iterations")
                continue

            elif query.lower() == "quiet":
                verbose = False
                print("[QUIET MODE ON] — suppressing iteration details")
                continue

            elif query.lower().startswith("help"):
                print("\nCommands:")
                print("  show accounts — display balances")
                print("  show history — conversation so far")
                print("  show escalations — pending approvals")
                print("  show stats — session statistics")
                print("  verbose / quiet — toggle loop logging")
                print("  quit / exit — end session")
                continue

            # Process agent turn
            STATS["turns"] += 1

            print(f"\n[AGENT]")
            response = run_agent_turn(query, show_iterations=verbose)
            print(f"\n{response}")

            # Show escalation status if any
            pending = list_pending_escalations()
            if pending:
                print(f"\n[PENDING] {len(pending)} escalation(s) awaiting approval")

        except KeyboardInterrupt:
            print("\n\n[INTERRUPTED] Session ended")
            print_stats()
            break

        except Exception as e:
            print(f"\n[ERROR] {type(e).__name__}: {e}")
            print("Try again or type 'quit' to exit")


if __name__ == "__main__":
    try:
        main_loop()
    except Exception as e:
        print(f"\n[FATAL] {e}")
        sys.exit(1)
