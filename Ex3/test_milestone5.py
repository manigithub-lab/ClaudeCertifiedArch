"""
Milestone 5: Confidence scoring and human review routing.

Tests 8 documents representing a spectrum from clear to ambiguous:
  clear_synthetic    — all fields explicit → expect auto_approve
  paper_a            — empirical with DOI, dataset → expect auto_approve
  paper_c            — systematic review with DOI → borderline
  tricky_a           — ambiguous year, abbreviated authors → variable
  tricky_b           — unusual author format → variable
  paper_b            — preprint, no DOI → doi confidence likely low
  ambiguous_meta     — meta-analysis, pooled n in doc → expect human_review
  ambiguous_synthetic— intentionally vague in every field → expect human_review

Run from Ex3/ directory:
    python test_milestone5.py
"""
from pathlib import Path
from confidence_router import (
    route_batch,
    generate_routing_report,
    REVIEW_THRESHOLD,
    CRITICAL_FIELDS,
)

BASE_DIR = Path(__file__).parent

# ── Synthetic documents for controlled testing ────────────────────────────────

CLEAR_SYNTHETIC = """\
Title: Sleep Restriction and Working Memory in Healthy Adults: A Randomized Trial

Authors: Park JW, Andersson KL, Mwangi BS
Journal: Sleep, 2022
DOI: 10.1093/sleep/zsac089

Methods: 64 healthy adults (ages 22–35) were randomized to 5 nights of sleep
restriction (5h/night, n=32) or normal sleep (8h/night, n=32).
Working memory was assessed daily using the n-back task (2-back accuracy).
Dataset: SleepCog_2021

Results: Sleep restriction significantly impaired 2-back accuracy
(F(1,62) = 18.4, p < 0.001, Cohen's d = 1.08). Effects were largest on days 3–5.

Conclusions: Short-term sleep restriction substantially impairs working memory.
"""

AMBIGUOUS_SYNTHETIC = """\
Integrative Perspectives on Wellbeing Enhancement

Various contributors; affiliations withheld per author request

Working paper — no journal assignment. No DOI.

This paper examines wellbeing using multiple lenses including quantitative survey data,
qualitative interviews, and secondary analysis of existing datasets. The integrated
approach may be broadly characterized as transformative, though traditional
categorizations may not fully capture its nature.

Approximately several dozen individuals contributed data across multiple phases.
Some findings are preliminary and subject to revision.

Observations suggest wellbeing may be related to contextual factors.
Targeted interventions may help. Further investigation is warranted.
"""

# ── Test document registry ─────────────────────────────────────────────────────

TEST_DOCS: list[tuple[str, str | None, str | None]] = [
    # (doc_id, file_path_or_None, expected_decision)
    ("clear_synthetic",    None,                                       "auto_approve"),
    ("paper_a",            "sample_documents/paper_a.txt",             "auto_approve"),
    ("paper_c",            "sample_documents/paper_c.txt",             None),
    ("tricky_a",           "test_documents/tricky_a.txt",              None),
    ("tricky_b",           "test_documents/tricky_b.txt",              None),
    ("paper_b",            "sample_documents/paper_b.txt",             "human_review"),
    ("ambiguous_meta",     "test_documents/ambiguous_meta.txt",        "human_review"),
    ("ambiguous_synthetic", None,                                      "human_review"),
]

INLINE_DOCS = {
    "clear_synthetic":     CLEAR_SYNTHETIC,
    "ambiguous_synthetic": AMBIGUOUS_SYNTHETIC,
}


def load_documents() -> tuple[dict[str, str], dict[str, str | None]]:
    documents: dict[str, str] = {}
    expected: dict[str, str | None] = {}

    for doc_id, rel_path, exp in TEST_DOCS:
        if rel_path is None:
            documents[doc_id] = INLINE_DOCS[doc_id]
        else:
            path = BASE_DIR / rel_path
            if not path.exists():
                print(f"  Warning: {rel_path} not found — skipping {doc_id}")
                continue
            documents[doc_id] = path.read_text(encoding="utf-8")
        expected[doc_id] = exp

    return documents, expected


