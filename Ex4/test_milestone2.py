"""
Milestone 2: Parallel Subagent Execution + Latency Measurement

Verifies:
- Coordinator emits multiple delegate_task calls in a single response
- Parallel execution is faster than sequential by ≥1.5x
- ThreadPoolExecutor is used for concurrent subagent dispatch

The artificial delay (SUBAGENT_DELAY_MS = 500ms) in subagents makes this measurable:
- Sequential: 2 × 500ms = ~1000ms
- Parallel:   max(500ms, 500ms) = ~500ms
- Expected speedup: ~2.0x

Set LIVE_TEST=1 to run with real API calls.
"""

import os
import time
import pytest
from unittest.mock import patch, MagicMock
from concurrent.futures import ThreadPoolExecutor

from schemas import FindingList, Finding, SubagentResult, SynthesisReport
from subagents import SUBAGENT_DELAY_MS


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_delayed_subagent_result(delay_ms: int = SUBAGENT_DELAY_MS) -> SubagentResult:
    """Simulates a subagent that actually sleeps to mimic I/O latency."""
    time.sleep(delay_ms / 1000)
    return SubagentResult(
        success=True,
        findings=FindingList(
            findings=[Finding(
                claim="Test finding",
                evidence_excerpt="Test evidence",
                source="test_source.txt",
                publication_date="2024-01-01",
                confidence=0.8,
            )],
            agent_type="web_search",
            query="test",
            execution_time_ms=float(delay_ms),
        ),
    )


