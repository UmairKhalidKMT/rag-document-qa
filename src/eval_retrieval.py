import json
from pathlib import Path

from src.rag.pipeline import DISTANCE_THRESHOLD, RAGPipeline

QUESTIONS_PATH = Path("eval/questions.json")
RESULTS_PATH = Path("eval/day7_results.md")
DATA_DIR = "data"
KS = (3, 5)
THRESHOLDS = [0.40, 0.44, 0.46, 0.48, 0.50, 0.52, 0.54, 0.56]

# Each setup gets its own collection, so the two never mix.
CONFIGS = [
    {"chunk_size": 500, "overlap": 100},
    {"chunk_size": 1000, "overlap": 200},
]


def is_hit(chunks: list[dict], expected: list[dict], k: int) -> bool:
    wanted = {(e["file"], e["page"]) for e in expected}
    return any((c["filename"], c["page"]) in wanted for c in chunks[:k])


def run_config(config: dict, questions: list[dict]) -> dict:
    name = f"eval_c{config['chunk_size']}_o{config['overlap']}"
    rag = RAGPipeline(
        collection_name=name,
        chunk_size=config["chunk_size"],
        overlap=config["overlap"],
    )
    ingested = rag.ingest_directory(DATA_DIR)
    count = rag.collection.count()
    print(f"[{name}] ingested {ingested} new chunks, collection now has {count}")
    if count == 0:
        raise SystemExit(f"Collection {name} is empty after ingest. Check ingest_file in pipeline.py and the data folder.")

    answerable = [q for q in questions if q["answerable"]]
    absent = [q for q in questions if not q["answerable"]]

    hits = {k: 0 for k in KS}
    best_answerable: list[float] = []
    missed: list[str] = []
    for q in answerable:
        chunks = rag.retrieve(q["question"], top_k=max(KS))
        best_answerable.append(chunks[0]["distance"])
        for k in KS:
            if is_hit(chunks, q["expected"], k):
                hits[k] += 1
        if not is_hit(chunks, q["expected"], max(KS)):
            missed.append(q["question"])

    best_absent = [rag.retrieve(q["question"], top_k=1)[0]["distance"] for q in absent]

    worst_answerable = max(best_answerable)
    closest_absent = min(best_absent)
    return {
        "config": config,
        "chunks": rag.collection.count(),
        "hits": hits,
        "n_answerable": len(answerable),
        "n_absent": len(absent),
        "worst_answerable": worst_answerable,
        "worst_question": answerable[best_answerable.index(worst_answerable)]["question"],
        "closest_absent": closest_absent,
        "gap": round(closest_absent - worst_answerable, 4),
        "kept": sum(d <= DISTANCE_THRESHOLD for d in best_answerable),
        "blocked": sum(d > DISTANCE_THRESHOLD for d in best_absent),
        "missed": missed,
        "best_answerable": best_answerable,
        "best_absent": best_absent,
        "absent_detail": [(q["question"], d) for q, d in zip(absent, best_absent)],
    }


def main() -> None:
    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    unverified = [q for q in questions if q["answerable"] and not q.get("verified")]
    if unverified:
        print(f"WARNING: {len(unverified)} answerable labels are not verified by reading the PDF yet.")

    results = [run_config(c, questions) for c in CONFIGS]

    lines = ["# Day 7: Retrieval evaluation\n"]
    lines.append(
        f"{results[0]['n_answerable']} answerable and {results[0]['n_absent']} absent questions. "
        "Hit@k = the correct (file, page) is among the top k retrieved chunks.\n"
    )
    lines.append("| Chunk size | Overlap | Chunks | Hit@3 | Hit@5 | Worst answerable | Closest absent | Gap |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for r in results:
        n = r["n_answerable"]
        h3, h5 = r["hits"][3], r["hits"][5]
        lines.append(
            f"| {r['config']['chunk_size']} | {r['config']['overlap']} | {r['chunks']} "
            f"| {h3}/{n} ({100 * h3 / n:.0f}%) | {h5}/{n} ({100 * h5 / n:.0f}%) "
            f"| {r['worst_answerable']} | {r['closest_absent']} | {r['gap']} |"
        )
    lines.append("")
    for r in results:
        c = r["config"]
        lines.append(f"## Chunk {c['chunk_size']} / overlap {c['overlap']}")
        lines.append(
            f"- At DISTANCE_THRESHOLD={DISTANCE_THRESHOLD}: kept {r['kept']}/{r['n_answerable']} "
            f"answerable, blocked {r['blocked']}/{r['n_absent']} absent."
        )
        if r["gap"] > 0:
            mid = round((r["worst_answerable"] + r["closest_absent"]) / 2, 3)
            lines.append(f"- Clean gap. Midpoint threshold: `{mid}`.")
        else:
            lines.append("- NO clean gap: the groups overlap.")
        if r["missed"]:
            lines.append("- Missed at k=5:")
            lines.extend(f"  - {q}" for q in r["missed"])
        lines.append("")
        lines.append("### Threshold sweep")
        lines.append("| Threshold | Real kept | Absent blocked | Absent passing to the LLM |")
        lines.append("|---|---|---|---|")
        for t in THRESHOLDS:
            kept = sum(d <= t for d in r["best_answerable"])
            blocked = sum(d > t for d in r["best_absent"])
            lines.append(f"| {t:.2f} | {kept}/{r['n_answerable']} | {blocked}/{r['n_absent']} | {r['n_absent'] - blocked} |")
        lines.append("")
        lines.append(f"### Absent questions at threshold {DISTANCE_THRESHOLD}")
        for question, d in r["absent_detail"]:
            verdict = "blocked" if d > DISTANCE_THRESHOLD else "PASSES to the LLM"
            lines.append(f"- `{d}` {verdict}: {question}")
        lines.append(f"- Worst answerable question: `{r['worst_answerable']}` ({r['worst_question']})")
        lines.append("")

    RESULTS_PATH.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print(f"Wrote {RESULTS_PATH}")


if __name__ == "__main__":
    main()