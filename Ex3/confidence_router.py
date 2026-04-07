"""
Confidence scoring and human review routing for paper extraction.

The problem Pydantic can't solve:
  A fabricated DOI is a valid string — passes validation.
  A guessed methodology type is a valid enum — passes validation.
  Validation tells you the output is well-formed, not that it's trustworthy.

The solution:
  Extend the extraction tool with a confidence_scores block.
  The model rates its own certainty per field (0.0–1.0).
  Route low-confidence extractions to human review.

Is model self-confidence reliable?
  Partially. Models tend to be overconfident (they rarely return 0.1).
  BUT: low scores (< 0.5) do correlate with genuine uncertainty.
  High scores (> 0.9) are generally trustworthy.
  Use it as a routing signal, not as a ground-truth quality metric.

Routing strategy:
  - Any CRITICAL field below REVIEW_THRESHOLD → human review
  - Average confidence below REVIEW_THRESHOLD → human review
  - Otherwise → auto-approve
"""
import copy
from dataclasses import dataclass
from statistics import mean

from extractor import TOOL_DEFINITION, SYSTEM_PROMPT, MODEL, client

REVIEW_THRESHOLD = 0.7
CRITICAL_FIELDS = {"methodology_type", "key_findings"}

# ── Extended tool definition ──────────────────────────────────────────────────
# Build on top of TOOL_DEFINITION so the extraction schema stays in sync.
# deepcopy avoids mutating the original dict that M1-M4 use.

_CONFIDENCE_FIELD = {
    "type": "object",
    "description": (
        "Self-assessed confidence (0.0–1.0) for each extracted field. "
        "Score the certainty of what you extracted:\n"
        "  1.0 = explicitly stated in the document, no interpretation needed\n"
        "  0.7 = clearly inferable from context\n"
        "  0.5 = required judgment; ambiguous\n"
        "  0.2 = uncertain; multiple interpretations possible\n"
        "  0.0 = not found; returning null or highly uncertain\n"
        "Be honest — low confidence is useful information for routing."
    ),
    "properties": {
        "title":            {"type": "number", "minimum": 0.0, "maximum": 1.0},
        "authors":          {"type": "number", "minimum": 0.0, "maximum": 1.0},
        "publication_year": {"type": "number", "minimum": 0.0, "maximum": 1.0},
        "methodology_type": {"type": "number", "minimum": 0.0, "maximum": 1.0},
        "doi":              {"type": "number", "minimum": 0.0, "maximum": 1.0},
        "key_findings":     {"type": "number", "minimum": 0.0, "maximum": 1.0},
    },
    "required": [
        "title", "authors", "publication_year",
        "methodology_type", "doi", "key_findings",
    ],
}

TOOL_WITH_CONFIDENCE = copy.deepcopy(TOOL_DEFINITION)
TOOL_WITH_CONFIDENCE["name"] = "extract_paper_with_confidence"
TOOL_WITH_CONFIDENCE["description"] = (
    "Extract structured paper metadata AND provide a self-assessed confidence score "
    "for each field. Call this tool exactly once."
)
TOOL_WITH_CONFIDENCE["input_schema"]["properties"]["confidence_scores"] = _CONFIDENCE_FIELD
TOOL_WITH_CONFIDENCE["input_schema"]["required"].append("confidence_scores")

_CONFIDENCE_SYSTEM_PROMPT = (
    SYSTEM_PROMPT.rstrip()
    + "\n\nFor each field you extract, also fill in the corresponding confidence_scores "
    "entry (0.0–1.0). Score your certainty about the value you extracted, following the "
    "scale in the field description. Be accurate — if you're uncertain, say so."
)


# ── Extraction ────────────────────────────────────────────────────────────────

