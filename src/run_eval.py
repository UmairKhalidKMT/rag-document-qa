from pathlib import Path
from src.rag.pipeline import RAGPipeline

QUESTIONS = [
    # 7 answerable questions (adjust to match your WHS/incident docs)
    "What types of accidents or incidents must be reported under this procedure?",
    "Who is responsible for reporting an incident or injury when it happens?",
    "What immediate actions or first-aid steps are required after an incident?",
    "How and to whom are incidents or hazards reported?",
    "What are the reporting timelines or deadlines for serious or notifiable incidents?",
    "How is an incident investigation conducted and what is documented?",
    "What corrective or preventive actions are taken after an investigation?",
    # 3 unanswerable questions
    "What is the maximum fine for failing to notify the regulator?",
    "How much annual budget is allocated for team coffee machines?",
    "What is the launch date for the next mobile app version?",
]


def main() -> None:
    out_path = Path("eval/day5_outputs.md")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    rag = RAGPipeline()
    assert rag.collection.count() > 0, "Index is empty. Ingest first."
    lines = ["# Retrieval-Only Evaluation (Top-3 Chunks, No LLM Generation)\n"]

    for i, q in enumerate(QUESTIONS, start=1):
        chunks = rag.retrieve(q, top_k=3)
        best_dist = chunks[0]["distance"] if chunks else None
        lines.append(f"## Q{i}: {q}")
        lines.append(f"- Best distance: `{best_dist}`")
        for rank, c in enumerate(chunks, start=1):
            lines.append(
                f"  {rank}. `{c['filename']}` | page `{c['page']}` | distance: `{c['distance']}`"
            )
        lines.append("")

    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()