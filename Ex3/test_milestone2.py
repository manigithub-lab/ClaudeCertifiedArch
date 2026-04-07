"""
Milestone 2: Test the validation-retry loop.

Three parts:
  1. Unit tests — verify Pydantic catches known format errors
     (no API calls — tests the validator logic directly)

  2. Live retry test — run extract_with_retry on two tricky documents
     (these documents have format patterns that sometimes cause Claude to
     return wrong types — the retry loop handles them if they occur)

  3. Classification summary — show which errors are retryable vs not

Run from Ex3/ directory:
    python test_milestone2.py
"""
from pathlib import Path
from pydantic import ValidationError
from schemas import PaperExtraction
from validator import validate_extraction, extract_with_retry

BASE_DIR = Path(__file__).parent


def section(title: str) -> None:
    print(f"\n{'=' * 60}")
    print(title)
    print("=" * 60)


# ---------------------------------------------------------------
# Part 1: Unit tests — no API calls
# ---------------------------------------------------------------
def test_validator_unit_tests() -> int:
    section("PART 1: Unit Tests — Pydantic catches format errors")

    # Base valid extraction — all tests modify one field at a time
    base = {
        "title": "Example Study",
        "authors": ["Smith, J.", "Jones, K."],
        "publication_year": 2023,
        "venue": "Nature",
        "methodology_type": "quantitative",
        "methodology_detail": None,
        "abstract_summary": "A study about something important.",
        "dataset_name": None,
        "sample_size": 150,
        "doi": "10.1234/example.2023",
        "key_findings": ["Finding 1", "Finding 2"],
    }

    cases = [
        (
            "Valid extraction",
            {**base},
            True,
            "Baseline — all fields correct",
        ),
        (
            "Format error: publication_year as string",
            {**base, "publication_year": "2023"},
            False,
            "Claude sometimes returns year as '2023' (string) instead of 2023 (int)",
        ),
        (
            "Format error: authors as single string",
            {**base, "authors": "Smith, J. and Jones, K."},
            False,
            "Claude sometimes returns authors as one string instead of a list",
        ),
        (
            "Format error: sample_size with units",
            {**base, "sample_size": "150 participants"},
            False,
            "Claude sometimes includes units: '150 participants' instead of 150",
        ),
        (
            "Cross-field error: methodology='other' without detail",
            {**base, "methodology_type": "other", "methodology_detail": None},
            False,
            "Pydantic cross-field validator — 'other' requires methodology_detail",
        ),
        (
            "Null values valid for nullable fields",
            {**base, "doi": None, "dataset_name": None, "sample_size": None},
            True,
            "doi/dataset/sample_size may be null — this is CORRECT, not an error",
        ),
    ]

    passed = 0
    for label, data, should_pass, reason in cases:
        try:
            validate_extraction(data)
            actual_pass = True
            error_msg = None
        except ValidationError as e:
            actual_pass = False
            error_msg = "; ".join(
                f"'{'.'.join(str(loc) for loc in err['loc'])}': {err['msg']}"
                for err in e.errors()
            )

        outcome_ok = actual_pass == should_pass
        status = "OK  " if outcome_ok else "FAIL"
        if outcome_ok:
            passed += 1

        print(f"\n  [{status}] {label}")
        print(f"         {reason}")
        if error_msg:
            print(f"         Error: {error_msg}")

    print(f"\n  {passed}/{len(cases)} unit tests passed")
    return passed


# ---------------------------------------------------------------
# Part 2: Live retry test — API calls
# ---------------------------------------------------------------
def test_retry_on_tricky_documents():
    section("PART 2: Live Retry — Tricky Documents")

    tricky = [
        (
            "tricky_a",
            BASE_DIR / "test_documents" / "tricky_a.txt",
            "Authors in 'Surname Initial' format, multiple date references",
        ),
        (
            "tricky_b",
            BASE_DIR / "test_documents" / "tricky_b.txt",
            "Authors with titles (Dr./Prof.), sample size as 'n=187 students'",
        ),
    ]

    for doc_id, path, description in tricky:
        print(f"\n  {doc_id}: {description}")
        document = path.read_text(encoding="utf-8")

        result, stats = extract_with_retry(document, max_retries=2, verbose=True)

        if stats.errors_seen:
            print(f"    Format errors caught by Pydantic (retried):")
            for err in stats.errors_seen:
                print(f"      - {err}")
        else:
            print(f"    No format errors — first attempt passed validation")

        print(f"    Attempts: {stats.attempts}  |  Status: {stats.final_status}")

        if result:
            print(f"    title:       {result.title[:60]}")
            year_type = type(result.publication_year).__name__
            print(f"    year:        {result.publication_year} ({year_type})")
            print(f"    authors:     {result.authors}")
            size_type = type(result.sample_size).__name__ if result.sample_size is not None else "NoneType"
            print(f"    sample_size: {result.sample_size} ({size_type})")
        else:
            print(f"    Result: None — all retries exhausted")


# ---------------------------------------------------------------
# Part 3: Summary
# ---------------------------------------------------------------
def show_key_distinction():
    section("PART 3: Retryable vs Non-Retryable Errors")

    print("""
  RETRYABLE — format error (Claude has the data, wrong type/structure):
    publication_year: "2023"     → retry prompt: "field 'year': must be int"
    authors: "A, B and C"        → retry prompt: "field 'authors': must be list"
    sample_size: "200 patients"  → retry prompt: "field 'sample_size': must be int"

    The data is in the document. Claude sees the Pydantic error and fixes the type.

  NOT RETRYABLE — absent data (document doesn't contain the information):
    doi: null                    → valid! preprint has no DOI
    sample_size: null            → valid! review paper has no participants
    doi: "10.1234/xxx" (invented)→ hallucination — retry produces another guess

    Pydantic ACCEPTS null for Optional fields → no retry triggered.
    Hallucinated values PASS Pydantic (they're the right type!) → undetectable here.
    → Milestone 5 addresses hallucination detection via confidence scores.
    """)


def main():
    unit_passed = test_validator_unit_tests()
    test_retry_on_tricky_documents()
    show_key_distinction()

    print(f"\n{'=' * 60}")
    print("Milestone 2 complete.")
    print("Key insight: retry fixes format errors because the data exists in the doc.")
    print("Retry cannot fix absent data — and it cannot detect hallucinations (M5 does).")


if __name__ == "__main__":
    main()
