"""
Milestone 1: Coordinator + Basic Delegation

Verifies:
- Coordinator delegates to at least one subagent using delegate_task
- Subagent receives its task description (not coordinator history)
- SubagentResult is returned with structured findings
- Each finding has all required provenance fields

Set LIVE_TEST=1 to run against the real Anthropic API.
Without LIVE_TEST, tests use mock subagent responses.
"""

import os
import pytest
from unittest.mock import patch, MagicMock

from schemas import Finding, FindingList, SubagentResult, SynthesisReport
from coordinator import run_coordinator


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_mock_finding(**overrides) -> Finding:
    defaults = {
        "claim": "Global renewable capacity grew in 2023",
        "evidence_excerpt": "Renewable energy expanded by 45% in 2023",
        "source": "iea_energy_2024.txt",
        "publication_date": "2024-01-15",
        "confidence": 0.9,
    }
    defaults.update(overrides)
    return Finding(**defaults)


def make_mock_subagent_result(n_findings: int = 2) -> SubagentResult:
    findings = [make_mock_finding(claim=f"Finding {i}") for i in range(n_findings)]
    return SubagentResult(
        success=True,
        findings=FindingList(
            findings=findings,
            agent_type="web_search",
            query="test query",
            execution_time_ms=250.0,
        ),
    )


