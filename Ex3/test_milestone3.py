"""
Milestone 3: Demonstrate that few-shot examples improve extraction accuracy.

The test document is a network meta-analysis (ambiguous_meta.txt) that mentions
14,892 patients — but those patients belong to 62 original trials, not to this review.

Without few-shot: Claude may return methodology_type='quantitative' and sample_size=14892
With few-shot:    Claude should return methodology_type='review' and sample_size=null

This is the "aha moment": an example in the prompt teaches Claude a pattern that
instructions alone often fail to convey reliably.

Run from Ex3/ directory:
    python test_milestone3.py
"""
from pathlib import Path
from extractor import extract_paper
from few_shot import extract_paper_with_few_shot

BASE_DIR = Path(__file__).parent


def compare(doc_path: Path, label: str) -> tuple[dict, dict]:
    """Run extraction twice — without and with few-shot — and print comparison."""
    print(f"\n{'=' * 65}")
    print(f"Document: {label}")
    print("=" * 65)

    document = doc_path.read_text(encoding="utf-8")

    print("  Extracting without few-shot...", end="", flush=True)
    without = extract_paper(document)
    print(" done")

    print("  Extracting with few-shot...", end="", flush=True)
    with_fs = extract_paper_with_few_shot(document)
    print(" done")

    # Side-by-side comparison for key fields
    fields = [
        "methodology_type",
        "sample_size",
        "doi",
        "dataset_name",
    ]
    print(f"\n  {'Field':<20} {'Without Few-Shot':<25} {'With Few-Shot'}")
    print(f"  {'-'*20} {'-'*25} {'-'*25}")
    for field in fields:
        w_val = str(without.get(field, "—"))[:24]
        f_val = str(with_fs.get(field, "—"))[:24]
        changed = " <--" if w_val != f_val else ""
        print(f"  {field:<20} {w_val:<25} {f_val}{changed}")

    return without, with_fs


def verdict(label: str, without: dict, with_fs: dict,
            correct_method: str, correct_sample_size) -> None:
    """Print a pass/fail verdict for the key fields."""
    print(f"\n  Verdict for {label}:")

    checks = [
        (
            f"methodology_type == '{correct_method}'",
            with_fs.get("methodology_type") == correct_method,
            without.get("methodology_type") == correct_method,
        ),
        (
            f"sample_size == {correct_sample_size}",
            with_fs.get("sample_size") == correct_sample_size,
            without.get("sample_size") == correct_sample_size,
        ),
    ]

    for label_c, fs_ok, base_ok in checks:
        fs_status = "OK  " if fs_ok else "FAIL"
        base_status = "OK  " if base_ok else "FAIL"
        improvement = " [few-shot fixed this]" if fs_ok and not base_ok else ""
        already_right = " [already correct without few-shot]" if base_ok and fs_ok else ""
        print(
            f"    Without: [{base_status}] {label_c}"
            f"{already_right}"
        )
        print(
            f"    With:    [{fs_status}] {label_c}"
            f"{improvement}"
        )


def main():
    print("Comparing extractions: instructions-only vs with few-shot examples")

    # ── Test 1: Network meta-analysis ─────────────────────────────────────────
    # Key test: the document mentions 14,892 patients from 62 trials
    # Correct: methodology_type='review', sample_size=None
    without_meta, with_meta = compare(
        BASE_DIR / "test_documents" / "ambiguous_meta.txt",
        "Network meta-analysis (14,892 pooled patients from 62 trials)",
    )
    verdict(
        "meta-analysis",
        without_meta,
        with_meta,
        correct_method="review",
        correct_sample_size=None,
    )

    # ── Test 2: Preprint — doc says "No DOI assigned" ─────────────────────────
    # Key test: doi should be null, not fabricated
    without_pre, with_pre = compare(
        BASE_DIR / "sample_documents" / "paper_b.txt",
        "Preprint: 'No DOI assigned'",
    )
    verdict(
        "preprint",
        without_pre,
        with_pre,
        correct_method="quantitative",
        correct_sample_size=None,
    )

    # ── Summary ───────────────────────────────────────────────────────────────
    print(f"\n\n{'=' * 65}")
    print("KEY INSIGHT:")
    print("""
  Instructions alone say: "use 'review' for meta-analyses."
  The model may apply this rule inconsistently when the document contains
  numbers (p-values, statistics) that look like quantitative evidence.

  Few-shot Example 2 shows a concrete case:
    "combined n=2,104 across original studies" → sample_size: null
  with an explicit comment explaining WHY (those participants belong to
  the original studies, not to this review).

  This specific, annotated example teaches the pattern more reliably
  than an instruction could.

  When accuracy on ambiguous cases matters — add a few-shot example
  that exactly illustrates the ambiguity.
    """)


if __name__ == "__main__":
    main()
