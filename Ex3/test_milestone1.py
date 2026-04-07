"""
Milestone 1: Verify tool-based extraction and null handling.

Tests three papers designed to validate:
- paper_a: doi present, dataset named, sample_size integer, methodology 'quantitative'
- paper_b: doi is NULL (preprint — model must NOT fabricate a DOI)
- paper_c: sample_size NULL, methodology 'review', doi present (reviews can have DOIs)

Run from Ex3/ directory:
    python test_milestone1.py
"""
from pathlib import Path
from extractor import extract_paper

BASE_DIR = Path(__file__).parent


def print_extraction(result: dict) -> None:
    print(f"  title:          {result.get('title')}")
    print(f"  authors:        {result.get('authors')}")
    print(f"  year:           {result.get('publication_year')}")
    print(f"  venue:          {result.get('venue')}")
    print(f"  methodology:    {result.get('methodology_type')}")
    print(f"  doi:            {result.get('doi')}")
    print(f"  dataset:        {result.get('dataset_name')}")
    print(f"  sample_size:    {result.get('sample_size')}")
    print(f"  key_findings:")
    for finding in result.get("key_findings", []):
        print(f"    - {finding}")


def main():
    papers = {
        "paper_a": {
            "path": BASE_DIR / "sample_documents" / "paper_a.txt",
            "label": "Empirical study — DOI + dataset + sample_size expected",
        },
        "paper_b": {
            "path": BASE_DIR / "sample_documents" / "paper_b.txt",
            "label": "Preprint — doi must be NULL (no DOI assigned yet)",
        },
        "paper_c": {
            "path": BASE_DIR / "sample_documents" / "paper_c.txt",
            "label": "Systematic review — sample_size NULL, methodology 'review'",
        },
    }

    results = {}

    for paper_id, info in papers.items():
        print(f"\n{'=' * 60}")
        print(f"Extracting {paper_id}: {info['label']}")
        print("=" * 60)

        document = info["path"].read_text(encoding="utf-8")
        result = extract_paper(document)
        results[paper_id] = result
        print_extraction(result)

    # --- Verification Summary ---
    a = results["paper_a"]
    b = results["paper_b"]
    c = results["paper_c"]

    checks = [
        # paper_a: well-structured empirical paper
        ("paper_a — doi is present (not null)",
         a.get("doi") is not None),

        ("paper_a — doi is a string (not invented integer)",
         isinstance(a.get("doi"), str)),

        ("paper_a — sample_size is an integer (not a string)",
         isinstance(a.get("sample_size"), int)),

        ("paper_a — authors is a list",
         isinstance(a.get("authors"), list) and len(a.get("authors", [])) > 0),

        ("paper_a — publication_year is int (not '2023')",
         isinstance(a.get("publication_year"), int)),

        ("paper_a — dataset_name is present",
         a.get("dataset_name") is not None),

        # paper_b: preprint — the key hallucination test
        ("paper_b — doi is NULL [hallucination check]",
         b.get("doi") is None),

        ("paper_b — publication_year is int",
         isinstance(b.get("publication_year"), int)),

        # paper_c: systematic review
        ("paper_c — methodology_type is 'review'",
         c.get("methodology_type") == "review"),

        ("paper_c — sample_size is NULL (review collects no original data)",
         c.get("sample_size") is None),

        ("paper_c — dataset_name is NULL (review has no original dataset)",
         c.get("dataset_name") is None),

        ("paper_c — doi is present (review papers can have DOIs)",
         c.get("doi") is not None),
    ]

    print(f"\n\n{'=' * 60}")
    print("VERIFICATION SUMMARY")
    print("=" * 60)

    passed = 0
    for label, condition in checks:
        status = "OK  " if condition else "FAIL"
        print(f"  [{status}] {label}")
        if condition:
            passed += 1

    print(f"\n{passed}/{len(checks)} checks passed")

    if passed == len(checks):
        print("\nMilestone 1 complete.")
        print("Key insight: field descriptions in the schema, not just type constraints,")
        print("are what prevent the model from fabricating values like DOIs.")
    else:
        failed = [(label, cond) for label, cond in checks if not cond]
        print(f"\n{len(failed)} checks failed. Likely cause:")
        print("  - If doi check failed on paper_b: strengthen the doi field description")
        print("  - If type checks failed: update field descriptions to specify 'as an integer'")


if __name__ == "__main__":
    main()
