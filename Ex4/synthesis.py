"""
Synthesis subagent for Ex4.

Takes findings from multiple subagents and produces a SynthesisReport that:
1. Groups well-established findings (consistent across sources)
2. Identifies contested findings (same topic, conflicting values — both preserved)
3. Includes coverage gaps from failed subagents
4. Preserves full source attribution throughout

The synthesis subagent uses claude-sonnet-4-6 for nuanced conflict detection.
"""

import json
from datetime import datetime, timezone

import anthropic

from schemas import (
    Finding,
    SubagentError,
    ContestedFinding,
    SynthesisReport,
)

SYNTHESIS_MODEL = "claude-sonnet-4-6"

SYNTHESIS_TOOL = {
    "name": "produce_synthesis_report",
    "description": (
        "Produce a structured synthesis report from research findings. "
        "When two sources report different values for the same metric, place them in "
        "contested_findings with BOTH versions preserved — do NOT pick one arbitrarily. "
        "Only place findings in well_established_findings if they are not contradicted by another source."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "executive_summary": {
                "type": "string",
                "description": "3-5 sentence overview of the research"
            },
            "well_established_findings": {
                "type": "array",
                "description": "Findings consistently supported across sources (no conflicts)",
                "items": {
                    "type": "object",
                    "properties": {
                        "claim": {"type": "string"},
                        "evidence_excerpt": {"type": "string"},
                        "source": {"type": "string"},
                        "publication_date": {"type": "string"},
                        "confidence": {"type": "number"},
                    },
                    "required": ["claim", "evidence_excerpt", "source", "publication_date", "confidence"],
                },
            },
            "contested_findings": {
                "type": "array",
                "description": "Topics where credible sources disagree — preserve ALL versions",
                "items": {
                    "type": "object",
                    "properties": {
                        "topic": {"type": "string"},
                        "versions": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "claim": {"type": "string"},
                                    "evidence_excerpt": {"type": "string"},
                                    "source": {"type": "string"},
                                    "publication_date": {"type": "string"},
                                    "confidence": {"type": "number"},
                                },
                                "required": ["claim", "evidence_excerpt", "source", "publication_date", "confidence"],
                            },
                            "minItems": 2,
                        },
                        "notes": {"type": "string"},
                    },
                    "required": ["topic", "versions", "notes"],
                },
            },
        },
        "required": ["executive_summary", "well_established_findings", "contested_findings"],
    },
}


def synthesize_findings(
    all_findings: list[Finding],
    errors: list[SubagentError],
    original_query: str,
    subagents_used: int,
) -> SynthesisReport:
    """
    Calls Claude to synthesize findings into a structured SynthesisReport.

    Key contract: conflicting findings about the same topic MUST appear in
    contested_findings with both versions — synthesis must not silently resolve conflicts.

    Args:
        all_findings: Combined findings from all successful subagents
        errors: Errors from failed subagents (used to build coverage_gaps)
        original_query: The original user research query
        subagents_used: Total number of subagents attempted
    """
    from error_handling import build_coverage_gaps

    client = anthropic.Anthropic()
    successful_subagents = subagents_used - len(errors)
    coverage_gaps = build_coverage_gaps(errors)

    if not all_findings:
        # No findings at all — return minimal report
        return SynthesisReport(
            query=original_query,
            executive_summary=(
                "No research findings could be gathered. "
                + (f"Coverage gaps: {'; '.join(coverage_gaps)}" if coverage_gaps else "")
            ),
            well_established_findings=[],
            contested_findings=[],
            coverage_gaps=coverage_gaps,
            sources_consulted=[],
            subagents_used=subagents_used,
            successful_subagents=successful_subagents,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )

    # Serialize findings for the synthesis prompt
    findings_json = json.dumps(
        [f.model_dump() for f in all_findings],
        indent=2,
    )

    system_prompt = (
        "You are a research synthesis analyst. Your job is to combine findings from multiple "
        "research sources into a coherent report.\n\n"
        "CRITICAL RULE: When two sources report different numerical values or contradictory "
        "claims about the same topic, you MUST place them in contested_findings with BOTH "
        "versions preserved. Do NOT silently pick the higher number, the more recent source, "
        "or any other heuristic. The reader must see the disagreement explicitly.\n\n"
        "Only place findings in well_established_findings if they are not contradicted by "
        "any other finding in the dataset."
    )

    user_prompt = (
        f"Research query: {original_query}\n\n"
        f"FINDINGS FROM ALL SUBAGENTS:\n{findings_json}\n\n"
        "Produce the synthesis report using the produce_synthesis_report tool. "
        "Check carefully for any cases where two findings make claims about the same metric "
        "with different values — these are contested and must appear in contested_findings."
    )

    response = client.messages.create(
        model=SYNTHESIS_MODEL,
        max_tokens=4096,
        system=system_prompt,
        tools=[SYNTHESIS_TOOL],
        tool_choice={"type": "any"},
        messages=[{"role": "user", "content": user_prompt}],
    )

    tool_use = next(
        (block for block in response.content if block.type == "tool_use"),
        None
    )
    if tool_use is None:
        raise RuntimeError("Synthesis subagent did not call produce_synthesis_report")

    result = tool_use.input
    all_sources = list({f.source for f in all_findings})

    # Build ContestedFinding objects
    contested = [
        ContestedFinding(
            topic=cf["topic"],
            versions=[Finding(**v) for v in cf["versions"]],
            notes=cf["notes"],
        )
        for cf in result.get("contested_findings", [])
    ]

    # Build well-established Finding objects
    established = [Finding(**f) for f in result.get("well_established_findings", [])]

    return SynthesisReport(
        query=original_query,
        executive_summary=result["executive_summary"],
        well_established_findings=established,
        contested_findings=contested,
        coverage_gaps=coverage_gaps,
        sources_consulted=all_sources,
        subagents_used=subagents_used,
        successful_subagents=successful_subagents,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )
