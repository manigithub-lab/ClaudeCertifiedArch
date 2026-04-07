"""
Milestone 4: Error Propagation

Verifies:
- Simulated timeout returns SubagentResult(success=False, error=SubagentError)
- SubagentError includes: failure_type, attempted_query, error_message, timestamp
- Coordinator proceeds with partial results when one subagent fails
- Final SynthesisReport.coverage_gaps mentions the failed subagent's topic
- Successful subagent findings still appear in the final report

Scenario:
  web_search subagent → times out (simulate_timeout=True)
  document_analysis subagent → succeeds with findings
  Expected: report has document findings + coverage gap mentioning web search failure

Set LIVE_TEST=1 to run with real API calls.
"""

import os
import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime, timezone

from schemas import Finding, FindingList, SubagentResult, SubagentError, SynthesisReport
from error_handling import (
    make_timeout_error,
    make_not_found_error,
    make_parse_error,
    build_coverage_gaps,
    simulate_timeout,
)


# ---------------------------------------------------------------------------
# Error factory tests
# ---------------------------------------------------------------------------

class TestErrorFactories:
    """Verify error factories produce correctly structured SubagentResult objects."""

    def test_timeout_error_has_correct_failure_type(self):
        result = make_timeout_error("renewable energy stats")
        assert result.success is False
        assert result.error is not None
        assert result.error.failure_type == "timeout"
        assert result.error.attempted_query == "renewable energy stats"
        assert result.error.error_message
        assert result.error.timestamp

    def test_timeout_error_can_include_partial_results(self):
        partial = FindingList(
            findings=[Finding(
                claim="Partial finding before timeout",
                evidence_excerpt="Some data was found",
                source="partial_source.txt",
                publication_date="2024-01-01",
                confidence=0.6,
            )],
            agent_type="web_search",
            query="test",
        )
        result = make_timeout_error("test query", partial=partial)
        assert result.error.partial_results is not None
        assert len(result.error.partial_results.findings) == 1

    def test_not_found_error_has_correct_failure_type(self):
        result = make_not_found_error("obscure topic")
        assert result.success is False
        assert result.error.failure_type == "not_found"
        assert "obscure topic" in result.error.attempted_query

    def test_parse_error_includes_raw_response_snippet(self):
        result = make_parse_error("test query", "malformed json {{")
        assert result.success is False
        assert result.error.failure_type == "parse_error"
        assert "malformed json" in result.error.error_message

    def test_timeout_simulation_raises_timeout_error(self):
        with pytest.raises(TimeoutError):
            simulate_timeout(duration_seconds=0.01)


class TestCoverageGapBuilding:
    """Verify coverage gaps are built from error lists correctly."""

    def make_error(self, failure_type: str, query: str) -> SubagentError:
        return SubagentError(
            failure_type=failure_type,
            attempted_query=query,
            error_message=f"{failure_type} error occurred",
            timestamp=datetime.now(timezone.utc).isoformat(),
        )

    def test_timeout_error_generates_gap_mentioning_timeout(self):
        gaps = build_coverage_gaps([self.make_error("timeout", "web search for renewables")])
        assert len(gaps) == 1
        assert "timed out" in gaps[0].lower() or "timeout" in gaps[0].lower()

    def test_not_found_error_generates_gap(self):
        gaps = build_coverage_gaps([self.make_error("not_found", "obscure query")])
        assert len(gaps) == 1
        assert "obscure query" in gaps[0]

    def test_multiple_errors_generate_multiple_gaps(self):
        errors = [
            self.make_error("timeout", "web search"),
            self.make_error("not_found", "document search"),
        ]
        gaps = build_coverage_gaps(errors)
        assert len(gaps) == 2

    def test_empty_error_list_produces_no_gaps(self):
        gaps = build_coverage_gaps([])
        assert gaps == []


# ---------------------------------------------------------------------------
# Integration test: coordinator continues with partial results
# ---------------------------------------------------------------------------

