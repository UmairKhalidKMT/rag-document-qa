from src.rag.pipeline import RAGPipeline

QUESTIONS = [
    # 7 answerable questions about WHS accident/incident reporting & investigation
    "What types of accidents or incidents must be reported under this procedure?",
    "Who is responsible for reporting an incident or injury when it happens?",
    "What immediate actions or first-aid steps are required after an incident?",
    "How and to whom are incidents or hazards reported?",
    "What are the reporting timelines or deadlines for serious or notifiable incidents?",
    "How is an incident investigation conducted and what is documented?",
    "What corrective or preventive actions are taken after an investigation?",
    # 3 unanswerable questions (must return "I don't know.")
    "What is the company's parental leave policy in months?",
    "How much annual budget is allocated for team coffee machines?",
    "What is the launch date for the next mobile app version?",
]


def main() -> None:
    rag = RAGPipeline()
    count = rag.ingest_directory("data")
    print(f"Indexed {count} chunks into ChromaDB.\n" + "=" * 60)

    for idx, question in enumerate(QUESTIONS, start=1):
        result = rag.ask(question, top_k=3)
        print(f"\nQ{idx}: {question}")
        print(f"Answer : {result['answer']}")
        print(f"Sources: {result['sources']}")


if __name__ == "__main__":
    main()