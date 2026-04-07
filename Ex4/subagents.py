"""
Subagent implementations for Ex4.

Each subagent:
1. Receives its task and context EXPLICITLY in the prompt (no coordinator history)
2. Uses Claude to extract structured Finding objects
3. Returns SubagentResult — either findings or a structured error
4. Adds an artificial delay to make parallel vs. sequential timing measurable

WebSearchSubagent: simulates web search using mock search result text
DocumentAnalysisSubagent: reads actual files from sample_research/
"""

import json
import os
import time
from pathlib import Path
from datetime import datetime, timezone

import anthropic

from schemas import Finding, FindingList, SubagentResult
from error_handling import make_timeout_error, make_not_found_error, make_parse_error, simulate_timeout

SUBAGENT_MODEL = "claude-haiku-4-5-20251001"
SAMPLE_RESEARCH_DIR = Path(__file__).parent / "sample_research"

# Artificial delay to make parallel-vs-sequential timing differences measurable
SUBAGENT_DELAY_MS = 500


# ---------------------------------------------------------------------------
# Mock search index: maps query keywords to realistic search result snippets
# ---------------------------------------------------------------------------

MOCK_SEARCH_INDEX = {
    "renewable energy": """
SEARCH RESULTS for "renewable energy capacity growth 2023"

Result 1 — Reuters, February 2024
Title: "Record 510 GW of renewable energy added in 2023, IEA says"
Snippet: The International Energy Agency reported that global renewable energy capacity
expanded by 45% in 2023, with 510 GW of new installations — a record. Solar PV led
growth at 320 GW. Total capacity now exceeds 3,400 GW.
URL: https://www.reuters.com/sustainability/record-renewables-2023-iea-2024-02-11/
Date: February 11, 2024

Result 2 — S&P Global, March 2024
Title: "IRENA pegs 2023 renewable additions at 430 GW"
Snippet: IRENA's rival tally puts 2023 global renewable additions at 430 GW (38% growth),
citing different methodology. IRENA excludes small-scale projects under 1 MW and uses
commissioning dates vs. IEA's financial close dates.
URL: https://www.spglobal.com/commodityinsights/irena-renewable-capacity-2024-03
Date: March 25, 2024

Result 3 — BloombergNEF, January 2024
Title: "Solar sets record in 2023 with 290 GW new capacity"
Snippet: Solar installations hit 290 GW in 2023 per BNEF tracking. Wind added 115 GW.
Total clean energy investment reached $1.77 trillion, first time exceeding fossil fuels 2:1.
URL: https://about.bnef.com/blog/clean-energy-investment-2023-record/
Date: January 26, 2024
""",
    "ai compute": """
SEARCH RESULTS for "AI compute trends training costs 2024"

Result 1 — MIT Technology Review, May 2024
Title: "AI training compute has doubled every 6 months since 2020"
Snippet: A new analysis shows training compute for frontier models doubles every 6 months,
4x faster than Moore's Law. GPT-4 used ~1e25 FLOPs and cost $78-100M to train.
URL: https://www.technologyreview.com/2024/05/ai-compute-doubling/
Date: May 3, 2024

Result 2 — The Verge, April 2024
Title: "Stanford AI Index: inference costs down 100x since 2021"
Snippet: Stanford HAI's annual report notes AI inference costs fell 100x over three years
due to better chips and software optimizations. Open-source models now within 15% of GPT-4.
URL: https://www.theverge.com/ai/2024/stanford-ai-index-report
Date: April 15, 2024
""",
    "default": """
SEARCH RESULTS

No highly relevant results found for this specific query. General results:

Result 1 — Wikipedia
General background information available but no specific recent data matching your query.
URL: https://en.wikipedia.org
Date: N/A
""",
}


def _get_mock_results(query: str) -> str:
    """Return mock search results based on query keywords."""
    query_lower = query.lower()
    if any(kw in query_lower for kw in ["renewable", "energy", "solar", "wind", "clean energy"]):
        return MOCK_SEARCH_INDEX["renewable energy"]
    if any(kw in query_lower for kw in ["ai", "compute", "model", "training", "llm", "machine learning"]):
        return MOCK_SEARCH_INDEX["ai compute"]
    return MOCK_SEARCH_INDEX["default"]


# ---------------------------------------------------------------------------
# Shared extraction tool schema used by both subagents
# ---------------------------------------------------------------------------

EXTRACTION_TOOL = {
    "name": "extract_findings",
    "description": (
        "Extract structured research findings from the provided source material. "
        "Each finding must have a specific factual claim, evidence from the source, "
        "and complete provenance information."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "findings": {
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
            }
        },
        "required": ["findings"],
    },
}


