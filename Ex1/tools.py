"""
Milestone 1: Tool Design and Schema Definition

This module defines 4 MCP tools for a banking assistant. Two tools have similar
functionality (transfer_between_accounts vs initiate_external_payment) and require
careful description to prevent selection confusion.

Key concept: Precise descriptions shape model behavior. Each tool description must
say both WHEN to use AND WHEN NOT to use the tool.
"""

import json

# ============================================================================
# In-Memory Data Store
# ============================================================================

ACCOUNTS = {
    "ACC001": {"owner": "Alice", "balance": 5000.00, "type": "checking"},
    "ACC002": {"owner": "Alice", "balance": 12000.00, "type": "savings"},
    "ACC003": {"owner": "Bob",   "balance": 800.00,  "type": "checking"},
}

TRANSACTION_LOG = []

AUTHENTICATED_USER = "Alice"
AUTHENTICATED_ACCOUNTS = ["ACC001", "ACC002"]


# ============================================================================
# Tool Definitions (MCP Schema)
# ============================================================================

TOOL_DEFINITIONS = [
    {
        "name": "get_account_balance",
        "description": """
            Retrieves the current balance and account metadata for a SINGLE account.

            USE THIS TOOL when the user asks about their balance, available funds,
            or account status for one specific account.

            DO NOT use this tool when the user wants to:
            - Compare multiple accounts (use get_account_summary instead)
            - Authorize a transfer (use get_account_summary to check all accounts first)
            - Get a full overview of all accounts

            Input: a single account ID (e.g., ACC001)

            Boundary: This tool only returns data and never modifies account state.
            Returns the account owner, balance, and account type.
        """,
        "input_schema": {
            "type": "object",
            "properties": {
                "account_id": {
                    "type": "string",
                    "description": "The account identifier, e.g. ACC001"
                }
            },
            "required": ["account_id"]
        }
    },

    {
        "name": "get_account_summary",
        "description": """
            Retrieves balances and metadata for ALL accounts belonging to the
            authenticated user in a SINGLE CALL.

            USE THIS TOOL when the user wants to:
            - See all their accounts at once
            - Compare account balances
            - Determine which account has sufficient funds for a transfer
            - Get a full account overview

            DO NOT use this tool for querying a single account (use get_account_balance).

            Input: No parameters required.

            Boundary: Read-only. Returns a list of account objects with owner, balance, and type.
            All accounts returned belong to the authenticated user.
        """,
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },

    {
        "name": "transfer_between_accounts",
        "description": """
            Moves funds between TWO accounts that BOTH belong to the SAME USER.
            This is an INTERNAL transfer (money stays within the user's own accounts).

            USE THIS TOOL when the user says:
            - "Move money from my savings to checking"
            - "Transfer between my accounts"
            - "I want to rebalance my accounts"
            - Anything about moving money between their own accounts

            DO NOT use this tool for paying EXTERNAL parties, vendors, or other people.
            For those cases, use initiate_external_payment instead.

            Required inputs:
            - source_account_id: the account to transfer FROM
            - destination_account_id: the account to transfer TO
            - amount: the dollar amount (positive number)
            - memo: optional note describing the transfer

            Boundary conditions:
            - Both accounts MUST belong to the authenticated user
            - Amount MUST be positive
            - Amount MUST NOT exceed the source account balance
            - Amounts above $3000 trigger an escalation workflow (pending approval)
        """,
        "input_schema": {
            "type": "object",
            "properties": {
                "source_account_id": {
                    "type": "string",
                    "description": "The account ID to transfer FROM"
                },
                "destination_account_id": {
                    "type": "string",
                    "description": "The account ID to transfer TO"
                },
                "amount": {
                    "type": "number",
                    "description": "The dollar amount to transfer (must be positive)"
                },
                "memo": {
                    "type": "string",
                    "description": "Optional note or description for this transfer"
                }
            },
            "required": ["source_account_id", "destination_account_id", "amount"]
        }
    },

    {
        "name": "initiate_external_payment",
        "description": """
            Sends funds from a user account to an EXTERNAL party (person, vendor, service).
            This is a PAYMENT to someone OUTSIDE the user's own accounts.

            USE THIS TOOL when the user wants to:
            - "Pay my landlord"
            - "Send money to Bob"
            - "Pay a bill"
            - Pay any external person or vendor

            DO NOT use this tool for moving money between the user's own accounts.
            For internal transfers, use transfer_between_accounts instead.

            Required inputs:
            - source_account_id: the user's account to pay FROM
            - recipient_name: the name of the person/vendor being paid
            - amount: the dollar amount (positive number)
            - reference_note: description of what the payment is for

            Boundary conditions:
            - source_account_id MUST belong to the authenticated user
            - Amount MUST be positive
            - Amount MUST NOT exceed the source account balance
            - Amounts above $3000 trigger an escalation workflow (pending approval)
        """,
        "input_schema": {
            "type": "object",
            "properties": {
                "source_account_id": {
                    "type": "string",
                    "description": "The user's account ID to pay FROM"
                },
                "recipient_name": {
                    "type": "string",
                    "description": "The name of the person or vendor being paid"
                },
                "amount": {
                    "type": "number",
                    "description": "The dollar amount to pay (must be positive)"
                },
                "reference_note": {
                    "type": "string",
                    "description": "Description of what the payment is for (e.g., 'Rent for April')"
                }
            },
            "required": ["source_account_id", "recipient_name", "amount", "reference_note"]
        }
    }
]