class TestCoordinatorHandlesSubagentFailure:
    """Coordinator should proceed when one subagent fails, annotating coverage gaps."""

    def _make_tool_calls_response(self):
        tc_web = MagicMock()
        tc_web.type = "tool_use"
        tc_web.id = "tc_web"
        tc_web.name = "delegate_task"
        tc_web.input = {
            "agent_type": "web_search",
            "task_description": "Search for renewable energy statistics",
        }

        tc_doc = MagicMock()
        tc_doc.type = "tool_use"
        tc_doc.id = "tc_doc"
        tc_doc.name = "delegate_task"
        tc_doc.input = {
            "agent_type": "document_analysis",
            "task_description": "Analyze local energy documents",
            "target_sources": ["iea_energy_2024.txt"],
        }

        response = MagicMock()
        response.stop_reason = "tool_use"
        response.content = [tc_web, tc_doc]
        return response

    def _make_end_response(self):
        text = MagicMock()
        text.type = "text"
        text.text = "Research complete with partial results."
        resp = MagicMock()
        resp.stop_reason = "end_turn"
        resp.content = [text]
        return resp

    def _make_synthesis_with_gaps(self, gaps: list[str]) -> SynthesisReport:
        return SynthesisReport(
            query="test",
            executive_summary="Research completed with one subagent failure.",
            well_established_findings=[Finding(
                claim="Document-based finding",
                evidence_excerpt="Found in local document",
                source="iea_energy_2024.txt",
                publication_date="2024-01-15",
                confidence=0.85,
            )],
            contested_findings=[],
            coverage_gaps=gaps,
            sources_consulted=["iea_energy_2024.txt"],
            subagents_used=2,
            successful_subagents=1,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )

    @patch("coordinator.synthesize_findings")
    @patch("coordinator.run_document_analysis_subagent")
    @patch("coordinator.run_web_search_subagent")
    @patch("coordinator.anthropic.Anthropic")
    def test_coordinator_continues_after_web_search_timeout(
        self, mock_anthropic_cls, mock_web, mock_doc, mock_synth
    ):
        """When web_search times out, coordinator should use doc findings + note gap."""
        from coordinator import run_coordinator

        # web_search fails
        mock_web.return_value = make_timeout_error("renewable energy statistics")

        # document_analysis succeeds
        doc_findings = FindingList(
            findings=[Finding(
                claim="IEA: 510 GW added in 2023",
                evidence_excerpt="510 GW of new capacity added",
                source="iea_energy_2024.txt",
                publication_date="2024-01-15",
                confidence=0.9,
            )],
            agent_type="document_analysis",
            query="local energy documents",
        )
        mock_doc.return_value = SubagentResult(success=True, findings=doc_findings)

        # Synthesis returns report with coverage gap
        mock_synth.side_effect = lambda all_findings, errors, original_query, subagents_used: \
            self._make_synthesis_with_gaps(build_coverage_gaps(errors))

        mock_client = MagicMock()
        mock_client.messages.create.side_effect = [
            self._make_tool_calls_response(),
            self._make_end_response(),
        ]
        mock_anthropic_cls.return_value = mock_client

        result = run_coordinator(
            "What are global renewable energy statistics?",
            parallel=False,
        )
        report = result["report"]

        # Should have 1 successful subagent (doc analysis)
        assert result["successful_subagents"] == 1

        # Coverage gap from web search timeout must be present
        assert len(report.coverage_gaps) > 0, "Expected coverage gap from web search timeout"
        gap_text = " ".join(report.coverage_gaps).lower()
        assert "timeout" in gap_text or "timed out" in gap_text, (
            f"Coverage gap should mention timeout, got: {report.coverage_gaps}"
        )

        # Document findings should still be present
        assert len(report.well_established_findings) > 0, (
            "Should have findings from successful doc_analysis subagent"
        )

    @patch("coordinator.synthesize_findings")
    @patch("coordinator.run_document_analysis_subagent")
    @patch("coordinator.run_web_search_subagent")
    @patch("coordinator.anthropic.Anthropic")
    def test_coordinator_tracks_error_count(
        self, mock_anthropic_cls, mock_web, mock_doc, mock_synth
    ):
        """successful_subagents count should reflect actual successes."""
        from coordinator import run_coordinator

        mock_web.return_value = make_timeout_error("web query")
        doc_findings = FindingList(
            findings=[Finding(
                claim="Test",
                evidence_excerpt="test",
                source="doc.txt",
                publication_date="2024-01-01",
                confidence=0.8,
            )],
            agent_type="document_analysis",
            query="test",
        )
        mock_doc.return_value = SubagentResult(success=True, findings=doc_findings)
        mock_synth.return_value = self._make_synthesis_with_gaps(["web search gap"])

        mock_client = MagicMock()
        mock_client.messages.create.side_effect = [
            self._make_tool_calls_response(),
            self._make_end_response(),
        ]
        mock_anthropic_cls.return_value = mock_client

        result = run_coordinator("test", parallel=False)

        assert result["subagents_used"] == 2
        assert result["successful_subagents"] == 1


# ---------------------------------------------------------------------------
# Live test (LIVE_TEST=1 only)
# ---------------------------------------------------------------------------

@pytest.mark.skipif(
    not os.getenv("LIVE_TEST"),
    reason="Set LIVE_TEST=1 to run live API tests"
)
def test_live_timeout_simulation_and_recovery():
    """
    Live test: web_search with simulate_timeout=True should:
    1. Return SubagentResult(success=False)
    2. Have failure_type='timeout'
    3. The coordinator should proceed with doc analysis findings
    """
    from coordinator import run_coordinator

    result = run_coordinator(
        "What are global renewable energy statistics?",
        parallel=True,
        simulate_timeout_on_web_search=True,
        verbose=True,
    )
    report = result["report"]

    print(f"\nSubagents used: {result['subagents_used']}")
    print(f"Successful: {result['successful_subagents']}")
    print(f"Coverage gaps: {report.coverage_gaps}")

    # Web search timed out, so 1/2 subagents succeeded
    assert result["successful_subagents"] < result["subagents_used"], (
        "Expected at least one subagent to fail due to simulated timeout"
    )

    # Coverage gap must be noted
    assert len(report.coverage_gaps) > 0, (
        "Expected coverage gap from simulated web search timeout"
    )

    print(f"\n✓ Coordinator handled timeout gracefully")
    print(f"  Coverage gaps: {report.coverage_gaps}")
    print(f"  Findings from successful subagents: {len(report.well_established_findings)}")
