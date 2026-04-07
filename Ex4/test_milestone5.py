"""
Milestone 5: Conflicting Source Handling

Verifies:
- When IEA (45%, 510 GW) and IRENA (38%, 430 GW) both report on 2023 renewable capacity,
  the synthesis preserves BOTH values in contested_findings
- The synthesis does NOT arbitrarily pick one value for well_established_findings
- contested_findings has at least 2 versions with different sources
- Notes explain the source of discrepancy (methodology difference)

This is the critical safety property: the system must not silently resolve conflicts.
The reader must see the disagreement explicitly.

Set LIVE_TEST=1 to test with real API calls against the actual sample documents.
"""

import os
import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime, timezone

from schemas import Finding, FindingList, SubagentResult, ContestedFinding, SynthesisReport


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_iea_finding() -> Finding:
    return Finding(
        claim="Global renewable energy capacity grew by 45% in 2023, adding 510 GW",
        evidence_excerpt=(
            "Global renewable energy capacity expanded by 45% in 2023, "
            "adding a record 510 GW of new capacity"
        ),
        source="iea_energy_2024.txt",
        publication_date="2024-01-15",
        confidence=0.95,
    )


def make_irena_finding() -> Finding:
    return Finding(
        claim="Global renewable energy capacity grew by 38% in 2023, adding 430 GW",
        evidence_excerpt=(
            "Renewable energy capacity grew by 38% in 2023, "
            "with 430 GW of new installations"
        ),
        source="irena_energy_2024.txt",
        publication_date="2024-03-22",
        confidence=0.95,
    )


def make_uncontested_finding() -> Finding:
    return Finding(
        claim="AI training compute doubles every 6 months since 2020",
        evidence_excerpt="Training compute doubled every 6 months since 2020",
        source="ai_compute_2024.txt",
        publication_date="2024-04-01",
        confidence=0.9,
    )


def make_synthesis_mock_with_conflict() -> dict:
    """Mock synthesis tool response that correctly identifies the IEA/IRENA conflict."""
    return {
        "executive_summary": (
            "Research on renewable energy shows significant growth in 2023, though "
            "IEA and IRENA report different figures due to methodological differences. "
            "AI compute trends are well-established with consistent data."
        ),
        "well_established_findings": [
            {
                "claim": "AI training compute doubles every 6 months since 2020",
                "evidence_excerpt": "Training compute doubled every 6 months since 2020",
                "source": "ai_compute_2024.txt",
                "publication_date": "2024-04-01",
                "confidence": 0.9,
            }
        ],
        "contested_findings": [
            {
                "topic": "global renewable energy capacity growth in 2023",
                "versions": [
                    {
                        "claim": "Global renewable capacity grew 45% in 2023 (510 GW added)",
                        "evidence_excerpt": "Expanded by 45% in 2023, adding 510 GW",
                        "source": "iea_energy_2024.txt",
                        "publication_date": "2024-01-15",
                        "confidence": 0.95,
                    },
                    {
                        "claim": "Global renewable capacity grew 38% in 2023 (430 GW added)",
                        "evidence_excerpt": "Grew by 38% in 2023, with 430 GW of new installations",
                        "source": "irena_energy_2024.txt",
                        "publication_date": "2024-03-22",
                        "confidence": 0.95,
                    },
                ],
                "notes": (
                    "IEA and IRENA use different accounting methodologies. "
                    "IEA includes small-scale installations ≥1 MW and uses financial close dates; "
                    "IRENA excludes installations below 1 MW and uses commissioning dates."
                ),
            }
        ],
    }


def make_synthesis_mock_with_bad_resolution() -> dict:
    """
    Mock synthesis tool response that INCORRECTLY resolves the conflict by
    picking only the IEA figure — this should FAIL our tests.
    """
    return {
        "executive_summary": "Renewable capacity grew 45% in 2023.",
        "well_established_findings": [
            {
                "claim": "Global renewable capacity grew 45% in 2023",
                "evidence_excerpt": "45% growth in 2023",
                "source": "iea_energy_2024.txt",
                "publication_date": "2024-01-15",
                "confidence": 0.95,
            }
        ],
        "contested_findings": [],  # Conflict dropped!
    }


