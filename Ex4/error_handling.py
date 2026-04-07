"""
Error handling utilities for Ex4.

Provides:
- Structured error factories for common failure modes
- Timeout simulation for testing error propagation
- Coverage gap extraction from coordinator error state
"""

import time
from datetime import datetime, timezone
from typing import Optional

from schemas import SubagentError, SubagentResult, FindingList


def make_timeout_error(query: str, partial: Optional[FindingList] = None) -> SubagentResult:
    """
    Returns a structured timeout error. Used to simulate subagent timeout
    in tests (set simulate_timeout=True on the web_search subagent).
    """
    return SubagentResult(
        success=False,
        error=SubagentError(
            failure_type="timeout",
            attempted_query=query,
            partial_results=partial,
            error_message=(
                "Subagent exceeded maximum execution time (10s). "
                "This may indicate slow network conditions or an unresponsive API endpoint."
            ),
            timestamp=datetime.now(timezone.utc).isoformat(),
        ),
    )


def make_not_found_error(query: str) -> SubagentResult:
    """Returns a structured not-found error when no relevant results exist."""
    return SubagentResult(
        success=False,
        error=SubagentError(
            failure_type="not_found",
            attempted_query=query,
            partial_results=None,
            error_message=f"No relevant results found for query: '{query}'",
            timestamp=datetime.now(timezone.utc).isoformat(),
        ),
    )


def make_parse_error(query: str, raw_response: str) -> SubagentResult:
    """Returns a structured parse error when the subagent response cannot be deserialized."""
    return SubagentResult(
        success=False,
        error=SubagentError(
            failure_type="parse_error",
            attempted_query=query,
            partial_results=None,
            error_message=(
                f"Failed to parse subagent response as structured FindingList. "
                f"Raw response snippet: {raw_response[:200]!r}"
            ),
            timestamp=datetime.now(timezone.utc).isoformat(),
        ),
    )


def simulate_timeout(duration_seconds: float = 0.5) -> None:
    """
    Simulate a subagent timeout for testing.
    Sleeps for `duration_seconds` then raises TimeoutError.

    Usage in subagents:
        if simulate_timeout_flag:
            simulate_timeout()
    """
    time.sleep(duration_seconds)
    raise TimeoutError(f"Simulated subagent timeout after {duration_seconds}s")


def build_coverage_gaps(errors: list[SubagentError]) -> list[str]:
    """
    Translate a list of subagent errors into human-readable coverage gap descriptions
    for inclusion in SynthesisReport.coverage_gaps.
    """
    gaps = []
    for err in errors:
        match err.failure_type:
            case "timeout":
                gaps.append(
                    f"Web search for '{err.attempted_query}' timed out — "
                    "online source data may be incomplete."
                )
            case "not_found":
                gaps.append(
                    f"No results found for '{err.attempted_query}' — "
                    "this topic may not be covered in available sources."
                )
            case "api_error":
                gaps.append(
                    f"API error while researching '{err.attempted_query}' — "
                    "external service was unavailable."
                )
            case "parse_error":
                gaps.append(
                    f"Could not parse results for '{err.attempted_query}' — "
                    "subagent returned malformed output."
                )
            case _:
                gaps.append(
                    f"Unknown failure researching '{err.attempted_query}': {err.error_message}"
                )
    return gaps
