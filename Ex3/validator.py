"""
Validation-retry loop for structured paper extraction.

Two failure modes:
  1. Format error (RETRYABLE)
     - publication_year: "2023" instead of 2023
     - authors: "Smith, J. and Jones, K." instead of ["Smith, J.", "Jones, K."]
     - sample_size: "150 participants" instead of 150
     The data exists in the document — Claude just formatted it wrong.
     Retry with the specific Pydantic error message and Claude will fix it.

  2. Absent data (NOT RETRYABLE)
     - doi: model fabricated a value not in the document
     - sample_size: model invented a number for a review paper
     Retrying with the same document won't change what's written in it.

Retry conversation structure:
  Turn 1: user: {document} → assistant: tool_use(id=X, input={bad_extraction})
  Turn 2: user: tool_result(id=X, "ValidationError: year must be int...")
        → assistant: tool_use(id=Y, input={corrected_extraction})
"""
import json
from dataclasses import dataclass, field
from pydantic import ValidationError

from extractor import TOOL_DEFINITION, SYSTEM_PROMPT, MODEL, client
from schemas import PaperExtraction


@dataclass
class RetryStats:
    attempts: int = 0
    errors_seen: list[str] = field(default_factory=list)
    resolved: bool = False
    # "success" | "max_retries_exceeded" | "no_tool_call"
    final_status: str = "pending"


def validate_extraction(raw_dict: dict) -> PaperExtraction:
    """Validate raw extraction dict. Raises pydantic.ValidationError on failure."""
    return PaperExtraction(**raw_dict)


def extract_with_retry(
    document: str,
    max_retries: int = 2,
    verbose: bool = False,
) -> tuple[PaperExtraction | None, RetryStats]:
    """
    Extract paper metadata with automatic validation and retry on format errors.

    On Pydantic validation failure:
    - Append the failed tool_use block as the assistant's turn
    - Append a tool_result containing the specific validation error
    - Make another API call — Claude corrects the format and calls the tool again

    Returns:
        (PaperExtraction, stats) on success
        (None, stats)           if all retries fail
    """
    stats = RetryStats()
    messages = [{"role": "user", "content": document}]

    for attempt in range(1, max_retries + 2):  # initial + up to max_retries
        stats.attempts = attempt

        if verbose:
            print(f"    Attempt {attempt}...")

        response = client.messages.create(
            model=MODEL,
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            tools=[TOOL_DEFINITION],
            tool_choice={"type": "tool", "name": "extract_paper_metadata"},
            messages=messages,
        )

        tool_block = next(
            (b for b in response.content if b.type == "tool_use"),
            None,
        )
        if not tool_block:
            stats.final_status = "no_tool_call"
            return None, stats

        try:
            validated = validate_extraction(tool_block.input)
            stats.resolved = True
            stats.final_status = "success"
            return validated, stats

        except ValidationError as e:
            # Format the error so Claude knows exactly what to fix
            error_summary = "; ".join(
                f"field '{'.'.join(str(loc) for loc in err['loc'])}': {err['msg']}"
                for err in e.errors()
            )
            stats.errors_seen.append(error_summary)

            if verbose:
                print(f"    ValidationError: {error_summary}")

            if attempt > max_retries:
                stats.final_status = "max_retries_exceeded"
                return None, stats

            # Build the retry turn:
            # 1. Append Claude's failed tool_use as the assistant message
            # 2. Append tool_result with the validation error
            messages.append({"role": "assistant", "content": response.content})
            messages.append({
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": tool_block.id,
                        "content": (
                            f"Validation failed: {error_summary}. "
                            "Please call the tool again with corrected values. "
                            "Fix only the format issues — do not change correctly extracted values."
                        ),
                    }
                ],
            })

    stats.final_status = "max_retries_exceeded"
    return None, stats
