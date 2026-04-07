"""
Coordinator agent for Ex4 Multi-Agent Research Pipeline.

The coordinator:
1. Accepts a research query
2. Calls Claude (sonnet) with a delegate_task tool
3. When Claude calls delegate_task, runs the appropriate subagent
4. Supports parallel execution (multiple tool calls in ONE coordinator response)
5. Collects all findings + errors, then runs synthesis

Key design: subagents receive their context EXPLICITLY in the prompt.
The coordinator does NOT rely on automatic context inheritance between turns.
"""

import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

import anthropic

from schemas import Finding, SubagentError, SubagentResult, SynthesisReport
from subagents import run_web_search_subagent, run_document_analysis_subagent
from synthesis import synthesize_findings

COORDINATOR_MODEL = "claude-sonnet-4-6"

# Available local research documents (coordinator tells Claude these exist)
AVAILABLE_DOCUMENTS = [
    "iea_energy_2024.txt",
    "irena_energy_2024.txt",
    "ai_compute_2024.txt",
]

COORDINATOR_SYSTEM = f"""You are a research coordinator. Your job is to break down a research query
into subtasks and delegate each to a specialized subagent using the delegate_task tool.

Available subagent types:
- "web_search": Searches online sources. Use for current events, recent statistics, news.
- "document_analysis": Analyzes local research documents. Use for deep analysis of known reports.

Available local documents for document_analysis:
{chr(10).join(f'  - {d}' for d in AVAILABLE_DOCUMENTS)}

Guidelines:
1. Break the query into 2+ distinct subtasks for different aspects of the question.
2. For comprehensive research, delegate to BOTH web_search AND document_analysis.
3. Emit MULTIPLE delegate_task calls in your FIRST response — this triggers parallel execution.
4. Pass relevant context to each subagent in the 'context' field.
5. After receiving all findings, summarize what was learned (the synthesis is handled separately).

IMPORTANT: Each subagent is isolated — it does NOT see your conversation history.
Pass all necessary context explicitly via 'task_description' and 'context' fields."""

DELEGATE_TASK_TOOL = {
    "name": "delegate_task",
    "description": (
        "Delegate a research subtask to a specialized subagent. "
        "The subagent receives ONLY what you provide here — no conversation history. "
        "Emit multiple delegate_task calls in one response to run subagents in parallel."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "agent_type": {
                "type": "string",
                "enum": ["web_search", "document_analysis"],
                "description": "Which specialized subagent to use",
            },
            "task_description": {
                "type": "string",
                "description": "Clear, self-contained description of what to research",
            },
            "context": {
                "type": "string",
                "description": "Additional context or constraints for the subagent",
            },
            "target_sources": {
                "type": "array",
                "items": {"type": "string"},
                "description": "For document_analysis: specific filenames to analyze",
            },
        },
        "required": ["agent_type", "task_description"],
    },
}


def _execute_subagent(
    tool_call,
    simulate_timeout_on_web_search: bool = False,
) -> tuple[str, SubagentResult]:
    """
    Execute a single delegate_task tool call and return (tool_use_id, SubagentResult).
    Runs in a thread when parallel=True.
    """
    args = tool_call.input
    agent_type = args["agent_type"]
    task = args["task_description"]
    context = args.get("context", "")
    sources = args.get("target_sources", [])

    if agent_type == "web_search":
        result = run_web_search_subagent(
            task_description=task,
            context=context,
            simulate_timeout_flag=simulate_timeout_on_web_search,
        )
    elif agent_type == "document_analysis":
        result = run_document_analysis_subagent(
            task_description=task,
            context=context,
            target_sources=sources if sources else None,
        )
    else:
        from error_handling import make_not_found_error
        result = make_not_found_error(f"Unknown agent type: {agent_type}")

    return tool_call.id, result


