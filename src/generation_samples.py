from pathlib import Path
from src.rag.pipeline import RAGPipeline

QUESTIONS = [
    "How often must the kitchen exhaust ventilation filters be cleaned?",  # answerable
    "What vaccinations are required for kitchen staff?",                   # absent, passes the filter (0.4353)
    "How many weeks of maternity leave are employees entitled to?",        # absent, blocked
]

rag = RAGPipeline()
out = ["# Generation samples\n"]
for q in QUESTIONS:
    try:
        r = rag.ask(q, top_k=3)
        out.append(f"## {q}\n- Answer: {r['answer']}\n- Sources: {r['sources']}\n")
    except Exception as e:
        out.append(f"## {q}\n- FAILED: {type(e).__name__}\n")
Path("eval").mkdir(exist_ok=True)
Path("eval/generation_samples.md").write_text("\n".join(out), encoding="utf-8")
print("\n".join(out))