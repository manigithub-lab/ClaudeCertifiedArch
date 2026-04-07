"""
Milestone 4: Escalation Hook and Business Rule Enforcement

This module implements a programmatic hook that intercepts tool calls BEFORE
execution to enforce a business rule: blocking financial operations above
a threshold amount.

Key concept: The orchestrator (your Python code) has authority to intercept
and redirect tool calls. The model has no control over this. This is how you
enforce hard business constraints that cannot be trusted to the model alone.

In this example:
- Transfer/payment amounts above $3000 trigger an escalation workflow
- The tool call is blocked; an escalation ID is generated
- The model sees this as a tool result and explains it to the user
- In a real system, a bank officer would review and approve the escalation
"""

import json
import uuid

ESCALATION_THRESHOLD = 3000.00  # dollars

# In-memory store for pending escalations
# In production, this would be a database with persistence
PENDING_ESCALATIONS = {}


def check_escalation_threshold(tool_name: str, tool_input: dict) -> dict | None:
    """
    Pre-execution hook that checks if a tool call should be escalated.

    This function inspects a tool call BEFORE the actual handler runs.
    If the call violates the business rule, it returns an escalation dict
    that will be sent to the model as a tool result. The actual handler
    is never called.

    Args:
        tool_name: The name of the tool being called
        tool_input: Dictionary of input parameters

    Returns:
        - None if the call can proceed normally (handler will run)
        - dict with escalation details if the call should be blocked

    Milestone 4 reinforcement: This is the orchestrator enforcing constraints.
    The model cannot override this.
    """

    # Only financial tools are subject to escalation
    financial_tools = {"transfer_between_accounts", "initiate_external_payment"}

    if tool_name not in financial_tools:
        return None  # Not a financial operation, no check needed

    amount = tool_input.get("amount", 0)

    # Check threshold
    if amount <= ESCALATION_THRESHOLD:
        return None  # Under threshold, proceed normally

    # ====================================================================
    # ESCALATION TRIGGERED
    # ====================================================================
    # Generate a unique escalation ID and store the original request
    escalation_id = str(uuid.uuid4())[:8].upper()

    PENDING_ESCALATIONS[escalation_id] = {
        "tool_name": tool_name,
        "tool_input": tool_input,
        "status": "pending_approval",
        "timestamp": __import__("datetime").datetime.now().isoformat()
    }

    # Return escalation response (this becomes the tool result the model sees)
    return {
        "status": "escalated",
        "escalation_id": escalation_id,
        "reason": "AMOUNT_EXCEEDS_THRESHOLD",
        "description": (
            f"This transaction of ${amount:,.2f} exceeds the automated approval limit "
            f"of ${ESCALATION_THRESHOLD:,.2f}. Your request has been flagged for review. "
            f"Reference number: {escalation_id}. A bank representative will contact you "
            f"within 2 business hours to authorize this transaction. You may also call "
            f"1-800-BANK-NOW with this reference number."
        ),
        "threshold": ESCALATION_THRESHOLD,
        "requested_amount": amount,
        "next_steps": "Awaiting manual approval from a bank representative"
    }


def approve_escalation(escalation_id: str) -> dict:
    """
    Simulates a bank officer approving a pending escalation.

    In a real system, this would be triggered by:
    - A manual review workflow
    - An external approval service
    - A compliance system

    For testing purposes, this can be called directly.

    Args:
        escalation_id: The escalation ID to approve

    Returns:
        Approval confirmation dict
    """
    if escalation_id not in PENDING_ESCALATIONS:
        return {
            "status": "error",
            "message": f"No escalation found for ID {escalation_id}"
        }

    escalation = PENDING_ESCALATIONS[escalation_id]

    if escalation["status"] != "pending_approval":
        return {
            "status": "error",
            "message": f"Escalation {escalation_id} is already {escalation['status']}"
        }

    # Mark as approved
    PENDING_ESCALATIONS[escalation_id]["status"] = "approved"

    return {
        "status": "approved",
        "escalation_id": escalation_id,
        "tool_name": escalation["tool_name"],
        "amount": escalation["tool_input"].get("amount"),
        "message": "Escalation approved. The original transaction may now proceed."
    }


