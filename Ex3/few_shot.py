"""
Few-shot examples for paper extraction.

Three examples that teach the patterns most likely to cause extraction errors:

1. Quantitative paper — baseline: shows correct types for all fields
2. Meta-analysis/review — KEY CASE: pooled n in the document ≠ this paper's sample_size
3. Informal preprint — KEY CASE: "No DOI assigned" means doi=null, never fabricate

The examples go into the system prompt via build_few_shot_system_prompt().
This is more reliable than adding example turns to the conversation because
it doesn't interfere with the tool_choice mechanism.
"""
import json

from extractor import TOOL_DEFINITION, SYSTEM_PROMPT, MODEL, client


FEW_SHOT_EXAMPLES = [
    # ─── Example 1: Well-structured quantitative paper ───────────────────────
    # Teaches: correct types (int year, list authors, int sample_size, string doi)
    {
        "document": """\
TITLE: Brief Mindfulness Intervention for Workplace Burnout
AUTHORS: Garcia AT, Nakamura Y, Chen LW
JOURNAL: Journal of Occupational Health Psychology, Vol 14(3), 2020
DOI: 10.1037/ocp0000245

METHODS: 96 employees were randomized to a 4-week mindfulness app (n=48) or
waitlist control (n=48). Primary outcome: Maslach Burnout Inventory scores.
DATASET: WorkMindful_2019 (available at osf.io/x3k9p)

RESULTS: Mindfulness group showed significant burnout reductions (Cohen's d = 0.62,
p < 0.001). Depersonalization and personal accomplishment also improved significantly.""",
        "extraction": {
            "title": "Brief Mindfulness Intervention for Workplace Burnout",
            "authors": ["Garcia, A.T.", "Nakamura, Y.", "Chen, L.W."],
            "publication_year": 2020,
            "venue": "Journal of Occupational Health Psychology",
            "methodology_type": "quantitative",
            "methodology_detail": None,
            "abstract_summary": "RCT of a 4-week mindfulness app for 96 employees. Found significant reductions in burnout (d=0.62).",
            "dataset_name": "WorkMindful_2019",
            "sample_size": 96,
            "doi": "10.1037/ocp0000245",
            "key_findings": [
                "Mindfulness intervention significantly reduced emotional exhaustion (d=0.62).",
                "Depersonalization and personal accomplishment also improved.",
            ],
        },
    },

    # ─── Example 2: Meta-analysis ────────────────────────────────────────────
    # Teaches: methodology='review', sample_size=null EVEN when pooled n appears in text
    {
        "document": """\
TITLE: Cognitive Training and Working Memory: A Meta-Analysis of 24 Studies
AUTHORS: Huang Q, Williams SA, Petrov DI
JOURNAL: Psychological Bulletin, 2021
DOI: 10.1037/bul0000332

ABSTRACT: This meta-analysis synthesized 24 RCTs (combined n=2,104 participants
across all original studies) examining working memory training. No new data was
collected. Random-effects meta-analysis using Hedges' g was applied.

RESULTS: Overall effect: g = 0.45 (95% CI: 0.31-0.59). Larger effects for older
adults (g = 0.61) vs younger adults (g = 0.38). No significant publication bias.""",
        "extraction": {
            "title": "Cognitive Training and Working Memory: A Meta-Analysis of 24 Studies",
            "authors": ["Huang, Q.", "Williams, S.A.", "Petrov, D.I."],
            "publication_year": 2021,
            "venue": "Psychological Bulletin",
            "methodology_type": "review",
            "methodology_detail": None,
            # IMPORTANT: meta-analyses synthesize others' work — no original dataset
            "abstract_summary": "Meta-analysis of 24 RCTs on working memory training. Found overall effect g=0.45, larger in older adults.",
            "dataset_name": None,
            # IMPORTANT: 2,104 are participants from the ORIGINAL 24 studies.
            # This review paper did not collect data from 2,104 participants.
            "sample_size": None,
            "doi": "10.1037/bul0000332",
            "key_findings": [
                "Overall effect of cognitive training on working memory: g=0.45.",
                "Larger effects in older adults (g=0.61) than younger adults (g=0.38).",
                "No significant publication bias detected.",
            ],
        },
    },

    # ─── Example 3: Informal preprint ────────────────────────────────────────
    # Teaches: doi=null when document explicitly states no DOI; authors always a list
    {
        "document": """\
TITLE: Zero-Shot Cross-Lingual Transfer with Efficient Adapter Modules
[PREPRINT — Under review at ACL 2023. Not peer reviewed. No DOI assigned.]
Written by: Suresh R, Kowalczyk M, Liu YF, Osei BA

Posted to arXiv: February 2023

ABSTRACT: We propose parameter-efficient adapters for zero-shot cross-lingual NLP
transfer. On XNLI (10 languages) and XCOPA benchmarks, our method matches full
fine-tuning performance using 94% fewer parameters.""",
        "extraction": {
            "title": "Zero-Shot Cross-Lingual Transfer with Efficient Adapter Modules",
            # IMPORTANT: parse "Written by: Suresh R, ..." into a proper list
            "authors": ["Suresh, R.", "Kowalczyk, M.", "Liu, Y.F.", "Osei, B.A."],
            "publication_year": 2023,
            "venue": "arXiv preprint",
            "methodology_type": "quantitative",
            "methodology_detail": None,
            "abstract_summary": "Adapter-based method for zero-shot cross-lingual NLP. Matches full fine-tuning with 94% fewer parameters.",
            "dataset_name": None,
            "sample_size": None,
            # IMPORTANT: document says "No DOI assigned" — return null, do not fabricate
            "doi": None,
            "key_findings": [
                "Adapter-based approach matches full fine-tuning on XNLI across 10 languages.",
                "Method uses 94% fewer parameters than full fine-tuning.",
            ],
        },
    },
]


def build_few_shot_system_prompt() -> str:
    """Return the system prompt with few-shot examples appended.

    Examples are formatted as document → expected extraction pairs.
    They are included in the system prompt (not as conversation turns) to
    avoid interfering with the tool_choice mechanism.
    """
    examples_block = "\n\nHere are correct extraction examples to guide you:\n"

    for i, ex in enumerate(FEW_SHOT_EXAMPLES, 1):
        examples_block += f"""
--- EXAMPLE {i} ---
Document:
{ex['document']}

Correct extract_paper_metadata output:
{json.dumps(ex['extraction'], indent=2)}
"""

    examples_block += (
        "\n--- END OF EXAMPLES ---\n"
        "Apply these patterns to the actual document provided by the user."
    )

    return SYSTEM_PROMPT + examples_block


def extract_paper_with_few_shot(document: str) -> dict:
    """Extract structured metadata using few-shot examples in the system prompt."""
    response = client.messages.create(
        model=MODEL,
        max_tokens=1024,
        system=build_few_shot_system_prompt(),
        tools=[TOOL_DEFINITION],
        tool_choice={"type": "tool", "name": "extract_paper_metadata"},
        messages=[{"role": "user", "content": document}],
    )

    for block in response.content:
        if block.type == "tool_use" and block.name == "extract_paper_metadata":
            return block.input

    raise RuntimeError(f"No tool call. stop_reason={response.stop_reason}")
