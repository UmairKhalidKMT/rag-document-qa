# RAG Document Q&A

A document question-answering service. Upload PDFs, ask a question, and get an answer grounded in those documents, together with the pages that were retrieved. Built with FastAPI, ChromaDB, local MiniLM embeddings and Gemini for generation, and packaged with Docker.

Three things set it apart from a tutorial RAG app:

- **Retrieval is measured.** 25 labelled questions, Hit@k, a chunk-size experiment and a small holdout set (see [Evaluation](#evaluation)).
- **It refuses instead of guessing.** A distance threshold blocks off-topic questions before any LLM call, and a strict prompt handles the rest.
- **It degrades gracefully.** If the LLM is down or out of quota, `/query` still returns the retrieved sources instead of an error.

## How it works

```mermaid
flowchart LR
    A["PDF upload<br/>POST /ingest"] --> B["Extract text per page<br/>pypdf"]
    B --> C["Chunk: 500 chars, 100 overlap"]
    C --> D["Local embeddings<br/>MiniLM, cosine"]
    D --> E[("ChromaDB<br/>persistent volume")]
    Q["Question<br/>POST /query"] --> F["Retrieve top-k chunks"]
    E --> F
    F --> G{"Best distance<br/>at most 0.52?"}
    G -- no --> H["abstained:<br/>I don't know"]
    G -- yes --> I["Gemini with strict grounded prompt<br/>model fallback and response cache"]
    I -- ok --> J["answer + source pages"]
    I -- LLM unavailable --> K["degraded:<br/>retrieved sources only"]
```

### Design decisions

- **Local embeddings, Gemini only for generation.** The free Gemini embedding tier (30,000 tokens per minute) made ingesting even a few PDFs fail repeatedly. Embeddings now run locally (MiniLM through ChromaDB's default embedding function), so ingestion and evaluation have no quota and are reproducible.
- **Resumable ingestion.** Chunks are written in batches and already-stored chunk ids are skipped, so an interrupted run loses nothing.
- **Model fallback.** `GEN_MODELS` is a comma-separated list. A model that returns 404, or has used up its daily quota, is skipped and the next one is tried. Transient 429/500/503/504 errors are retried with a short backoff. Successful responses are cached on disk in `.cache/llm`.
- **Two layers against hallucination.** Layer one is the distance threshold (a cheap pre-filter that costs no LLM call). Layer two is a strict system prompt that tells the model to answer only from the context or say "I don't know."

## Quick start (Docker)

```bash
git clone https://github.com/UmairKhalidKMT/rag-document-qa.git
cd rag-document-qa
cp .env.example .env        # Windows: copy .env.example .env
# open .env and set GEMINI_API_KEY and GEN_MODELS
docker compose up --build
```

The first build takes about **15-20 minutes** (installing the dependencies and downloading the embedding model into the image). Later starts take seconds.

Open http://localhost:8000/docs, upload a PDF through `POST /ingest`, then ask questions through `POST /query`. The index is stored in the `chroma_data` Docker volume and survives restarts.

## Run without Docker

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                   # then edit .env
uvicorn src.api.main:app --reload
```

Python 3.12 is used in the container. The tests also pass on 3.14.

## Configuration

Set these in `.env` (see `.env.example`):

| Variable | Default | Meaning |
|---|---|---|
| `GEMINI_API_KEY` | none (required) | Gemini API key. The name is case-sensitive inside Docker. |
| `GEN_MODELS` | `gemini-2.5-flash` in code | Comma-separated Gemini models, tried in order. Check which ones your key can use first. |
| `DISTANCE_THRESHOLD` | `0.52` | Cosine distance above which a question is treated as not covered by the documents. |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `500` / `100` | Chunking settings used at ingestion time. |
| `CHROMA_PERSIST_DIR` | `chroma_db` | Where ChromaDB stores the index. |

Example: `GEN_MODELS=gemini-3.1-flash-lite,gemini-3.5-flash-lite`. To see which models answer for your key, run `python src/check_models.py <model> <model> ...`.

## API

| Endpoint | Purpose |
|---|---|
| `GET /health` | Service status, configured models, number of indexed chunks. |
| `POST /ingest` | Upload a PDF (multipart). Returns the number of chunks stored. |
| `POST /query` | `{"question": "...", "top_k": 3}` returns an answer and its sources. |

`/query` returns one of three statuses:

- `ok`: a grounded answer and the retrieved source pages.
- `abstained`: the best chunk was farther than the threshold. The answer is "I don't know." and no LLM call was made.
- `degraded`: retrieval worked but the LLM was unavailable. `answer` is `null` and the retrieved sources are still returned.

If nothing has been ingested yet, `/query` returns 503 "Index is empty".

**Sample request and response** (run in the Docker container on a freshly cloned repo):

```bash
curl -X POST 'http://localhost:8000/query' \
  -H 'Content-Type: application/json' \
  -d '{"question": "Who is responsible for reporting an incident or injury when it happens?", "top_k": 3}'
```

```json
{
  "answer": "Based on the provided context, any person involved in a minor injury or incident must complete the Accident/Incident Report form, or have it completed on their behalf (e.g., by the officer responsible for the program if the injured person is not able to complete the form).",
  "sources": [
    { "filename": "WHS_Accident_incidentReportingInvestigation.pdf", "page": 1 }
  ],
  "status": "ok",
  "message": null
}
```

Note that `sources` lists the pages of the retrieved chunks. It does not pinpoint which sentence supports the answer.

## Tests

```bash
python -m pytest -q
```

Nine tests: chunking logic (overlap, empty text, last chunk) and the API (`/health`, a normal answer, abstaining above the threshold, degrading when the LLM fails, rejecting a blank question). The LLM and the pipeline are faked, so the tests need no API key or network.

## Evaluation

Retrieval is evaluated on its own, without calling the LLM, so runs are fast and repeatable.

**Dataset** (`eval/questions.json`): 25 hand-written questions over two PDFs: a 44-page generic WHS policy manual (references NSW legislation) and a 7-page incident reporting procedure (references Worksafe SA).
- 17 answerable questions, each labelled with the file and page(s) holding the answer, verified by reading the PDFs.
- 8 absent questions whose answers are in neither document. Four are plausible-but-absent (a fine, record retention, a contractor penalty, a named role). Absence was checked with keyword search and by reading.

**Metrics**
- Hit@k: the labelled (file, page) appears in the top k retrieved chunks.
- Absent questions are used to calibrate the distance threshold.

**Chunk size experiment** (MiniLM embeddings, cosine distance)

| Chunk size | Overlap | Chunks | Hit@3 | Hit@5 |
|---|---|---|---|---|
| 500 | 100 | 374 | 82% (14/17) | 94% (16/17) |
| 1000 | 200 | 202 | 71% (12/17) | 88% (15/17) |

I kept 500/100. The gap is only 1 to 2 questions out of 17, so it is a modest advantage.

**Threshold:** `DISTANCE_THRESHOLD=0.52` (500/100 setup).

| Threshold | Real kept | Absent blocked |
|---|---|---|
| 0.46 | 15/17 | 7/8 |
| 0.48 | 16/17 | 7/8 |
| 0.50 | 17/17 | 6/8 |
| 0.52 | 17/17 | 5/8 |
| 0.54 | 17/17 | 4/8 |

0.52 keeps every real question but lets 3 of 8 absent questions through to the LLM. I chose recall over precision, since a blocked real question gets no answer at all. 0.52 is only about 0.02 above the worst real question (0.4992), so a new real question could be wrongly blocked.

**Holdout** (`eval/holdout.json`): 4 answerable and 4 absent questions. The chunk size and threshold were fixed at git tag `threshold-frozen-0.52`, and the holdout files were added in a later commit.

| Metric | Result |
|---|---|
| Hit@3 | 4/4 |
| Hit@5 | 4/4 |
| Real questions kept by the filter | 4/4 |
| Absent questions blocked by the filter | 3/4 |

"What vaccinations are required for kitchen staff?" scored 0.4353, closer than the worst real question, so a threshold alone cannot block it. Eight questions is directional only.

**Absent questions that reach the LLM:** 4 of 12 (33%) across both sets (3 of 8 main, 1 of 4 holdout). These rely on the prompt-level "I don't know".

**Known retrieval miss:** "How often must the Health and Safety Committee meet at a minimum?" was missed at k=5. All five top chunks came from manual page 8 (distances 0.4138 to 0.5311), not the labelled page. A possible cause is that the committee section starts on one page and the answer sits on the next, which per-page chunking separates. I have not tested this.

**Generation check** (`eval/generation_samples.md`): three questions run through the full pipeline with `GEN_MODELS=gemini-3.1-flash-lite,gemini-3.5-flash-lite`.

| Question | Type | Result |
|---|---|---|
| How often must the kitchen exhaust ventilation filters be cleaned? | Answerable | A grounded answer (weekly), with sources from the manual |
| What vaccinations are required for kitchen staff? | Absent, passes the filter (0.4353) | "I don't know." The prompt caught it |
| How many weeks of maternity leave are employees entitled to? | Absent, blocked by the filter | "I don't know." |

This is one run of three questions. It shows the prompt can catch an off-topic question that the threshold lets through, but it is not a measured refusal rate.

**Limitations**
- Small sets: 25 questions plus an 8-question holdout.
- The threshold and chunk size were chosen on the 25-question set. The holdout is too small to confirm more than a direction.
- Retrieval is evaluated in detail. End-to-end generation is checked on a handful of questions only.
- PDFs are chunked page by page, so content that spans a page break can be split.
- Scanned PDFs without a text layer are not supported (no OCR).
- `/ingest` has no authentication. Do not expose this service publicly without adding it.
- The free Gemini tier has daily request limits per model, which is why the fallback list and the cache exist.

**Reproduce**

```bash
python -m src.eval_retrieval
python -m src.eval_holdout
```

Both scripts need the two source PDFs in `data/`. The folder's PDFs are git-ignored, so obtain them from their publishers:

- `Generic Policy and Procedure Manual HIISafe_20240117_v1.pdf`
- `WHS_Accident_incidentReportingInvestigation.pdf`

## Project structure

```
.
├── src/
│   ├── api/main.py            # FastAPI app: /health, /ingest, /query
│   ├── rag/pipeline.py        # chunking, ingestion, retrieval, grounded generation
│   ├── rag/llm.py             # Gemini call with model fallback, retries and cache
│   ├── eval_retrieval.py      # Hit@k, chunk-size experiment, threshold sweep
│   ├── eval_holdout.py        # holdout evaluation
│   ├── generation_samples.py  # end-to-end samples
│   ├── check_corpus.py        # keyword search across the PDFs
│   └── check_models.py        # list or test the Gemini models for your key
├── tests/                     # chunking and API tests
├── eval/                      # question sets and results
├── Dockerfile
├── docker-compose.yml
├── .env.example
├── pytest.ini
└── requirements.txt
```