def main():
    print(f"Routing threshold: {REVIEW_THRESHOLD}")
    print(f"Critical fields:   {CRITICAL_FIELDS}")
    print(f"\nExtracting and routing {len(TEST_DOCS)} documents...\n")

    documents, expected = load_documents()
    decisions, extractions = route_batch(documents)

    # ── Routing report ────────────────────────────────────────────────────────
    print(generate_routing_report(decisions))

    # ── Verdict vs expectations ───────────────────────────────────────────────
    print(f"\n{'='*70}")
    print("VERDICT vs EXPECTATIONS")
    print("="*70)
    matched = 0
    total_with_expectation = 0

    for d in decisions:
        exp = expected.get(d.document_id)
        if exp is None:
            status = "---  "
            note = "(no expectation — document is borderline)"
        elif d.decision == exp:
            status = "OK   "
            matched += 1
            total_with_expectation += 1
            note = ""
        else:
            status = "DIFF "
            total_with_expectation += 1
            note = f"(expected {exp})"
        print(f"  [{status}] {d.document_id:<24}  got={d.decision}  {note}")

    if total_with_expectation:
        pct = matched / total_with_expectation * 100
        print(f"\n  {matched}/{total_with_expectation} matched expectations ({pct:.0f}%)")

    # ── Confidence by field ───────────────────────────────────────────────────
    print(f"\n{'='*70}")
    print("AVERAGE CONFIDENCE BY FIELD (across all documents)")
    print("="*70)
    field_scores: dict[str, list[float]] = {}
    for extraction in extractions.values():
        for field_name, score in extraction.get("confidence_scores", {}).items():
            field_scores.setdefault(field_name, []).append(float(score))

    for field_name, scores in sorted(field_scores.items()):
        avg = sum(scores) / len(scores)
        bar = "█" * int(avg * 25)
        critical = " ← CRITICAL" if field_name in CRITICAL_FIELDS else ""
        print(f"  {field_name:<22} {avg:.2f}  {bar}{critical}")

    # ── Per-document confidence breakdown for review items ─────────────────────
    review_decisions = [d for d in decisions if d.decision == "human_review"]
    if review_decisions:
        print(f"\n{'='*70}")
        print("HUMAN REVIEW QUEUE — Confidence detail")
        print("="*70)
        for d in sorted(review_decisions, key=lambda x: x.avg_confidence):
            scores = extractions[d.document_id].get("confidence_scores", {})
            print(f"\n  {d.document_id}  (reason: {d.reason})")
            for field_name, score in sorted(scores.items(), key=lambda x: x[1]):
                flag = " <-- LOW" if float(score) < REVIEW_THRESHOLD else ""
                critical = " [CRITICAL]" if field_name in CRITICAL_FIELDS else ""
                print(f"    {field_name:<22} {float(score):.2f}{critical}{flag}")

    # ── Key insight ───────────────────────────────────────────────────────────
    print(f"\n{'='*70}")
    print("KEY INSIGHT")
    print("="*70)
    print(f"""
  Confidence routing catches what Pydantic cannot:
    - A fabricated DOI passes Pydantic (right type: str).
      Low doi confidence catches it for human review.
    - An ambiguous methodology_type passes Pydantic (valid enum value).
      Low methodology_type confidence catches it for human review.

  Calibration note: models overestimate confidence.
    Set REVIEW_THRESHOLD conservatively (0.6–0.7, not 0.5).
    Expect some false positives (low-confidence correct extractions).
    That's acceptable: human review cost < cost of wrong auto-approval.

  What to look for in your results:
    - clear_synthetic and paper_a: high confidence across all fields
    - ambiguous_meta: low methodology_type confidence (review vs quantitative?)
    - paper_b: low doi confidence (document says no DOI — is null correct?)
    - ambiguous_synthetic: low confidence across the board
    """)

    print("Milestone 5 complete — Exercise 3 complete.")


if __name__ == "__main__":
    main()