def make_mock_synthesis_report(query: str, findings: list) -> SynthesisReport:
    from datetime import datetime, timezone
    return SynthesisReport(
        query=query,
        executive_summary="Mock synthesis of research findings.",
        well_established_findings=findings[:2] if len(findings) >= 2 else findings,
        contested_findings=[],
        coverage_gaps=[],
        sources_consulted=list({f.source for f in findings}),
        subagents_used=2,
        successful_subagents=2,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


# ---------------------------------------------------------------------------
# Unit tests (mocked, no API calls)
# ---------------------------------------------------------------------------

class TestDelegationStructure:
    """Verify the coordinator tool schema and delegation contract."""

    def test_delegate_task_tool_has_required_fields(self):
        from coordinator import DELEGATE_TASK_TOOL
        schema = DELEGATE_TASK_TOOL["input_schema"]["properties"]
        assert "agent_type" in schema
        assert "task_description" in schema
        assert "context" in schema
        assert "target_sources" in schema

    def test_delegate_task_requires_agent_type_and_task(self):
        from coordinator import DELEGATE_TASK_TOOL
        required = DELEGATE_TASK_TOOL["input_schema"]["required"]
        assert "agent_type" in required
        assert "task_description" in required

    def test_agent_type_enum_includes_both_subagent_types(self):
        from coordinator import DELEGATE_TASK_TOOL
        enum_vals = DELEGATE_TASK_TOOL["input_schema"]["properties"]["agent_type"]["enum"]
        assert "web_search" in enum_vals
        assert "document_analysis" in enum_vals

    def test_coordinator_uses_correct_model(self):
        from coordinator import COORDINATOR_MODEL
        assert "sonnet" in COORDINATOR_MODEL or "opus" in COORDINATOR_MODEL, (
            f"Coordinator should use a capable model, got: {COORDINATOR_MODEL}"
        )


class TestSubagentContract:
    """Verify subagents return correct SubagentResult structure."""

    def test_successful_result_has_findings(self):
        result = make_mock_subagent_result(n_findings=3)
        assert result.success is True
        assert result.findings is not None
        assert len(result.findings.findings) == 3
        assert result.error is None

    def test_finding_has_all_provenance_fields(self):
        finding = make_mock_finding()
        assert finding.claim
        assert finding.evidence_excerpt
        assert finding.source
        assert finding.publication_date
        assert 0.0 <= finding.confidence <= 1.0

    def test_subagent_result_validates_success_requires_findings(self):
        with pytest.raises(Exception):
            SubagentResult(success=True, findings=None)

    def test_subagent_result_validates_failure_requires_error(self):
        with pytest.raises(Exception):
            SubagentResult(success=False, error=None)


class TestCoordinatorWithMocks:
    """Integration test with mocked subagents and synthesis."""

    @patch("coordinator.synthesize_findings")
    @patch("coordinator.run_document_analysis_subagent")
    @patch("coordinator.run_web_search_subagent")
    @patch("coordinator.anthropic.Anthropic")
    def test_coordinator_delegates_and_collects_findings(
        self,
        mock_anthropic_cls,
        mock_web_search,
        mock_doc_analysis,
        mock_synthesis,
    ):
        """Coordinator should call subagents and pass findings to synthesis."""
        from anthropic.types import Message, ToolUseBlock, TextBlock
        import anthropic as anthropic_module

        # Mock the web_search subagent
        mock_web_search.return_value = make_mock_subagent_result(n_findings=2)
        mock_doc_analysis.return_value = make_mock_subagent_result(n_findings=2)

        # Mock synthesis
        mock_synthesis.return_value = make_mock_synthesis_report(
            "test query",
            make_mock_subagent_result(2).findings.findings
        )

        # Build mock Claude responses:
        # Turn 1: Claude emits two delegate_task tool calls
        tool_call_web = MagicMock()
        tool_call_web.type = "tool_use"
        tool_call_web.id = "tool_1"
        tool_call_web.name = "delegate_task"
        tool_call_web.input = {
            "agent_type": "web_search",
            "task_description": "Search for renewable energy trends",
            "context": "",
        }

        tool_call_doc = MagicMock()
        tool_call_doc.type = "tool_use"
        tool_call_doc.id = "tool_2"
        tool_call_doc.name = "delegate_task"
        tool_call_doc.input = {
            "agent_type": "document_analysis",
            "task_description": "Analyze local energy documents",
            "context": "",
            "target_sources": ["iea_energy_2024.txt"],
        }

        first_response = MagicMock()
        first_response.stop_reason = "tool_use"
        first_response.content = [tool_call_web, tool_call_doc]

        # Turn 2: Claude ends with a summary
        end_text = MagicMock()
        end_text.type = "text"
        end_text.text = "Research complete. Found findings from both subagents."
        second_response = MagicMock()
        second_response.stop_reason = "end_turn"
        second_response.content = [end_text]

        mock_client = MagicMock()
        mock_client.messages.create.side_effect = [first_response, second_response]
        mock_anthropic_cls.return_value = mock_client

        result = run_coordinator("test query", parallel=False)

        # Coordinator should have called both subagents
        mock_web_search.assert_called_once()
        mock_doc_analysis.assert_called_once()

        # Synthesis should have been called with combined findings
        mock_synthesis.assert_called_once()
        synthesis_call_args = mock_synthesis.call_args
        assert len(synthesis_call_args.kwargs["all_findings"]) == 4  # 2 + 2

        assert "report" in result
        assert isinstance(result["report"], SynthesisReport)

    @patch("coordinator.synthesize_findings")
    @patch("coordinator.run_web_search_subagent")
    @patch("coordinator.anthropic.Anthropic")
    def test_subagent_receives_explicit_context(
        self,
        mock_anthropic_cls,
        mock_web_search,
        mock_synthesis,
    ):
        """Verify the coordinator passes context explicitly to the subagent."""
        mock_web_search.return_value = make_mock_subagent_result()
        mock_synthesis.return_value = make_mock_synthesis_report(
            "test", make_mock_subagent_result().findings.findings
        )

        tool_call = MagicMock()
        tool_call.type = "tool_use"
        tool_call.id = "tc_1"
        tool_call.name = "delegate_task"
        tool_call.input = {
            "agent_type": "web_search",
            "task_description": "Specific renewable energy research",
            "context": "Focus on offshore wind developments in Europe",
        }

        first_response = MagicMock()
        first_response.stop_reason = "tool_use"
        first_response.content = [tool_call]

        end_text = MagicMock()
        end_text.type = "text"
        end_text.text = "Done."
        second_response = MagicMock()
        second_response.stop_reason = "end_turn"
        second_response.content = [end_text]

        mock_client = MagicMock()
        mock_client.messages.create.side_effect = [first_response, second_response]
        mock_anthropic_cls.return_value = mock_client

        run_coordinator("test query")

        # Check that run_web_search_subagent received the context
        call_kwargs = mock_web_search.call_args
        assert call_kwargs.kwargs.get("context") == "Focus on offshore wind developments in Europe" or \
               (call_kwargs.args and "Focus on offshore wind" in str(call_kwargs.args))


# ---------------------------------------------------------------------------
# Live test (only runs when LIVE_TEST=1)
# ---------------------------------------------------------------------------

@pytest.mark.skipif(
    not os.getenv("LIVE_TEST"),
    reason="Set LIVE_TEST=1 to run live API tests"
)
def test_live_coordinator_delegates_to_subagents():
    """Live test: coordinator makes real API calls and delegates to subagents."""
    result = run_coordinator(
        "What are the key trends in renewable energy capacity growth?",
        parallel=True,
        verbose=True,
    )
    report = result["report"]

    assert report.query
    assert report.executive_summary
    assert len(report.well_established_findings) > 0, "Expected at least one finding"
    assert result["subagents_used"] >= 1

    # Each finding must have all provenance fields
    for finding in report.well_established_findings:
        assert finding.claim, "Finding missing claim"
        assert finding.evidence_excerpt, "Finding missing evidence_excerpt"
        assert finding.source, "Finding missing source"
        assert finding.publication_date, "Finding missing publication_date"
        assert 0.0 <= finding.confidence <= 1.0, "Finding confidence out of range"

    print(f"\n✓ {result['subagents_used']} subagents used, "
          f"{len(report.well_established_findings)} findings gathered")
