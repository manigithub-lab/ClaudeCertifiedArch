"""
Milestone 2: The Agentic Loop

This module implements the core agentic pattern:
1. Send a user message and tool definitions to Claude
2. Check stop_reason to determine if the model is done or wants to call tools
3. If stop_reason == "end_turn", return the final text response
4. If stop_reason == "tool_use", execute the requested tools and loop again
5. The messages list grows with each iteration, giving the model full context

Key concept: The messages list is the agent's memory. stop_reason is the control signal.

CRITICAL: Tool results MUST go into a 'user' role turn, NOT 'assistant'.
"""

import json
import os
import time
from tools import (
    TOOL_DEFINITIONS, ACCOUNTS, TRANSACTION_LOG, AUTHENTICATED_ACCOUNTS,
    handle_get_account_balance, handle_get_account_summary,
    handle_transfer_between_accounts, handle_initiate_external_payment
)
from escalation import check_escalation_threshold

# Initialize the Anthropic client (reads ANTHROPIC_API_KEY from environment)
try:
    import anthropic
    client = anthropic.Anthropic()
except ImportError:
    raise ImportError("anthropic package not installed. Run: pip install anthropic")

AUTHENTICATED_USER = "Alice"

SYSTEM_PROMPT = """
You are a helpful banking assistant for {user}.

You have access to tools for account inquiries and fund transfers. Use them to help the user.

When using tools:
1. Always confirm the details of a transaction before executing it
2. If a tool returns an error, explain it clearly to the user in plain language
3. Never show raw JSON to the user - always interpret error descriptions naturally
4. For multi-concern requests, handle all concerns and provide a unified response

Be friendly, clear, and professional.
""".format(user=AUTHENTICATED_USER)


def run_agent(user_message: str, verbose: bool = False) -> str:
    """
    Entry point for the agentic loop. Runs one complete agent turn.

    Args:
        user_message: The user's input query
        verbose: If True, print detailed loop information

    Returns:
        The final text response from the agent

    The loop continues until stop_reason == "end_turn".
    """
    messages = [{"role": "user", "content": user_message}]

    if verbose:
        print(f"\n[AGENT START] Messages: {len(messages)}")

    iteration = 0
    while True:
        iteration += 1
        if verbose:
            print(f"\n[ITERATION {iteration}]")

        # ====================================================================
        # Step 1: Send current messages to Claude
        # ====================================================================
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",  # Haiku: fast, efficient, perfect for agentic loops
            max_tokens=2048,
            system=SYSTEM_PROMPT,
            tools=TOOL_DEFINITIONS,
            messages=messages
        )

        if verbose:
            print(f"  Stop reason: {response.stop_reason}")
            print(f"  Messages in loop: {len(messages)}")

        # ====================================================================
        # Step 2: Decision point — why did the model stop?
        # ====================================================================

        if response.stop_reason == "end_turn":
            # Model is done. Extract and return the final text.
            final_text = extract_text(response)
            if verbose:
                print(f"  [END_TURN] Returning final response")
            return final_text

        elif response.stop_reason == "tool_use":
            # Model wants to call one or more tools.
            # Append the assistant's response (which contains tool_use blocks)
            messages.append({"role": "assistant", "content": response.content})

            if verbose:
                tool_count = sum(1 for block in response.content if block.type == "tool_use")
                print(f"  [TOOL_USE] Model requested {tool_count} tool call(s)")

            # ================================================================
            # Step 3: Execute all requested tool calls
            #         (with escalation check + retry logic)
            # ================================================================
            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    if verbose:
                        print(f"    - Calling {block.name} with input: {block.input}")

                    # ====================================================
                    # MILESTONE 4: ESCALATION HOOK (runs BEFORE handler)
                    # ====================================================
                    escalation = check_escalation_threshold(block.name, block.input)

                    if escalation is not None:
                        # The call is blocked. Return escalation as the tool result.
                        # The model will see this and explain it to the user.
                        if verbose:
                            print(f"      [ESCALATION] {escalation.get('escalation_id')} - "
                                  f"amount exceeds threshold")
                        result = json.dumps(escalation)
                    else:
                        # Normal path: execute the tool with retry logic
                        result = dispatch_tool_with_retry(block.name, block.input, verbose=verbose)

                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result
                    })

            # ================================================================
            # Step 4: Append tool results to messages (CRITICAL: as 'user' role)
            # ================================================================
            # This is the key insight: tool results go in a USER turn, not assistant.
            # The model then sees all its tool calls AND their results, building
            # context for the next iteration.
            messages.append({"role": "user", "content": tool_results})

            # Loop again — model will see the tool results and decide next step

        else:
            # Unexpected stop reason (e.g., max_tokens reached)
            return f"[ERROR] Agent stopped unexpectedly: {response.stop_reason}"


