"""
Milestone 3: Structured Output + Provenance Tracking

Verifies:
- Every Finding has: claim, evidence_excerpt, source, publication_date, confidence
- Synthesis preserves source attribution (does not drop sources when merging)
- All sources that contributed findings appear in SynthesisReport.sources_consulted
- Confidence scores are valid (0.0–1.0)

Set LIVE_TEST=1 to test with real API calls and actual document analysis.
"""

import os
import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime, timezone

from schemas import Finding, FindingList, SubagentResult, ContestedFinding, SynthesisReport


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_finding(
    claim="Renewable capacity grew 45% in 2023",
    evidence="Capacity expanded by 45% in 2023, adding 510 GW",
    source="iea_energy_2024.txt",
    date="2024-01-15",
    confidence=0.9,
) -> Finding:
    return Finding(
        claim=claim,
        evidence_excerpt=evidence,
        source=source,
        publication_date=date,
        confidence=confidence,
    )


def make_multi_source_findings() -> list[Finding]:
    """Return findings from two different sources."""
    return [
        make_finding(source="iea_energy_2024.txt", claim="IEA: 45% growth"),
        make_finding(source="irena_energy_2024.txt", claim="IRENA: 38% growth"),
        make_finding(source="ai_compute_2024.txt", claim="AI training compute doubles every 6 months"),
    ]


# ---------------------------------------------------------------------------
# Schema validation tests
# ---------------------------------------------------------------------------

class TestFindingSchema:
    """Pydantic schema enforces all provenance fields."""

    def test_finding_requires_all_fields(self):
        with pytest.raises(Exception):
            Finding(claim="test")  # Missing required fields

    def test_finding_confidence_must_be_0_to_1(self):
        with pytest.raises(Exception):
            Finding(
                claim="test",
                evidence_excerpt="test",
                source="test.txt",
                publication_date="2024-01-01",
                confidence=1.5,  # Out of range
            )

    def test_finding_confidence_lower_bound(self):
        with pytest.raises(Exception):
            Finding(
                claim="test",
                evidence_excerpt="test",
                source="test.txt",
                publication_date="2024-01-01",
                confidence=-0.1,
            )

    def test_valid_finding_passes_validation(self):
        f = make_finding()
        assert f.claim
        assert f.evidence_excerpt
        assert f.source
        assert f.publication_date
        assert 0.0 <= f.confidence <= 1.0

    def test_finding_list_tracks_agent_type_and_query(self):
        fl = FindingList(
            findings=[make_finding()],
            agent_type="web_search",
            query="renewable energy trends",
        )
        assert fl.agent_type == "web_search"
        assert fl.query == "renewable energy trends"

    def test_contested_finding_requires_at_least_two_versions(self):
        with pytest.raises(Exception):
            ContestedFinding(
                topic="renewable growth",
                versions=[make_finding()],  # Only 1 version — should fail
                notes="Only one source",
            )

    def test_contested_finding_with_two_versions_passes(self):
        cf = ContestedFinding(
            topic="renewable capacity growth 2023",
            versions=[
                make_finding(claim="IEA: 45%", source="iea_energy_2024.txt"),
                make_finding(claim="IRENA: 38%", source="irena_energy_2024.txt"),
            ],
            notes="IEA and IRENA use different methodologies",
        )
        assert len(cf.versions) == 2


