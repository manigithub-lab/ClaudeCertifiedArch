"""
Pydantic schemas for Ex4 Multi-Agent Research Pipeline.

All inter-agent contracts are defined here so coordinator, subagents,
and synthesis share a single source of truth.
"""

from __future__ import annotations
from typing import Optional
from pydantic import BaseModel, Field


class Finding(BaseModel):
    """A single factual claim extracted by a subagent, with full provenance."""

    claim: str = Field(description="The specific factual assertion")
    evidence_excerpt: str = Field(
        description="Exact quote or close paraphrase from the source supporting this claim"
    )
    source: str = Field(
        description="URL or document filename where this finding was found"
    )
    publication_date: str = Field(
        description="Publication date of the source (ISO 8601 or human-readable)"
    )
    confidence: float = Field(
        ge=0.0, le=1.0,
        description="Subagent's confidence in this finding (0.0 = uncertain, 1.0 = certain)"
    )


class FindingList(BaseModel):
    """Results returned by a single subagent run."""

    findings: list[Finding]
    agent_type: str = Field(description="'web_search' or 'document_analysis'")
    query: str = Field(description="The research query this subagent addressed")
    execution_time_ms: Optional[float] = Field(
        default=None,
        description="How long this subagent took (milliseconds)"
    )


class SubagentError(BaseModel):
    """Structured error from a failed subagent — preserves partial results and context."""

    failure_type: str = Field(
        description="One of: 'timeout', 'not_found', 'api_error', 'parse_error'"
    )
    attempted_query: str = Field(description="What the subagent was trying to research")
    partial_results: Optional[FindingList] = Field(
        default=None,
        description="Any findings gathered before the failure occurred"
    )
    error_message: str
    timestamp: str = Field(description="ISO 8601 timestamp of the failure")


class SubagentResult(BaseModel):
    """Union type returned by every subagent: either success with findings or structured error."""

    success: bool
    findings: Optional[FindingList] = None
    error: Optional[SubagentError] = None

    def model_post_init(self, __context) -> None:
        if self.success and self.findings is None:
            raise ValueError("Successful SubagentResult must include findings")
        if not self.success and self.error is None:
            raise ValueError("Failed SubagentResult must include error")


class ContestedFinding(BaseModel):
    """
    A topic where two or more credible sources report different values.
    The synthesis must NOT resolve conflicts — it must preserve all versions.
    """

    topic: str = Field(description="What the finding is about (e.g., 'renewable capacity growth 2023')")
    versions: list[Finding] = Field(
        min_length=2,
        description="One Finding per conflicting source (at least 2)"
    )
    notes: str = Field(
        description="Human-readable explanation of the discrepancy "
                    "(e.g., 'IEA and IRENA use different accounting methodologies')"
    )


class SynthesisReport(BaseModel):
    """
    Final output of the full pipeline. Distinguishes established from contested findings
    and documents any gaps caused by subagent failures.
    """

    query: str
    executive_summary: str = Field(
        description="3-5 sentence overview of the research findings"
    )
    well_established_findings: list[Finding] = Field(
        description="Claims supported consistently across sources"
    )
    contested_findings: list[ContestedFinding] = Field(
        default_factory=list,
        description="Claims where credible sources disagree — both preserved with attribution"
    )
    coverage_gaps: list[str] = Field(
        default_factory=list,
        description="Topics that could not be fully researched due to subagent failures"
    )
    sources_consulted: list[str] = Field(
        description="All source URLs/documents that contributed to this report"
    )
    subagents_used: int
    successful_subagents: int
    timestamp: str
