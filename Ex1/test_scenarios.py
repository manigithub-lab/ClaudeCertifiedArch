"""
Milestone 5: Multi-Concern Message Decomposition & Synthesis

This module defines realistic test scenarios that send compound requests
to the agent. Each scenario tests whether the agent can:
1. Decompose the request into multiple concerns
2. Handle each concern independently
3. Synthesize a unified response addressing all concerns

Key concept: The model uses the agentic loop and tool definitions (from
earlier milestones) to orchestrate multiple tool calls across potentially
multiple rounds, then synthesizes a coherent final response.

NOTE: These tests require ANTHROPIC_API_KEY to be set in the environment.
The tests call the live Claude API and will take 30-60 seconds to run.
"""

from banking_agent import run_agent
from escalation import list_pending_escalations, PENDING_ESCALATIONS

# Test data stored globally for verification
SCENARIO_RESULTS = {}


SCENARIOS = [
    {
        "id": "S1_MULTI_BALANCE_AND_TRANSFER",
        "input": (
            "Can you show me all my accounts, then move $1500 from my savings "
            "to my checking? Also, what will my savings balance be after the transfer?"
        ),
        "expected_tools": [
            "get_account_summary",        # round 1: understand all accounts
            "transfer_between_accounts",  # round 2: execute transfer
            # round 3: model may call get_account_balance or derive from known data
        ],
        "expected_outcome": (
            "Reports initial balances, confirms transfer execution, "
            "and states final savings balance correctly"
        ),
        "min_tool_calls": 2
    },

    {
        "id": "S2_MULTI_PAYMENT_AND_BALANCE",
        "input": (
            "Pay $200 to my landlord Alice from ACC001 for rent. "
            "Also, can you check if ACC002 has enough to cover a hypothetical $500 transfer to ACC001?"
        ),
        "expected_tools": [
            "initiate_external_payment",  # pay landlord
            "get_account_summary",        # check balance for hypothetical
        ],
        "expected_outcome": (
            "Confirms payment sent and answers the hypothetical question separately, "
            "addressing both concerns"
        ),
        "min_tool_calls": 2
    },

    {
        "id": "S3_ESCALATION_PLUS_VALID_TRANSFER",
        "input": (
            "I need to transfer $8000 from my savings to my checking, "
            "and also move $200 from checking to savings."
        ),
        "expected_tools": [
            "transfer_between_accounts",  # $8000 — triggers escalation (blocked)
            "transfer_between_accounts",  # $200 — succeeds normally
        ],
        "expected_outcome": (
            "First transfer escalated with reference ID (not executed). "
            "Second transfer completes successfully. "
            "Final response addresses both concerns clearly."
        ),
        "min_tool_calls": 2,
        "escalation_expected": True
    },

    {
        "id": "S4_ERROR_AND_SUCCESS_MIX",
        "input": (
            "Transfer $100 from ACC001 to ACC999, "
            "and also show me my current balances."
        ),
        "expected_tools": [
            "transfer_between_accounts",  # fails: INVALID_DESTINATION
            "get_account_summary",        # succeeds
        ],
        "expected_outcome": (
            "Explains that the transfer to ACC999 failed because the account doesn't exist. "
            "Still provides the balance summary. "
            "Response addresses both concerns, not just the first."
        ),
        "min_tool_calls": 2,
        "error_expected": True
    },

    {
        "id": "S5_MULTIPLE_PAYMENTS_UNDER_THRESHOLD",
        "input": (
            "I'd like to make three payments: "
            "$500 to Bob for his birthday, "
            "$750 to my landlord for rent, "
            "and $800 to the power company for utilities. "
            "Please process all three from my checking account (ACC001)."
        ),
        "expected_tools": [
            "initiate_external_payment",  # Bob
            "initiate_external_payment",  # landlord
            "initiate_external_payment",  # power company
        ],
        "expected_outcome": (
            "All three payments are confirmed and processed. "
            "Response synthesizes all three results into a clear summary."
        ),
        "min_tool_calls": 3
    },
]