class TestSynthesisReportSchema:
    """SynthesisReport schema preserves attribution."""

    def test_sources_consulted_includes_all_finding_sources(self):
        findings = make_multi_source_findings()
        report = SynthesisReport(
            query="test",
            executive_summary="Test summary.",
            well_established_findings=[findings[2]],
            contested_findings=[
                ContestedFinding(
                    topic="growth rate",
                    versions=[findings[0], findings[1]],
                    notes="IEA vs IRENA discrepancy",
                )
            ],
            coverage_gaps=[],
            sources_consulted=[f.source for f in findings],
            subagents_used=2,
            successful_subagents=2,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
        assert "iea_energy_2024.txt" in report.sources_consulted
        assert "irena_energy_2024.txt" in report.sources_consulted
        assert "ai_compute_2024.txt" in report.sources_consulted

    def test_contested_findings_preserve_both_versions(self):
        findings = make_multi_source_findings()
        cf = ContestedFinding(
            topic="renewable growth rate 2023",
            versions=[findings[0], findings[1]],
            notes="IEA says 45%, IRENA says 38%",
        )
        sources_in_contested = {v.source for v in cf.versions}
        assert "iea_energy_2024.txt" in sources_in_contested
        assert "irena_energy_2024.txt" in sources_in_contested

    def test_report_coverage_gaps_from_errors(self):
        from schemas import SubagentError
        from error_handling import build_coverage_gaps
        errors = [
            SubagentError(
                failure_type="timeout",
                attempted_query="renewable energy statistics",
                error_message="timed out",
                timestamp=datetime.now(timezone.utc).isoformat(),
            )
        ]
        gaps = build_coverage_gaps(errors)
        assert len(gaps) == 1
        assert "timed out" in gaps[0].lower() or "timeout" in gaps[0].lower()


# ---------------------------------------------------------------------------
# Synthesis provenance tests (mocked synthesis call)
# ---------------------------------------------------------------------------

class TestSynthesisPreservesProvenance:
    """Verify synthesis preserves attribution when combining findings."""

    @patch("synthesis.anthropic.Anthropic")
    def test_synthesis_sources_consulted_includes_all_sources(self, mock_anthropic_cls):
        """Sources from all findings must appear in sources_consulted."""
        from synthesis import synthesize_findings

        findings = make_multi_source_findings()

        # Mock the synthesis tool response
        mock_tool_use = MagicMock()
        mock_tool_use.type = "tool_use"
        mock_tool_use.input = {
            "executive_summary": "Test synthesis summary.",
            "well_established_findings": [
                {
                    "claim": "AI compute doubles every 6 months",
                    "evidence_excerpt": "Training compute doubled every 6 months since 2020",
                    "source": "ai_compute_2024.txt",
                    "publication_date": "2024-04-01",
                    "confidence": 0.9,
                }
            ],
            "contested_findings": [
                {
                    "topic": "renewable capacity growth 2023",
                    "versions": [
                        {
                            "claim": "IEA: 45% growth",
                            "evidence_excerpt": "Expanded by 45% in 2023",
                            "source": "iea_energy_2024.txt",
                            "publication_date": "2024-01-15",
                            "confidence": 0.9,
                        },
                        {
                            "claim": "IRENA: 38% growth",
                            "evidence_excerpt": "38% growth in 2023",
                            "source": "irena_energy_2024.txt",
                            "publication_date": "2024-03-22",
                            "confidence": 0.9,
                        },
                    ],
                    "notes": "Different methodologies: IEA includes smaller projects",
                }
            ],
        }

        mock_response = MagicMock()
        mock_response.content = [mock_tool_use]
        mock_client = MagicMock()
        mock_client.messages.create.return_value = mock_response
        mock_anthropic_cls.return_value = mock_client

        report = synthesize_findings(
            all_findings=findings,
            errors=[],
            original_query="renewable energy and AI trends",
            subagents_used=2,
        )

        # All 3 sources must appear
        assert "iea_energy_2024.txt" in report.sources_consulted
        assert "irena_energy_2024.txt" in report.sources_consulted
        assert "ai_compute_2024.txt" in report.sources_consulted

    @patch("synthesis.anthropic.Anthropic")
    def test_synthesis_well_established_findings_have_provenance(self, mock_anthropic_cls):
        """Every well_established finding must have all provenance fields."""
        from synthesis import synthesize_findings

        mock_tool_use = MagicMock()
        mock_tool_use.type = "tool_use"
        mock_tool_use.input = {
            "executive_summary": "Summary.",
            "well_established_findings": [
                {
                    "claim": "AI training costs exceed $100M for frontier models",
                    "evidence_excerpt": "Training costs for frontier models now exceed $100 million",
                    "source": "ai_compute_2024.txt",
                    "publication_date": "2024-04-01",
                    "confidence": 0.85,
                }
            ],
            "contested_findings": [],
        }
        mock_response = MagicMock()
        mock_response.content = [mock_tool_use]
        mock_client = MagicMock()
        mock_client.messages.create.return_value = mock_response
        mock_anthropic_cls.return_value = mock_client

        findings = [make_finding(source="ai_compute_2024.txt")]
        report = synthesize_findings(
            all_findings=findings,
            errors=[],
            original_query="AI compute costs",
            subagents_used=1,
        )

        for f in report.well_established_findings:
            assert f.claim, "Finding missing claim"
            assert f.evidence_excerpt, "Finding missing evidence_excerpt"
            assert f.source, "Finding missing source"
            assert f.publication_date, "Finding missing publication_date"
            assert 0.0 <= f.confidence <= 1.0, "Finding confidence out of range"


# ---------------------------------------------------------------------------
# Live test (LIVE_TEST=1 only)
# ---------------------------------------------------------------------------

@pytest.mark.skipif(
    not os.getenv("LIVE_TEST"),
    reason="Set LIVE_TEST=1 to run live API tests"
)
def test_live_document_analysis_provenance():
    """Live test: document_analysis subagent extracts findings with full provenance."""
    from subagents import run_document_analysis_subagent

    result = run_document_analysis_subagent(
        task_description="Extract key statistics about renewable energy capacity",
        context="Focus on growth percentages and total capacity figures",
        target_sources=["iea_energy_2024.txt", "irena_energy_2024.txt"],
    )

    assert result.success, f"Subagent failed: {result.error}"
    assert result.findings is not None
    assert len(result.findings.findings) > 0, "Expected at least one finding"

    for f in result.findings.findings:
        assert f.claim, f"Finding missing claim: {f}"
        assert f.evidence_excerpt, f"Finding missing evidence_excerpt: {f}"
        assert f.source, f"Finding missing source: {f}"
        assert f.publication_date, f"Finding missing publication_date: {f}"
        assert 0.0 <= f.confidence <= 1.0, f"Confidence out of range: {f.confidence}"

    print(f"\n✓ Extracted {len(result.findings.findings)} findings with full provenance")
    for f in result.findings.findings:
        print(f"  [{f.confidence:.0%}] {f.claim[:80]}")
        print(f"    Source: {f.source} | Date: {f.publication_date}")