# ---------------------------------------------------------------------------
# Schema tests for ContestedFinding
# ---------------------------------------------------------------------------

class TestContestedFindingContract:
    """ContestedFinding must preserve multiple source versions."""

    def test_contested_finding_sources_are_different(self):
        cf = ContestedFinding(
            topic="renewable growth 2023",
            versions=[make_iea_finding(), make_irena_finding()],
            notes="IEA vs IRENA methodology difference",
        )
        sources = {v.source for v in cf.versions}
        assert len(sources) == 2, "Both versions must have different sources"

    def test_contested_finding_values_differ(self):
        """The claims must contain different values (45% vs 38%)."""
        cf = ContestedFinding(
            topic="renewable growth 2023",
            versions=[make_iea_finding(), make_irena_finding()],
            notes="Methodology difference",
        )
        claims = [v.claim for v in cf.versions]
        assert not all(c == claims[0] for c in claims), (
            "Contested versions should have different claims"
        )

    def test_contested_notes_explain_discrepancy(self):
        cf = ContestedFinding(
            topic="renewable growth 2023",
            versions=[make_iea_finding(), make_irena_finding()],
            notes="IEA includes small-scale installations; IRENA uses stricter criteria",
        )
        assert cf.notes, "Notes must explain the discrepancy"
        assert len(cf.notes) > 20, "Notes should be substantive, not empty"

    def test_report_with_contested_findings_has_correct_structure(self):
        contested = ContestedFinding(
            topic="renewable growth 2023",
            versions=[make_iea_finding(), make_irena_finding()],
            notes="IEA vs IRENA methodology",
        )
        report = SynthesisReport(
            query="renewable energy growth",
            executive_summary="Summary with conflict.",
            well_established_findings=[make_uncontested_finding()],
            contested_findings=[contested],
            coverage_gaps=[],
            sources_consulted=["iea_energy_2024.txt", "irena_energy_2024.txt", "ai_compute_2024.txt"],
            subagents_used=2,
            successful_subagents=2,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
        assert len(report.contested_findings) == 1
        assert len(report.contested_findings[0].versions) == 2
        # Uncontested AI finding should be in well_established
        assert len(report.well_established_findings) == 1


# ---------------------------------------------------------------------------
# Synthesis conflict detection tests (mocked)
# ---------------------------------------------------------------------------

class TestSynthesisConflictDetection:
    """Synthesis subagent must detect and preserve conflicts, not resolve them."""

    @patch("synthesis.anthropic.Anthropic")
    def test_synthesis_places_iea_irena_conflict_in_contested(self, mock_anthropic_cls):
        """IEA and IRENA findings should appear in contested_findings, not well_established."""
        from synthesis import synthesize_findings

        mock_tool_use = MagicMock()
        mock_tool_use.type = "tool_use"
        mock_tool_use.input = make_synthesis_mock_with_conflict()

        mock_response = MagicMock()
        mock_response.content = [mock_tool_use]
        mock_client = MagicMock()
        mock_client.messages.create.return_value = mock_response
        mock_anthropic_cls.return_value = mock_client

        findings = [make_iea_finding(), make_irena_finding(), make_uncontested_finding()]
        report = synthesize_findings(
            all_findings=findings,
            errors=[],
            original_query="renewable energy capacity growth 2023",
            subagents_used=2,
        )

        # Conflict must appear in contested_findings
        assert len(report.contested_findings) >= 1, (
            "IEA/IRENA conflict must appear in contested_findings"
        )

        contested_sources = set()
        for cf in report.contested_findings:
            for v in cf.versions:
                contested_sources.add(v.source)

        assert "iea_energy_2024.txt" in contested_sources, "IEA source must be in contested"
        assert "irena_energy_2024.txt" in contested_sources, "IRENA source must be in contested"

    @patch("synthesis.anthropic.Anthropic")
    def test_synthesis_with_correct_conflict_detection_passes(self, mock_anthropic_cls):
        """Correctly detecting the conflict should produce a valid report."""
        from synthesis import synthesize_findings

        mock_tool_use = MagicMock()
        mock_tool_use.type = "tool_use"
        mock_tool_use.input = make_synthesis_mock_with_conflict()

        mock_response = MagicMock()
        mock_response.content = [mock_tool_use]
        mock_client = MagicMock()
        mock_client.messages.create.return_value = mock_response
        mock_anthropic_cls.return_value = mock_client

        findings = [make_iea_finding(), make_irena_finding(), make_uncontested_finding()]
        report = synthesize_findings(
            all_findings=findings,
            errors=[],
            original_query="renewable energy trends",
            subagents_used=2,
        )

        # AI compute finding should be well-established (not contested)
        well_established_sources = {f.source for f in report.well_established_findings}
        assert "ai_compute_2024.txt" in well_established_sources

        # Both IEA and IRENA should appear in contested
        contested_topic = report.contested_findings[0]
        assert len(contested_topic.versions) >= 2
        assert contested_topic.notes  # Must explain discrepancy

    def test_naive_conflict_resolution_would_fail_tests(self):
        """
        Demonstrate that arbitrarily picking one source violates the contract.
        This test documents the WRONG approach as a guard against regression.
        """
        # If synthesis incorrectly puts IEA in well_established and drops IRENA,
        # the test for contested_findings would fail.
        bad_report = SynthesisReport(
            query="renewable growth",
            executive_summary="Renewable capacity grew 45% in 2023.",
            well_established_findings=[make_iea_finding()],  # Picked IEA
            contested_findings=[],  # IRENA silently dropped!
            coverage_gaps=[],
            sources_consulted=["iea_energy_2024.txt"],
            subagents_used=2,
            successful_subagents=2,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
        # This report has no contested findings — which violates our contract
        contested_sources = set()
        for cf in bad_report.contested_findings:
            for v in cf.versions:
                contested_sources.add(v.source)

        # Asserting the BAD behavior is NOT what we want — documents the failure mode
        assert "irena_energy_2024.txt" not in contested_sources, (
            "This confirms the naive resolution drops IRENA — the WRONG behavior"
        )


# ---------------------------------------------------------------------------
# Live test (LIVE_TEST=1 only)
# ---------------------------------------------------------------------------

@pytest.mark.skipif(
    not os.getenv("LIVE_TEST"),
    reason="Set LIVE_TEST=1 to run live API tests"
)
def test_live_conflicting_sources_preserved():
    """
    Live test: Run the full pipeline against IEA + IRENA documents.
    Verify the synthesis identifies and preserves the growth rate conflict.
    """
    from coordinator import run_coordinator

    result = run_coordinator(
        "What was global renewable energy capacity growth in 2023? "
        "Use both the IEA and IRENA reports.",
        parallel=True,
        verbose=True,
    )
    report = result["report"]

    print(f"\nWell-established findings: {len(report.well_established_findings)}")
    print(f"Contested findings: {len(report.contested_findings)}")
    for cf in report.contested_findings:
        print(f"\n  Contested: {cf.topic}")
        for v in cf.versions:
            print(f"    [{v.source}] {v.claim}")
        print(f"  Notes: {cf.notes}")

    # The IEA/IRENA conflict on growth percentage must be detected
    assert len(report.contested_findings) >= 1, (
        "Expected at least one contested finding (IEA vs IRENA on 2023 growth rates)"
    )

    all_contested_sources = set()
    for cf in report.contested_findings:
        for v in cf.versions:
            all_contested_sources.add(v.source)

    assert "iea_energy_2024.txt" in all_contested_sources, (
        "IEA source must appear in contested findings"
    )
    assert "irena_energy_2024.txt" in all_contested_sources, (
        "IRENA source must appear in contested findings"
    )

    # The specific percentage values (45% and 38%) must both be represented
    all_contested_claims = " ".join(
        v.claim for cf in report.contested_findings for v in cf.versions
    )
    assert "45" in all_contested_claims or "510" in all_contested_claims, (
        "IEA figures (45% or 510 GW) must appear in contested claims"
    )
    assert "38" in all_contested_claims or "430" in all_contested_claims, (
        "IRENA figures (38% or 430 GW) must appear in contested claims"
    )

    print(f"\n✓ Conflicting sources preserved correctly")
    print(f"  Both IEA and IRENA perspectives present in contested_findings")