def run_coordinator(
    query: str,
    parallel: bool = True,
    simulate_timeout_on_web_search: bool = False,
    verbose: bool = False,
) -> dict:
    """
    Run the full coordinator → subagents → synthesis pipeline.

    Args:
        query: The research question to answer
        parallel: If True, multiple subagents run concurrently via ThreadPoolExecutor
        simulate_timeout_on_web_search: If True, web_search subagent will simulate a timeout
        verbose: If True, print progress to stdout

    Returns:
        {
            "report": SynthesisReport,
            "total_time_ms": float,
            "subagent_execution_time_ms": float,  # time spent in subagent calls
            "subagents_used": int,
            "successful_subagents": int,
        }
    """
    client = anthropic.Anthropic()
    messages = [{"role": "user", "content": query}]

    all_findings: list[Finding] = []
    all_errors: list[SubagentError] = []
    subagents_used = 0
    total_subagent_time_ms = 0.0

    pipeline_start = time.time()

    if verbose:
        print(f"\n[Coordinator] Starting research: {query!r}")

    # Coordinator loop
    while True:
        response = client.messages.create(
            model=COORDINATOR_MODEL,
            max_tokens=2048,
            system=COORDINATOR_SYSTEM,
            tools=[DELEGATE_TASK_TOOL],
            messages=messages,
        )

        # Append assistant turn to messages
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason == "end_turn":
            if verbose:
                text = next((b.text for b in response.content if hasattr(b, "text")), "")
                print(f"[Coordinator] Done delegating. Summary: {text[:200]}")
            break

        if response.stop_reason == "tool_use":
            tool_calls = [b for b in response.content if b.type == "tool_use"]
            subagents_used += len(tool_calls)

            if verbose:
                mode = "parallel" if (parallel and len(tool_calls) > 1) else "sequential"
                print(f"[Coordinator] Delegating {len(tool_calls)} task(s) [{mode}]:")
                for tc in tool_calls:
                    print(f"  → {tc.input['agent_type']}: {tc.input['task_description'][:80]}")

            subagent_start = time.time()

            # --- Parallel or sequential execution ---
            if parallel and len(tool_calls) > 1:
                results: dict[str, SubagentResult] = {}
                with ThreadPoolExecutor(max_workers=len(tool_calls)) as executor:
                    future_to_id = {
                        executor.submit(
                            _execute_subagent, tc, simulate_timeout_on_web_search
                        ): tc.id
                        for tc in tool_calls
                    }
                    for future in as_completed(future_to_id):
                        tc_id, result = future.result()
                        results[tc_id] = result
            else:
                results = {}
                for tc in tool_calls:
                    tc_id, result = _execute_subagent(tc, simulate_timeout_on_web_search)
                    results[tc_id] = result

            total_subagent_time_ms += (time.time() - subagent_start) * 1000

            # Collect findings and errors
            tool_results = []
            for tc in tool_calls:
                result = results[tc.id]
                if result.success:
                    all_findings.extend(result.findings.findings)
                    if verbose:
                        print(f"  ✓ {tc.input['agent_type']}: {len(result.findings.findings)} findings")
                else:
                    all_errors.append(result.error)
                    if verbose:
                        print(f"  ✗ {tc.input['agent_type']}: {result.error.failure_type} — {result.error.error_message[:80]}")

                # Return result to coordinator (structured JSON)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tc.id,
                    "content": json.dumps(result.model_dump()),
                })

            messages.append({"role": "user", "content": tool_results})

    # Run synthesis
    if verbose:
        print(f"[Synthesis] Combining {len(all_findings)} findings from {subagents_used - len(all_errors)} subagents...")

    report = synthesize_findings(
        all_findings=all_findings,
        errors=all_errors,
        original_query=query,
        subagents_used=subagents_used,
    )

    total_time_ms = (time.time() - pipeline_start) * 1000

    return {
        "report": report,
        "total_time_ms": total_time_ms,
        "subagent_execution_time_ms": total_subagent_time_ms,
        "subagents_used": subagents_used,
        "successful_subagents": subagents_used - len(all_errors),
    }


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def _print_report(report: SynthesisReport) -> None:
    print("\n" + "=" * 70)
    print("SYNTHESIS REPORT")
    print("=" * 70)
    print(f"Query: {report.query}")
    print(f"\nEXECUTIVE SUMMARY\n{report.executive_summary}")

    print(f"\nWELL-ESTABLISHED FINDINGS ({len(report.well_established_findings)})")
    for i, f in enumerate(report.well_established_findings, 1):
        print(f"  {i}. {f.claim}")
        print(f"     Source: {f.source} ({f.publication_date}) | Confidence: {f.confidence:.0%}")

    if report.contested_findings:
        print(f"\nCONTESTED FINDINGS ({len(report.contested_findings)})")
        for cf in report.contested_findings:
            print(f"  Topic: {cf.topic}")
            for v in cf.versions:
                print(f"    • {v.claim}  [{v.source}]")
            print(f"    Notes: {cf.notes}")

    if report.coverage_gaps:
        print(f"\nCOVERAGE GAPS")
        for gap in report.coverage_gaps:
            print(f"  ⚠ {gap}")

    print(f"\nSources: {', '.join(report.sources_consulted)}")
    print("=" * 70)


if __name__ == "__main__":
    import sys

    query = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else (
        "What are the latest statistics on global renewable energy capacity growth?"
    )

    result = run_coordinator(query, parallel=True, verbose=True)
    _print_report(result["report"])

    print(f"\nPipeline timing:")
    print(f"  Total time: {result['total_time_ms']:.0f}ms")
    print(f"  Subagent execution: {result['subagent_execution_time_ms']:.0f}ms")
    print(f"  Subagents: {result['successful_subagents']}/{result['subagents_used']} succeeded")
