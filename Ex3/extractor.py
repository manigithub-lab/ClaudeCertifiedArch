"""
Core extraction module using tool_use as a structured output mechanism.

The key pattern: define a tool with a JSON schema, force Claude to call it,
receive guaranteed structured JSON back. The tool is never actually executed —
it's a schema trick to get typed, validated output.
"""
import anthropic

client = anthropic.Anthropic()
MODEL = "claude-haiku-4-5-20251001"

# The extraction "tool" — not a real tool, but a schema Claude must fill in.
#
# Design decisions:
# 1. All nullable fields are in the `required` list — forces explicit null
#    rather than omission. Omission vs null are indistinguishable otherwise.
# 2. Field descriptions are the primary hallucination prevention mechanism.
#    "Do NOT fabricate" in the description is what stops the model.
# 3. The enum + "other" + detail pattern handles extensible categorical fields.
TOOL_DEFINITION = {
    "name": "extract_paper_metadata",
    "description": (
        "Extract structured metadata from a research paper or article. "
        "Call this tool exactly once with all fields populated according to "
        "what is present in the source document."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "title": {
                "type": "string",
                "description": "Full title of the paper exactly as stated."
            },
            "authors": {
                "type": "array",
                "items": {"type": "string"},
                "description": (
                    "List of author names, each as a separate string "
                    "(e.g., ['Martinez, J.K.', 'Thompson, D.R.']). "
                    "Always a list, even for a single author."
                ),
                "minItems": 1
            },
            "publication_year": {
                "type": "integer",
                "description": "Year of publication as an integer (e.g., 2023, not the string '2023').",
                "minimum": 1900,
                "maximum": 2030
            },
            "venue": {
                "type": "string",
                "description": "Name of the journal, conference, or publication venue."
            },
            "methodology_type": {
                "type": "string",
                "enum": ["quantitative", "qualitative", "mixed", "review", "other"],
                "description": (
                    "Type of research methodology. "
                    "Use 'review' for literature reviews and meta-analyses that synthesize "
                    "existing work without collecting original data. "
                    "Use 'quantitative' for studies with numerical measurements or statistical analysis. "
                    "Use 'qualitative' for interviews, case studies, or thematic analysis. "
                    "Use 'mixed' for studies combining quantitative and qualitative approaches. "
                    "Use 'other' only when none of the above apply — requires methodology_detail."
                )
            },
            "methodology_detail": {
                "type": ["string", "null"],
                "description": (
                    "Required when methodology_type is 'other' — briefly describe the methodology. "
                    "Null for all other methodology types."
                )
            },
            "abstract_summary": {
                "type": "string",
                "description": "1-3 sentence summary of what the paper studies and what it found."
            },
            "dataset_name": {
                "type": ["string", "null"],
                "description": (
                    "Name of the primary dataset used or collected, if explicitly named in the document. "
                    "Null if this is a review paper (reviews synthesize others' data). "
                    "Null if no specific named dataset is mentioned."
                )
            },
            "sample_size": {
                "type": ["integer", "null"],
                "description": (
                    "Total number of participants, subjects, or observations, as an integer. "
                    "Null if this is a review or survey paper. "
                    "Null if no sample size is explicitly stated in the document. "
                    "Do NOT estimate or infer — only return a value explicitly stated."
                )
            },
            "doi": {
                "type": ["string", "null"],
                "description": (
                    "Digital Object Identifier if explicitly present in the document "
                    "(e.g., '10.1016/j.example.2023.001'). "
                    "Null if not present in the document. "
                    "Do NOT fabricate or guess a DOI."
                )
            },
            "key_findings": {
                "type": "array",
                "items": {"type": "string"},
                "description": "2 to 5 key findings or contributions, each as a brief sentence.",
                "minItems": 2,
                "maxItems": 5
            }
        },
        "required": [
            "title", "authors", "publication_year", "venue",
            "methodology_type", "methodology_detail",
            "abstract_summary", "dataset_name", "sample_size",
            "doi", "key_findings"
        ]
    }
}

SYSTEM_PROMPT = """\
You are a research paper metadata extraction assistant.

When given a research paper or article, call the extract_paper_metadata tool exactly once.
Populate every field based solely on information present in the document.

Key rules:
- Nullable fields (doi, dataset_name, sample_size, methodology_detail): return null when the
  information is NOT present in the document. Never invent or estimate values.
- publication_year and sample_size: always return integers, not strings.
- authors: always return a list of strings, even for a single author.
- methodology_type 'review': use this for literature reviews and meta-analyses.
  Review papers typically have no sample_size and no dataset_name.
"""


def extract_paper(document: str) -> dict:
    """Extract structured metadata from a research paper using tool_use.

    Returns the raw dict from Claude's tool call.
    Use schemas.PaperExtraction to validate the result (see Milestone 2).
    """
    response = client.messages.create(
        model=MODEL,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        tools=[TOOL_DEFINITION],
        tool_choice={"type": "tool", "name": "extract_paper_metadata"},
        messages=[{"role": "user", "content": document}]
    )

    for block in response.content:
        if block.type == "tool_use" and block.name == "extract_paper_metadata":
            return block.input

    raise RuntimeError(
        f"Model did not call extract_paper_metadata. stop_reason={response.stop_reason}"
    )