def _call_extraction_subagent(task_description: str, source_material: str, query: str) -> FindingList:
    """
    Call Claude (haiku) to extract structured findings from source material.
    This is the core of both subagents — they differ only in how they gather source_material.
    """
    client = anthropic.Anthropic()

    system_prompt = (
        "You are a research analyst. Extract factual claims from the provided source material. "
        "For each claim, include the specific evidence that supports it and full provenance. "
        "Only extract claims that are explicitly stated in the sources — do not infer or extrapolate. "
        "Set confidence based on how clearly the source states the claim (0.9+ = direct quote/stat, "
        "0.7 = paraphrase, 0.5 = implied)."
    )

    user_prompt = (
        f"Research task: {task_description}\n\n"
        f"SOURCE MATERIAL:\n{source_material}\n\n"
        "Extract all relevant findings using the extract_findings tool."
    )

    response = client.messages.create(
        model=SUBAGENT_MODEL,
        max_tokens=2048,
        system=system_prompt,
        tools=[EXTRACTION_TOOL],
        tool_choice={"type": "any"},
        messages=[{"role": "user", "content": user_prompt}],
    )

    # Find the tool_use block
    tool_use = next(
        (block for block in response.content if block.type == "tool_use"),
        None
    )
    if tool_use is None:
        raise ValueError("Subagent did not call extract_findings tool")

    raw_findings = tool_use.input.get("findings", [])
    findings = [Finding(**f) for f in raw_findings]

    return FindingList(
        findings=findings,
        agent_type="",  # caller fills this in
        query=query,
    )


# ---------------------------------------------------------------------------
# WebSearch Subagent
# ---------------------------------------------------------------------------

def run_web_search_subagent(
    task_description: str,
    context: str = "",
    simulate_timeout_flag: bool = False,
) -> SubagentResult:
    """
    Simulates a web search by using mock search result text as source material.
    Returns structured findings with provenance.

    Args:
        task_description: What to research
        context: Additional constraints or focus areas (passed explicitly by coordinator)
        simulate_timeout_flag: If True, simulates a timeout error (for M4 testing)
    """
    start = time.time()

    # Artificial delay — makes parallel vs. sequential timing measurable
    time.sleep(SUBAGENT_DELAY_MS / 1000)

    try:
        if simulate_timeout_flag:
            simulate_timeout(duration_seconds=0.1)

        mock_results = _get_mock_results(task_description)
        full_task = task_description
        if context:
            full_task = f"{task_description}\n\nAdditional context: {context}"

        finding_list = _call_extraction_subagent(full_task, mock_results, task_description)
        finding_list.agent_type = "web_search"
        finding_list.execution_time_ms = (time.time() - start) * 1000

        return SubagentResult(success=True, findings=finding_list)

    except TimeoutError:
        return make_timeout_error(task_description)
    except Exception as exc:
        return make_parse_error(task_description, str(exc))


# ---------------------------------------------------------------------------
# DocumentAnalysis Subagent
# ---------------------------------------------------------------------------

def run_document_analysis_subagent(
    task_description: str,
    context: str = "",
    target_sources: list[str] | None = None,
) -> SubagentResult:
    """
    Analyzes local documents from sample_research/.
    File contents are passed explicitly in the subagent prompt.

    Args:
        task_description: What to research
        context: Additional constraints (passed explicitly by coordinator)
        target_sources: List of filenames in sample_research/ to analyze.
                        If empty, analyzes all available documents.
    """
    start = time.time()

    # Artificial delay
    time.sleep(SUBAGENT_DELAY_MS / 1000)

    try:
        # Determine which files to read
        if target_sources:
            files_to_read = [SAMPLE_RESEARCH_DIR / f for f in target_sources]
        else:
            files_to_read = list(SAMPLE_RESEARCH_DIR.glob("*.txt"))

        if not files_to_read:
            return make_not_found_error(task_description)

        # Read all document contents — pass explicitly in prompt (no automatic inheritance)
        document_sections = []
        for path in files_to_read:
            if path.exists():
                content = path.read_text(encoding="utf-8")
                document_sections.append(f"--- Document: {path.name} ---\n{content}")

        if not document_sections:
            return make_not_found_error(task_description)

        source_material = "\n\n".join(document_sections)
        full_task = task_description
        if context:
            full_task = f"{task_description}\n\nAdditional context: {context}"

        finding_list = _call_extraction_subagent(full_task, source_material, task_description)
        finding_list.agent_type = "document_analysis"
        finding_list.execution_time_ms = (time.time() - start) * 1000

        return SubagentResult(success=True, findings=finding_list)

    except Exception as exc:
        return make_parse_error(task_description, str(exc))