def deny_escalation(escalation_id: str, reason: str = "User requested cancellation") -> dict:
    """
    Denies a pending escalation.

    Args:
        escalation_id: The escalation ID to deny
        reason: Reason for denial

    Returns:
        Denial confirmation dict
    """
    if escalation_id not in PENDING_ESCALATIONS:
        return {
            "status": "error",
            "message": f"No escalation found for ID {escalation_id}"
        }

    escalation = PENDING_ESCALATIONS[escalation_id]

    if escalation["status"] != "pending_approval":
        return {
            "status": "error",
            "message": f"Escalation {escalation_id} is already {escalation['status']}"
        }

    # Mark as denied
    PENDING_ESCALATIONS[escalation_id]["status"] = "denied"
    PENDING_ESCALATIONS[escalation_id]["denial_reason"] = reason

    return {
        "status": "denied",
        "escalation_id": escalation_id,
        "reason": reason,
        "message": "Escalation denied. The transaction will not proceed."
    }


def list_pending_escalations() -> list:
    """
    Returns all escalations currently pending approval.

    Returns:
        List of escalation dicts
    """
    return [
        {"id": esc_id, **esc_data}
        for esc_id, esc_data in PENDING_ESCALATIONS.items()
        if esc_data["status"] == "pending_approval"
    ]


def get_escalation_details(escalation_id: str) -> dict | None:
    """
    Retrieves details for a specific escalation.

    Args:
        escalation_id: The escalation ID

    Returns:
        Escalation dict, or None if not found
    """
    if escalation_id not in PENDING_ESCALATIONS:
        return None

    return {"id": escalation_id, **PENDING_ESCALATIONS[escalation_id]}


# ============================================================================
# Milestone 4 Verification
# ============================================================================

if __name__ == "__main__":
    print("=" * 70)
    print("MILESTONE 4: Escalation Hook Test")
    print("=" * 70)

    # Simulate a large transfer that triggers escalation
    print("\n[TEST 1] Large transfer ($8000) — should trigger escalation")
    escalation = check_escalation_threshold(
        "transfer_between_accounts",
        {
            "source_account_id": "ACC002",
            "destination_account_id": "ACC001",
            "amount": 8000.00
        }
    )

    if escalation:
        print(f"  Status: ESCALATED")
        print(f"  Escalation ID: {escalation['escalation_id']}")
        print(f"  Reason: {escalation['reason']}")
        print(f"  Description: {escalation['description'][:100]}...")
    else:
        print("  Status: FAILED TO ESCALATE (unexpected)")

    # Save the escalation ID for the next test
    esc_id = escalation["escalation_id"] if escalation else None

    # Simulate a small transfer that proceeds normally
    print("\n[TEST 2] Small transfer ($500) — should proceed normally")
    escalation = check_escalation_threshold(
        "transfer_between_accounts",
        {
            "source_account_id": "ACC002",
            "destination_account_id": "ACC001",
            "amount": 500.00
        }
    )

    if escalation is None:
        print("  Status: ALLOWED (hook returned None)")
    else:
        print("  Status: UNEXPECTED ESCALATION")

    # Test approval workflow
    if esc_id:
        print(f"\n[TEST 3] Approve escalation {esc_id}")
        approval = approve_escalation(esc_id)
        print(f"  Approval status: {approval['status']}")
        print(f"  Message: {approval['message']}")

        print(f"\n[TEST 4] List pending escalations after approval")
        pending = list_pending_escalations()
        print(f"  Pending count: {len(pending)}")

    print("\n[OK] Milestone 4 Complete: Escalation hook enforces business rule correctly")
    print("=" * 70)
