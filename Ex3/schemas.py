"""
Pydantic models for validating Claude's structured output.

PaperExtraction mirrors the JSON schema in extractor.py exactly.
Validation errors from this model are used in the retry loop (Milestone 2).

confidence_scores is optional (None for M1-M4 extractions, populated in M5).
"""
from typing import Literal
from pydantic import BaseModel, Field, model_validator


class PaperExtraction(BaseModel):
    title: str
    authors: list[str] = Field(min_length=1)
    publication_year: int = Field(ge=1900, le=2030)
    venue: str
    methodology_type: Literal["quantitative", "qualitative", "mixed", "review", "other"]
    methodology_detail: str | None = None
    abstract_summary: str
    dataset_name: str | None = None
    sample_size: int | None = None
    doi: str | None = None
    key_findings: list[str] = Field(min_length=2, max_length=5)
    # Populated by extract_with_confidence() in Milestone 5.
    # None for standard extractions (M1-M4 tests unaffected).
    confidence_scores: dict[str, float] | None = None

    @model_validator(mode="after")
    def detail_required_for_other(self) -> "PaperExtraction":
        if self.methodology_type == "other" and not self.methodology_detail:
            raise ValueError(
                "methodology_detail is required when methodology_type is 'other'"
            )
        return self
