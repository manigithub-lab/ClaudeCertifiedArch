"""
Generate 100 synthetic research paper summaries for batch processing tests.

Produces a mix of:
  - 60 standard quantitative papers (normal length)
  - 10 quantitative papers with expanded Methods/Results sections (oversized)
  - 20 systematic reviews
  - 10 qualitative interview studies

Output: sample_documents/batch_100.jsonl
Each line: {"id": "paper-NNN", "document": "...", "metadata": {...}}

Run:
    python batch_generator.py
"""
import json
import random
from pathlib import Path

random.seed(42)  # Reproducible output

FIRST_INITIALS = ["A.", "B.", "C.", "D.", "E.", "J.", "K.", "L.", "M.", "P.", "R.", "S.", "T.", "W.", "Y."]
LAST_NAMES = [
    "Johnson", "Chen", "Martinez", "Nguyen", "Petrov", "Okafor", "Lindstrom",
    "Brown", "Kim", "Patel", "Torres", "Nakamura", "Williams", "Hassan", "Rossi",
]

TOPICS = [
    "screen time and adolescent mental health",
    "sleep deprivation and cognitive performance",
    "social support and occupational burnout",
    "exercise frequency and depressive symptoms",
    "dietary patterns and metabolic syndrome risk",
    "air pollution exposure and respiratory outcomes",
    "remote work and work-life balance",
    "mindfulness training and stress reduction",
    "social media use and self-esteem",
    "urban green space and psychological wellbeing",
    "parental attachment and child anxiety",
    "financial stress and cardiovascular health",
]

JOURNALS = [
    "Journal of Applied Psychology",
    "Health Psychology",
    "PLOS ONE",
    "Psychological Bulletin",
    "BMJ Open",
    "Social Science & Medicine",
    "Journal of Occupational Health Psychology",
    "JAMA Internal Medicine",
    "Preventive Medicine",
    "Journal of Health Psychology",
]


def _author_line(n: int = 3) -> str:
    names = [
        f"{random.choice(LAST_NAMES)} {random.choice(FIRST_INITIALS)}"
        for _ in range(n)
    ]
    return ", ".join(names)


def generate_quantitative(paper_id: int, has_doi: bool, large: bool = False) -> dict:
    topic = random.choice(TOPICS)
    journal = random.choice(JOURNALS)
    year = random.randint(2019, 2023)
    n = random.choice([48, 87, 120, 156, 200, 248, 312, 390, 450])
    doi_line = f"DOI: 10.1000/test.{year}.{paper_id:05d}" if has_doi else "[PREPRINT — Under review. No DOI assigned.]"

    doc = f"""\
Examining {topic.title()}: A Randomized Controlled Trial

Authors: {_author_line(random.randint(2, 5))}
Journal: {journal}, {year}
{doi_line}

Abstract:
This study examined {topic} using a randomized controlled design.
We recruited {n} adult participants from community settings and randomly assigned
them to an intervention (n={n // 2}) or waitlist control (n={n - n // 2}) condition.
Primary outcomes were assessed using validated questionnaire measures at baseline
and 8-week follow-up.

Results showed significant improvements in the intervention group compared to controls
(Cohen's d = {random.uniform(0.3, 0.8):.2f}, p < 0.01).

Conclusions: Targeted interventions can effectively address {topic}.\
"""

    if large:
        # Append expanded sections to push word count above 1000 words
        doc += f"""

METHODS (DETAILED):
Participants were recruited through online advertisements and community centers.
Inclusion criteria: adults aged 18–65, no current treatment for the target condition,
English proficiency, and smartphone access for app-based assessments.
Exclusion criteria included active suicidal ideation or current psychiatric hospitalization.

The intervention comprised {random.randint(6, 12)} weekly group sessions of
{random.randint(45, 90)} minutes each, delivered by trained facilitators.
Fidelity checks confirmed {random.randint(85, 98)}% adherence to the protocol.
All assessors were blind to participant assignment throughout the study period.

Primary outcome: a validated {random.randint(8, 20)}-item self-report questionnaire
(Cronbach's alpha = {random.uniform(0.76, 0.93):.2f}, ICC = {random.uniform(0.70, 0.88):.2f}).
Secondary outcomes included mood, quality of life, and functional impairment.
Assessments were conducted at baseline, 4 weeks, 8 weeks, and 6-month follow-up.

Missing data were handled via multiple imputation (m = 20 imputations).
Intention-to-treat analyses were primary; per-protocol analyses confirmed robustness.
The study was pre-registered at ClinicalTrials.gov (NCT0{random.randint(1000000, 9999999)}).

RESULTS (DETAILED):
{n} participants were randomized; {n - random.randint(5, 20)} completed the 8-week assessment
(retention rate: {random.randint(88, 97)}%). Groups were balanced at baseline on all
demographic and outcome variables (all p > 0.10).

Intervention: M = {random.uniform(15, 22):.1f}, SD = {random.uniform(3, 6):.1f} post-treatment.
Control: M = {random.uniform(22, 30):.1f}, SD = {random.uniform(3, 6):.1f} post-treatment.
Between-group: t({n - 2}) = {random.uniform(2.5, 5.5):.2f}, p = {random.uniform(0.001, 0.030):.3f},
Cohen's d = {random.uniform(0.35, 0.75):.2f} (95% CI: {random.uniform(0.15, 0.35):.2f}–{random.uniform(0.55, 0.90):.2f}).

At 6-month follow-up, gains were maintained in the intervention group (d = {random.uniform(0.25, 0.65):.2f}).
Secondary outcomes showed consistent improvements across mood and functional domains."""

    return {
        "id": f"paper-{paper_id:03d}",
        "document": doc,
        "metadata": {
            "type": "quantitative",
            "has_doi": has_doi,
            "sample_size": n,
            "oversized": large,
        },
    }