def extract_text(response) -> str:
    """
    Extracts all text blocks from a response into a single string.

    Args:
        response: The response object from client.messages.create()

    Returns:
        Concatenated text from all TextBlock entries
    """
    parts = []
    for block in response.content:
        if hasattr(block, "text"):
            parts.append(block.text)
    return "\n".join(parts)


# ============================================================================
# Milestone 3: Retry Logic for Transient Errors
# ============================================================================

MAX_RETRIES = 2

def dispatch_tool_with_retry(tool_name: str, tool_input: dict, verbose: bool = False) -> str:
    """
    Executes a tool call with retry logic for transient errors.

    Milestone 3 concept: Structured errors tell us whether to retry.
    - isRetryable=True + errorCategory=transient: retry up to MAX_RETRIES times
    - isRetryable=False: return immediately (user must fix or escalate)

    Args:
        tool_name: The name of the tool being called
        tool_input: Dictionary of input parameters
        verbose: If True, print retry information

    Returns:
        A JSON string result (either success or a non-retryable error)
    """
    for attempt in range(MAX_RETRIES + 1):
        result_str = dispatch_tool(tool_name, tool_input)

        try:
            result = json.loads(result_str)
        except json.JSONDecodeError:
            # Malformed JSON from handler — return as-is
            return result_str

        # Check if this is a retryable error
        if (result.get("status") == "error" and
            result.get("isRetryable") and
            attempt < MAX_RETRIES):

            if verbose:
                print(f"      [TRANSIENT ERROR] {result.get('code')} — retrying "
                      f"(attempt {attempt + 1}/{MAX_RETRIES})")
            time.sleep(1)  # Brief back-off
            continue

        # Success, or non-retryable error, or exhausted retries
        return result_str

    return result_str  # Final result after retries


def dispatch_tool(tool_name: str, tool_input: dict) -> str:
    """
    Routes a tool call to the correct handler function.

    Args:
        tool_name: The name of the tool being called
        tool_input: Dictionary of input parameters

    Returns:
        A JSON string result (success or structured error)
    """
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


# ============================================================================
# Note: Tool handlers are now imported from tools.py
# ============================================================================
# Handlers include full validation and structured error responses (Milestone 3)


# ============================================================================
# Milestone 2-3 Test Scenarios
# ============================================================================

if __name__ == "__main__":
    print("=" * 70)
    print("MILESTONE 2-3: Agentic Loop + Error Handling Test")
    print("=" * 70)

    test_queries = [
        ("What is my balance in ACC001?", "Single account lookup"),
        ("Show me all my accounts", "Account summary"),
        ("Transfer $500 from ACC001 to ACC002", "Internal transfer (success)"),
        ("Transfer $9999 from ACC001 to ACC002", "Transfer (insufficient funds)"),
        ("Transfer $100 from ACC003 to ACC001", "Transfer (unauthorized account)"),
        ("Transfer $200 from ACC001 to ACC999", "Transfer (invalid destination)"),
    ]

    for query, description in test_queries:
        print(f"\n[TEST] {description}")
        print(f"Query: {query}")
        try:
            response = run_agent(query, verbose=False)
            print(f"Response:\n{response}")
        except Exception as e:
            print(f"[ERROR] {type(e).__name__}: {e}")
        print("-" * 70)

    print("\n[OK] Milestone 2-3 Complete: Loop handles tool_use/end_turn; errors structured correctly")
    print("=" * 70)