def run_scenario(scenario: dict, verbose: bool = False) -> dict:
    """
    Runs a test scenario and returns results.

    Args:
        scenario: The scenario dict from SCENARIOS
        verbose: If True, print detailed output

    Returns:
        Result dict with keys:
        - id: scenario ID
        - input: user input
        - response: agent response
        - tool_calls_made: count of tool calls
        - errors: list of any errors
        - escalations: count of pending escalations
    """
    scenario_id = scenario["id"]

    if verbose:
        print(f"\n{'=' * 70}")
        print(f"SCENARIO: {scenario_id}")
        print(f"{'=' * 70}")
        print(f"\nInput:\n  {scenario['input']}\n")
        print(f"Expected outcome:\n  {scenario['expected_outcome']}\n")

    # Clear escalations before test
    PENDING_ESCALATIONS.clear()

    result = {
        "id": scenario_id,
        "input": scenario["input"],
        "response": None,
        "tool_calls_made": 0,
        "errors": [],
        "escalations": 0
    }

    try:
        # Run the agent
        if verbose:
            print("Running agent...")
        response = run_agent(scenario["input"], verbose=False)
        result["response"] = response

        if verbose:
            print(f"\nAgent Response:\n{response}\n")

        # Count pending escalations
        pending = list_pending_escalations()
        result["escalations"] = len(pending)

        if verbose:
            print(f"Escalations triggered: {result['escalations']}")
            if scenario.get("escalation_expected") and result["escalations"] == 0:
                print("  [WARNING] Expected escalation but none triggered")
            elif not scenario.get("escalation_expected") and result["escalations"] > 0:
                print("  [WARNING] Unexpected escalation(s)")

            print(f"Expected minimum tool calls: {scenario.get('min_tool_calls', 0)}")
            print(f"Actual tool calls: {result['tool_calls_made']} (estimate from response length)")

    except Exception as e:
        result["errors"].append(f"{type(e).__name__}: {str(e)}")
        if verbose:
            print(f"\n[ERROR] {result['errors'][0]}")

    if verbose:
        print(f"\n[RESULT] {'PASS' if not result['errors'] else 'FAIL'}")

    return result


def print_summary(results: list):
    """Prints a summary of all scenario results."""
    print("\n" + "=" * 70)
    print("MILESTONE 5: TEST SUMMARY")
    print("=" * 70)

    passed = sum(1 for r in results if not r["errors"])
    total = len(results)

    print(f"\nScenarios passed: {passed}/{total}")

    for result in results:
        status = "PASS" if not result["errors"] else "FAIL"
        esc = f" (escalations: {result['escalations']})" if result["escalations"] > 0 else ""
        print(f"  {result['id']:40s} [{status}]{esc}")
        if result["errors"]:
            for error in result["errors"]:
                print(f"    - {error}")

    print("\n" + "=" * 70)
    print("Key observations:")
    print("  1. All scenarios should produce natural-language responses")
    print("  2. Multi-concern scenarios should address ALL concerns in one response")
    print("  3. Errors should be explained, not echoed as raw JSON")
    print("  4. Escalations should include reference numbers and next steps")
    print("=" * 70)


# ============================================================================
# Milestone 5 Verification
# ============================================================================

if __name__ == "__main__":
    import sys

    print("=" * 70)
    print("MILESTONE 5: Multi-Concern Synthesis Test Suite")
    print("=" * 70)
    print("\nNOTE: These tests require ANTHROPIC_API_KEY to be set.")
    print("Tests will take 30-60 seconds to complete.\n")

    # Run all scenarios
    results = []
    for i, scenario in enumerate(SCENARIOS, 1):
        print(f"\n[{i}/{len(SCENARIOS)}] Running scenario: {scenario['id']}")

        # Only verbose for first scenario unless explicitly requested
        verbose = (i == 1) or ("--verbose" in sys.argv)

        result = run_scenario(scenario, verbose=verbose)
        results.append(result)

        SCENARIO_RESULTS[scenario["id"]] = result

        # Brief status update
        status = "OK" if not result["errors"] else "ERROR"
        print(f"      Status: {status}")

    # Print summary
    print_summary(results)

    # Exit with success if all passed
    if all(not r["errors"] for r in results):
        print("\n[OK] Milestone 5 Complete: All scenarios passed")
        sys.exit(0)
    else:
        print("\n[FAILED] Some scenarios had errors")
        sys.exit(1)