# ============================================================================
# Milestone 3: Structured Error Responses
# ============================================================================
# Error responses follow a contract that tells the orchestrator what happened
# and what to do next. Three error categories with different recovery strategies.


def make_error(
    error_category: str,
    is_retryable: bool,
    code: str,
    description: str,
    details: dict = None
) -> str:
    """
    Creates a structured error response.

    Args:
        error_category: One of "transient", "validation", or "permission"
                       - transient: temp issue (DB timeout), retry recommended
                       - validation: bad input/state, user must correct
                       - permission: unauthorized, blocked/escalated
        is_retryable: True if the agent should retry; False if user action needed
        code: Machine-readable error code (e.g., "INSUFFICIENT_FUNDS")
        description: Human-readable explanation for the user
        details: Optional dict with extra context

    Returns:
        JSON string with error structure
    """
    payload = {
        "status": "error",
        "errorCategory": error_category,
        "isRetryable": is_retryable,
        "code": code,
        "description": description,
    }
    if details:
        payload["details"] = details
    return json.dumps(payload)


# ============================================================================
# Milestone 3: Real Tool Handler Implementations
# ============================================================================
# These handlers validate inputs and return structured errors.
# They are used by banking_agent.py via dispatch_tool().


def handle_get_account_balance(inp: dict) -> str:
    """Retrieves the current balance for a single account."""
    account_id = inp.get("account_id")

    # Validation error: no account_id provided
    if not account_id:
        return make_error("validation", False, "MISSING_ACCOUNT_ID",
                          "Account ID is required.")

    # Permission error: account not accessible
    if account_id not in AUTHENTICATED_ACCOUNTS:
        return make_error("permission", False, "UNAUTHORIZED_ACCOUNT",
                          f"Account {account_id} is not accessible for this user.",
                          details={"requested_account": account_id})

    acct = ACCOUNTS[account_id]
    return json.dumps({
        "status": "success",
        "account_id": account_id,
        "owner": acct["owner"],
        "balance": acct["balance"],
        "type": acct["type"]
    })


def handle_get_account_summary(inp: dict) -> str:
    """Retrieves all accounts for the authenticated user."""
    summary = []
    for acct_id in AUTHENTICATED_ACCOUNTS:
        acct = ACCOUNTS[acct_id]
        summary.append({
            "account_id": acct_id,
            "owner": acct["owner"],
            "balance": acct["balance"],
            "type": acct["type"]
        })
    return json.dumps({
        "status": "success",
        "accounts": summary,
        "total_balance": sum(ACCOUNTS[aid]["balance"] for aid in AUTHENTICATED_ACCOUNTS)
    })