def generate_review(paper_id: int) -> dict:
    topic = random.choice(TOPICS)
    journal = random.choice(JOURNALS)
    year = random.randint(2020, 2023)
    k = random.randint(18, 65)
    pooled_n = k * random.randint(90, 220)
    doi = f"10.1000/review.{year}.{paper_id:05d}"

    doc = f"""\
Systematic Review and Meta-Analysis of {topic.title()}: Evidence from {k} Studies

Authors: {_author_line(random.randint(2, 4))}
Journal: {journal}, {year}
DOI: {doi}

Abstract:
This systematic review and meta-analysis synthesized evidence on {topic}.
We searched PubMed, Embase, and PsycINFO for studies published between 2010 and {year - 1}.
Of {k * random.randint(8, 18)} records screened, {k} met inclusion criteria,
representing {pooled_n:,} participants across all included original studies.
No new participant data were collected for this review.

Random-effects meta-analysis showed a pooled effect of g = {random.uniform(0.2, 0.7):.2f}
(95% CI: {random.uniform(0.1, 0.3):.2f}–{random.uniform(0.4, 0.8):.2f}).
Heterogeneity was {random.choice(["low", "moderate", "high"])} (I² = {random.randint(10, 72)}%).

Conclusions: Current evidence supports a relationship between {topic},
though methodological heterogeneity limits causal inferences.\
"""

    return {
        "id": f"paper-{paper_id:03d}",
        "document": doc,
        "metadata": {
            "type": "review",
            "has_doi": True,
            "sample_size": None,
            "oversized": False,
        },
    }


def generate_qualitative(paper_id: int) -> dict:
    topic = random.choice(TOPICS)
    journal = random.choice(JOURNALS)
    year = random.randint(2019, 2023)
    n_interviews = random.choice([12, 15, 18, 22, 28])
    doi = f"10.1000/qual.{year}.{paper_id:05d}"

    doc = f"""\
Understanding {topic.title()}: A Qualitative Interview Study

Authors: {_author_line(2)}
Journal: {journal}, {year}
DOI: {doi}

Abstract:
This qualitative study explored lived experiences of {topic} using semi-structured interviews.
{n_interviews} participants were recruited through purposive sampling from community settings.
Interviews were audio-recorded, transcribed verbatim, and analyzed using reflexive thematic analysis.

Four overarching themes emerged: (1) individual coping strategies, (2) social and environmental
factors, (3) perceived barriers to change, and (4) desired forms of support.

Findings highlight the centrality of contextual factors in shaping {topic}.
Implications for service design and policy intervention are discussed.\
"""

    return {
        "id": f"paper-{paper_id:03d}",
        "document": doc,
        "metadata": {
            "type": "qualitative",
            "has_doi": True,
            "sample_size": n_interviews,
            "oversized": False,
        },
    }


def create_batch_100() -> list[dict]:
    papers = []

    # 60 standard quantitative (75% have DOI)
    for i in range(1, 61):
        papers.append(generate_quantitative(i, has_doi=(random.random() > 0.25)))

    # 10 oversized quantitative (to demonstrate chunking)
    for i in range(61, 71):
        papers.append(generate_quantitative(i, has_doi=True, large=True))

    # 20 systematic reviews
    for i in range(71, 91):
        papers.append(generate_review(i))

    # 10 qualitative
    for i in range(91, 101):
        papers.append(generate_qualitative(i))

    random.shuffle(papers)
    return papers


def main():
    out_dir = Path(__file__).parent / "sample_documents"
    out_dir.mkdir(exist_ok=True)
    out_path = out_dir / "batch_100.jsonl"

    papers = create_batch_100()

    with out_path.open("w", encoding="utf-8") as f:
        for paper in papers:
            f.write(json.dumps(paper) + "\n")

    types = [p["metadata"]["type"] for p in papers]
    oversized = sum(1 for p in papers if p["metadata"]["oversized"])
    no_doi = sum(1 for p in papers if not p["metadata"]["has_doi"])

    print(f"Generated {len(papers)} papers → {out_path}")
    print(f"  quantitative: {types.count('quantitative')}")
    print(f"  review:       {types.count('review')}")
    print(f"  qualitative:  {types.count('qualitative')}")
    print(f"  oversized:    {oversized} (will be chunked)")
    print(f"  no DOI:       {no_doi} (preprints)")


if __name__ == "__main__":
    main()