def make_mock_synthesis() -> SynthesisReport:
    from datetime import datetime, timezone
    return SynthesisReport(
        query="test",
        executive_summary="Test summary.",
        well_established_findings=[],
        contested_findings=[],
        coverage_gaps=[],
        sources_consulted=[],
        subagents_used=2,
        successful_subagents=2,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


def build_two_tool_call_response() -> MagicMock:
    """Build a mock Claude response with TWO delegate_task tool calls."""
    tc1 = MagicMock()
    tc1.type = "tool_use"
    tc1.id = "tc_parallel_1"
    tc1.name = "delegate_task"
    tc1.input = {"agent_type": "web_search", "task_description": "Renewable energy trends"}

    tc2 = MagicMock()
    tc2.type = "tool_use"
    tc2.id = "tc_parallel_2"
    tc2.name = "delegate_task"
    tc2.input = {
        "agent_type": "document_analysis",
        "task_description": "Analyze energy documents",
        "target_sources": ["iea_energy_2024.txt"],
    }

    response = MagicMock()
    response.stop_reason = "tool_use"
    response.content = [tc1, tc2]
    return response


def build_end_response() -> MagicMock:
    text = MagicMock()
    text.type = "text"
    text.text = "Research complete."
    response = MagicMock()
    response.stop_reason = "end_turn"
    response.content = [text]
    return response


# ---------------------------------------------------------------------------
# Unit tests
# ---------------------------------------------------------------------------

class TestParallelDispatch:
    """Verify parallel execution via ThreadPoolExecutor."""

    def test_parallel_faster_than_sequential_with_real_delay(self):
        """
        Run two tasks with artificial 300ms delay each.
        Parallel should finish in ~300ms, sequential in ~600ms.
        """
        delay_ms = 300

        def slow_task(_):
            time.sleep(delay_ms / 1000)
            return "done"

        tasks = ["task_1", "task_2"]

        # Sequential
        seq_start = time.time()
        for t in tasks:
            slow_task(t)
        seq_time = (time.time() - seq_start) * 1000

        # Parallel
        par_start = time.time()
        with ThreadPoolExecutor(max_workers=len(tasks)) as executor:
            list(executor.map(slow_task, tasks))
        par_time = (time.time() - par_start) * 1000

        speedup = seq_time / par_time
        print(f"\nSequential: {seq_time:.0f}ms | Parallel: {par_time:.0f}ms | Speedup: {speedup:.1f}x")
        assert speedup >= 1.5, f"Expected ≥1.5x speedup, got {speedup:.2f}x"

    def test_coordinator_uses_threadpoolexecutor_for_parallel(self):
        """Verify the coordinator code uses ThreadPoolExecutor."""
        import inspect
        from coordinator import run_coordinator
        source = inspect.getsource(run_coordinator)
        assert "ThreadPoolExecutor" in source, (
            "run_coordinator should use ThreadPoolExecutor for parallel execution"
        )


class TestCoordinatorParallelMode:
    """Test coordinator in both parallel and sequential modes with mocked subagents."""

    def _setup_mocks(self, mock_anthropic_cls, mock_web, mock_doc, mock_synth, delay_ms=300):
        mock_web.side_effect = lambda **_: make_delayed_subagent_result(delay_ms)
        mock_doc.side_effect = lambda **_: make_delayed_subagent_result(delay_ms)
        mock_synth.return_value = make_mock_synthesis()

        mock_client = MagicMock()
        mock_client.messages.create.side_effect = [
            build_two_tool_call_response(),
            build_end_response(),
        ]
        mock_anthropic_cls.return_value = mock_client

    @patch("coordinator.synthesize_findings")
    @patch("coordinator.run_document_analysis_subagent")
    @patch("coordinator.run_web_search_subagent")
    @patch("coordinator.anthropic.Anthropic")
    def test_parallel_is_faster_than_sequential(
        self, mock_anthropic_cls, mock_web, mock_doc, mock_synth
    ):
        """With 2 subagents each taking 300ms, parallel should be ≥1.5x faster."""
        from coordinator import run_coordinator

        # Run sequential
        self._setup_mocks(mock_anthropic_cls, mock_web, mock_doc, mock_synth, delay_ms=300)
        seq_result = run_coordinator("test query", parallel=False)
        seq_time = seq_result["subagent_execution_time_ms"]

        # Reset mocks
        mock_client = MagicMock()
        mock_client.messages.create.side_effect = [
            build_two_tool_call_response(),
            build_end_response(),
        ]
        mock_anthropic_cls.return_value = mock_client
        mock_web.side_effect = lambda **_: make_delayed_subagent_result(300)
        mock_doc.side_effect = lambda **_: make_delayed_subagent_result(300)
        mock_synth.return_value = make_mock_synthesis()

        # Run parallel
        par_result = run_coordinator("test query", parallel=True)
        par_time = par_result["subagent_execution_time_ms"]

        speedup = seq_time / par_time if par_time > 0 else 0
        print(f"\nSequential: {seq_time:.0f}ms | Parallel: {par_time:.0f}ms | Speedup: {speedup:.1f}x")
        assert speedup >= 1.5, f"Expected ≥1.5x speedup, got {speedup:.2f}x"

    @patch("coordinator.synthesize_findings")
    @patch("coordinator.run_document_analysis_subagent")
    @patch("coordinator.run_web_search_subagent")
    @patch("coordinator.anthropic.Anthropic")
    def test_parallel_calls_both_subagents(
        self, mock_anthropic_cls, mock_web, mock_doc, mock_synth
    ):
        """In parallel mode, both subagents should be called."""
        from coordinator import run_coordinator

        self._setup_mocks(mock_anthropic_cls, mock_web, mock_doc, mock_synth, delay_ms=100)
        run_coordinator("test query", parallel=True)

        mock_web.assert_called_once()
        mock_doc.assert_called_once()

    @patch("coordinator.synthesize_findings")
    @patch("coordinator.run_document_analysis_subagent")
    @patch("coordinator.run_web_search_subagent")
    @patch("coordinator.anthropic.Anthropic")
    def test_result_includes_timing_metadata(
        self, mock_anthropic_cls, mock_web, mock_doc, mock_synth
    ):
        """Result dict must include timing fields."""
        from coordinator import run_coordinator

        self._setup_mocks(mock_anthropic_cls, mock_web, mock_doc, mock_synth, delay_ms=100)
        result = run_coordinator("test query", parallel=True)

        assert "total_time_ms" in result
        assert "subagent_execution_time_ms" in result
        assert result["total_time_ms"] > 0
        assert result["subagent_execution_time_ms"] > 0


class TestSubagentDelayConfiguration:
    """Verify subagent delay is configured for meaningful timing tests."""

    def test_subagent_delay_is_at_least_200ms(self):
        from subagents import SUBAGENT_DELAY_MS
        assert SUBAGENT_DELAY_MS >= 200, (
            f"SUBAGENT_DELAY_MS must be ≥200ms for timing tests to be meaningful, "
            f"got {SUBAGENT_DELAY_MS}ms"
        )


# ---------------------------------------------------------------------------
# Live test (LIVE_TEST=1 only)
# ---------------------------------------------------------------------------

@pytest.mark.skipif(
    not os.getenv("LIVE_TEST"),
    reason="Set LIVE_TEST=1 to run live API tests"
)
def test_live_parallel_speedup():
    """Live test: measure actual parallel vs sequential latency with real API calls."""
    from coordinator import run_coordinator

    query = "What are the current statistics on global renewable energy growth?"

    # Sequential run
    print("\nRunning sequential...")
    seq_result = run_coordinator(query, parallel=False, verbose=True)
    seq_time = seq_result["subagent_execution_time_ms"]

    # Parallel run
    print("\nRunning parallel...")
    par_result = run_coordinator(query, parallel=True, verbose=True)
    par_time = par_result["subagent_execution_time_ms"]

    speedup = seq_time / par_time if par_time > 0 else 0
    print(f"\nSequential subagent time: {seq_time:.0f}ms")
    print(f"Parallel subagent time:   {par_time:.0f}ms")
    print(f"Speedup:                  {speedup:.1f}x")

    assert speedup >= 1.5, f"Expected ≥1.5x speedup with parallel execution, got {speedup:.2f}x"