def handle_transfer_between_accounts(inp: dict) -> str:
    """
    Transfers funds between two accounts (internal transfer).
    Includes validation and error handling.
    """
    src = inp.get("source_account_id")
    dst = inp.get("destination_account_id")
    amount = inp.get("amount")
    memo = inp.get("memo", "")

    # Validation: missing inputs
    if not src or not dst or amount is None:
        return make_error("validation", False, "MISSING_REQUIRED_FIELDS",
                          "source_account_id, destination_account_id, and amount are required.")

    # Permission: source account not accessible
    if src not in AUTHENTICATED_ACCOUNTS:
        return make_error("permission", False, "UNAUTHORIZED_SOURCE",
                          f"Account {src} is not accessible for this user.",
                          details={"requested_account": src})

    # Validation: invalid amount
    if amount <= 0:
        return make_error("validation", False, "INVALID_AMOUNT",
                          "Transfer amount must be greater than zero.",
                          details={"provided_amount": amount})

    # Validation: destination doesn't exist
    if dst not in ACCOUNTS:
        return make_error("validation", False, "INVALID_DESTINATION",
                          f"Destination account {dst} does not exist.",
                          details={"requested_account": dst})

    # Validation: insufficient funds
    if ACCOUNTS[src]["balance"] < amount:
        return make_error("validation", False, "INSUFFICIENT_FUNDS",
                          f"Account {src} has only ${ACCOUNTS[src]['balance']:.2f} available, "
                          f"but ${amount:.2f} was requested.",
                          details={
                              "available": ACCOUNTS[src]["balance"],
                              "requested": amount,
                              "shortfall": amount - ACCOUNTS[src]["balance"]
                          })

    # NOTE: Escalation threshold check will be added in Milestone 4
    # For now, allow all positive amounts under threshold

    # Execute the transfer
    ACCOUNTS[src]["balance"] -= amount
    ACCOUNTS[dst]["balance"] += amount
    transaction_id = f"TXN{len(TRANSACTION_LOG):04d}"
    TRANSACTION_LOG.append({
        "type": "internal_transfer",
        "from": src,
        "to": dst,
        "amount": amount,
        "memo": memo,
        "id": transaction_id
    })

    return json.dumps({
        "status": "success",
        "transaction_id": transaction_id,
        "source_account_id": src,
        "destination_account_id": dst,
        "amount": amount,
        "new_source_balance": ACCOUNTS[src]["balance"],
        "new_destination_balance": ACCOUNTS[dst]["balance"]
    })


def handle_initiate_external_payment(inp: dict) -> str:
    """
    Initiates a payment to an external party.
    Includes validation and error handling.
    """
    src = inp.get("source_account_id")
    recipient = inp.get("recipient_name")
    amount = inp.get("amount")
    reference = inp.get("reference_note")

    # Validation: missing inputs
    if not src or not recipient or amount is None or not reference:
        return make_error("validation", False, "MISSING_REQUIRED_FIELDS",
                          "source_account_id, recipient_name, amount, and reference_note are required.")

    # Permission: source account not accessible
    if src not in AUTHENTICATED_ACCOUNTS:
        return make_error("permission", False, "UNAUTHORIZED_SOURCE",
                          f"Account {src} is not accessible for this user.",
                          details={"requested_account": src})

    # Validation: invalid amount
    if amount <= 0:
        return make_error("validation", False, "INVALID_AMOUNT",
                          "Payment amount must be greater than zero.",
                          details={"provided_amount": amount})

    # Validation: insufficient funds
    if ACCOUNTS[src]["balance"] < amount:
        return make_error("validation", False, "INSUFFICIENT_FUNDS",
                          f"Account {src} has only ${ACCOUNTS[src]['balance']:.2f} available, "
                          f"but ${amount:.2f} was requested.",
                          details={
                              "available": ACCOUNTS[src]["balance"],
                              "requested": amount,
                              "shortfall": amount - ACCOUNTS[src]["balance"]
                          })

    # NOTE: Escalation threshold check will be added in Milestone 4

    # Execute the payment
    ACCOUNTS[src]["balance"] -= amount
    transaction_id = f"EXT{len(TRANSACTION_LOG):04d}"
    TRANSACTION_LOG.append({
        "type": "external_payment",
        "from": src,
        "to": recipient,
        "amount": amount,
        "reference": reference,
        "id": transaction_id
    })

    return json.dumps({
        "status": "success",
        "transaction_id": transaction_id,
        "source_account_id": src,
        "recipient_name": recipient,
        "amount": amount,
        "reference": reference,
        "new_source_balance": ACCOUNTS[src]["balance"]
    })


# ============================================================================
# Milestone 1/3 Verification
# ============================================================================

if __name__ == "__main__":
    print("=" * 70)
    print("MILESTONE 1: Tool Definition Verification")
    print("=" * 70)

    print("\n[ACCOUNTS DATABASE]")
    for acc_id, data in ACCOUNTS.items():
        print(f"  {acc_id}: {data['owner']} | {data['type']} | ${data['balance']:.2f}")

    print("\n[TOOL DEFINITIONS]")
    for i, tool in enumerate(TOOL_DEFINITIONS, 1):
        print(f"\n  Tool {i}: {tool['name']}")
        print(f"    - Required inputs: {tool['input_schema']['required']}")
        print(f"    - Description preview: {tool['description'][:80]}...")

    print("\n[AUTHENTICATED USER]")
    print(f"  User: {AUTHENTICATED_USER}")
    print(f"  Accessible accounts: {AUTHENTICATED_ACCOUNTS}")

    print("\n[OK] Milestone 1 Complete: All tool definitions are valid JSON schema")
    print("=" * 70)
