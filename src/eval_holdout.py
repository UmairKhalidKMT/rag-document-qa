import json
from pathlib import Path

from src.eval_retrieval import is_hit
from src.rag.pipeline import DISTANCE_THRESHOLD, RAGPipeline

HOLDOUT_PATH = Path("eval/holdout.json")
RESULTS_PATH = Path("eval/holdout_results.md")

# Frozen settings (tag threshold-frozen-0.52). Do not change them after seeing holdout results.
COLLECTION = "eval_c500_o100"
CHUNK_SIZE = 500
OVERLAP = 100
KS = (3, 5)


def main() -> None:
    questions = json.loads(HOLDOUT_PATH.read_text(encoding="utf-8"))
    rag = RAGPipeline(collection_name=COLLECTION, chunk_size=CHUNK_SIZE, overlap=OVERLAP)
    if rag.collection.count() == 0:
        raise SystemExit("Collection is empty. Run python -m src.eval_retrieval first.")

    answerable = [q for q in questions if q["answerable"]]
    absent = [q for q in questions if not q["answerable"]]

    lines = [f"# Holdout evaluation (threshold {DISTANCE_THRESHOLD}, chunks {CHUNK_SIZE}/{OVERLAP})\n"]
    hits = {k: 0 for k in KS}
    kept = 0
    lines.append("## Answerable")
    for q in answerable:
        chunks = rag.retrieve(q["question"], top_k=max(KS))
        best = chunks[0]["distance"]
        got = {k: is_hit(chunks, q["expected"], k) for k in KS}
        for k in KS:
            hits[k] += got[k]
        passes = best <= DISTANCE_THRESHOLD
        kept += passes
        lines.append(
            f"- Hit@3 {'yes' if got[3] else 'NO'} | Hit@5 {'yes' if got[5] else 'NO'} | best `{best}` | "
            f"{'kept' if passes else 'BLOCKED'} | {q['question']}"
        )

    blocked = 0
    lines.append("\n## Absent")
    for q in absent:
        best = rag.retrieve(q["question"], top_k=1)[0]["distance"]
        is_blocked = best > DISTANCE_THRESHOLD
        blocked += is_blocked
        lines.append(f"- best `{best}` | {'blocked' if is_blocked else 'PASSES to the LLM'} | {q['question']}")

    n, m = len(answerable), len(absent)
    lines.append("\n## Summary")
    lines.append(f"- Hit@3: {hits[3]}/{n}")
    lines.append(f"- Hit@5: {hits[5]}/{n}")
    lines.append(f"- Answerable kept by the filter: {kept}/{n}")
    lines.append(f"- Absent blocked by the filter: {blocked}/{m}")

    RESULTS_PATH.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print(f"Wrote {RESULTS_PATH}")


if __name__ == "__main__":
    main()