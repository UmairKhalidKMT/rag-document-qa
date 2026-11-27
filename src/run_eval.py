from pathlib import Path
from src.rag.pipeline import RAGPipeline

WHS = "WHS_Accident_incidentReportingInvestigation.pdf"
MANUAL = "Generic Policy and Procedure Manual HIISafe_20240117_v1.pdf"

QUESTIONS = [
    # Answerable: any (file, page) pair in "expected" counts as a hit.
    # Open the PDFs and confirm every page before trusting these labels.
    {"question": "What types of accidents or incidents must be reported under this procedure?", "expected": [(WHS, 4)]},
    {"question": "Who is responsible for reporting an incident or injury when it happens?", "expected": [(WHS, 1)]},
    {"question": "What immediate actions or first-aid steps are required after an incident?", "expected": [(MANUAL, 20), (MANUAL, 27)]},
    {"question": "How and to whom are incidents or hazards reported?", "expected": [(WHS, 1)]},
    {"question": "What are the reporting timelines or deadlines for serious or notifiable incidents?", "expected": [(WHS, 2)]},
    {"question": "How is an incident investigation conducted and what is documented?", "expected": [(WHS, 2)]},
    {"question": "What corrective or preventive actions are taken after an investigation?", "expected": [(WHS, 2)]},
    # Absent: the answer is in none of the documents.
    {"question": "What is the maximum fine for failing to notify the regulator?", "expected": None},
    {"question": "What is the staff uniform policy?", "expected": None},
    {"question": "How many weeks of maternity leave are employees entitled to?", "expected": None},
]


def main() -> None:
    out_path = Path("eval/day5_outputs.md")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    rag = RAGPipeline()
    assert rag.collection.count() > 0, "Index is empty. Ingest first."
    lines = ["# Retrieval-Only Evaluation (Top-3 Chunks, No LLM Generation)\n"]

    answerable_best: list[float] = []
    absent_best: list[float] = []

    for i, q in enumerate(QUESTIONS, start=1):
        chunks = rag.retrieve(q["question"], top_k=3)
        best_dist = chunks[0]["distance"] if chunks else None

        if q["expected"] is None:
            status = "ABSENT (should say I don't know)"
            if best_dist is not None:
                absent_best.append(best_dist)
        else:
            hit = any((c["filename"], c["page"]) in q["expected"] for c in chunks)
            status = "HIT" if hit else "MISS"
            if best_dist is not None:
                answerable_best.append(best_dist)

        lines.append(f"## Q{i}: {q['question']}")
        lines.append(f"- Expected: `{q['expected']}` -> **{status}**")
        lines.append(f"- Best distance: `{best_dist}`")
        for rank, c in enumerate(chunks, start=1):
            lines.append(
                f"  {rank}. `{c['filename']}` | page `{c['page']}` | distance: `{c['distance']}`"
            )
        lines.append("")

    lines.append("## Threshold summary")
    if answerable_best and absent_best:
        worst_answerable = max(answerable_best)
        best_absent = min(absent_best)
        lines.append(f"- Largest best-distance among answerable questions: `{worst_answerable}`")
        lines.append(f"- Smallest best-distance among absent questions: `{best_absent}`")
        if worst_answerable < best_absent:
            lines.append(f"- Clean gap. Pick a threshold between `{worst_answerable}` and `{best_absent}`.")
        else:
            lines.append("- NO clean gap: the two groups overlap. Say so in the README.")
    lines.append("")

    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()