def extract_with_confidence(document: str) -> dict:
    """Extract paper metadata with field-level confidence scores.

    Returns the raw dict from Claude's tool call — includes all standard
    extraction fields plus a 'confidence_scores' dict.
    """
    response = client.messages.create(
        model=MODEL,
        max_tokens=1200,
        system=_CONFIDENCE_SYSTEM_PROMPT,
        tools=[TOOL_WITH_CONFIDENCE],
        tool_choice={"type": "tool", "name": "extract_paper_with_confidence"},
        messages=[{"role": "user", "content": document}],
    )
    for block in response.content:
        if block.type == "tool_use" and block.name == "extract_paper_with_confidence":
            return block.input
    raise RuntimeError(f"No tool call. stop_reason={response.stop_reason}")


# ── Routing ───────────────────────────────────────────────────────────────────

@dataclass
class RoutingDecision:
    document_id: str
    decision: str        # "auto_approve" | "human_review"
    reason: str
    avg_confidence: float
    lowest_field: str
    lowest_score: float


def route(doc_id: str, extraction: dict) -> RoutingDecision:
    """Decide whether an extraction needs human review.

    Checks:
    1. Critical fields (methodology_type, key_findings) below threshold
    2. Overall average below threshold
    """
    scores: dict[str, float] = {
        k: float(v)
        for k, v in extraction.get("confidence_scores", {}).items()
    }

    if not scores:
        return RoutingDecision(
            doc_id, "human_review", "no confidence scores returned",
            0.0, "unknown", 0.0,
        )

    lowest_field = min(scores, key=lambda k: scores[k])
    lowest_score = scores[lowest_field]
    avg_score = mean(scores.values())

    for critical in CRITICAL_FIELDS:
        score = scores.get(critical, 0.0)
        if score < REVIEW_THRESHOLD:
            return RoutingDecision(
                doc_id, "human_review",
                f"critical field '{critical}' confidence={score:.2f}",
                avg_score, lowest_field, lowest_score,
            )

    if avg_score < REVIEW_THRESHOLD:
        return RoutingDecision(
            doc_id, "human_review",
            f"avg confidence {avg_score:.2f} < threshold {REVIEW_THRESHOLD}",
            avg_score, lowest_field, lowest_score,
        )

    return RoutingDecision(
        doc_id, "auto_approve",
        f"all critical fields OK, avg={avg_score:.2f}",
        avg_score, lowest_field, lowest_score,
    )


def route_batch(documents: dict[str, str]) -> tuple[list[RoutingDecision], dict[str, dict]]:
    """Extract and route all documents. Returns (decisions, extractions)."""
    decisions: list[RoutingDecision] = []
    extractions: dict[str, dict] = {}

    for doc_id, document in documents.items():
        print(f"  {doc_id}...", end="", flush=True)
        extraction = extract_with_confidence(document)
        extractions[doc_id] = extraction
        decision = route(doc_id, extraction)
        decisions.append(decision)
        verdict = "AUTO  " if decision.decision == "auto_approve" else "REVIEW"
        print(f" [{verdict}] avg={decision.avg_confidence:.2f}  "
              f"low={decision.lowest_field}={decision.lowest_score:.2f}")

    return decisions, extractions


def generate_routing_report(decisions: list[RoutingDecision]) -> str:
    """Generate a formatted routing summary."""
    auto = [d for d in decisions if d.decision == "auto_approve"]
    review = [d for d in decisions if d.decision == "human_review"]

    lines = [
        f"\n{'='*70}",
        "ROUTING REPORT",
        "="*70,
        f"  Total:         {len(decisions)}",
        f"  Auto-approved: {len(auto)}  ({len(auto)/len(decisions)*100:.0f}%)",
        f"  Human review:  {len(review)}  ({len(review)/len(decisions)*100:.0f}%)",
        "",
        f"  {'Document':<22} {'Decision':<14} {'Avg':>5}  {'Reason'}",
        f"  {'-'*22} {'-'*14} {'-'*5}  {'-'*35}",
    ]
    for d in sorted(decisions, key=lambda x: x.avg_confidence):
        lines.append(
            f"  {d.document_id:<22} {d.decision:<14} {d.avg_confidence:>5.2f}  {d.reason}"
        )
    return "\n".join(lines)
