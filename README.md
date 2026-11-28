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

**Holdout** (`eval/holdout.json`): 4 answerable and 4 absent questions, written after the settings were frozen (git tag `threshold-frozen-0.52`) and run once with no changes afterwards.
- Hit@3: `<x>/4`, Hit@5: `<x>/4`, real questions kept by the filter: `<x>/4`.
- Absent blocked: `<3>/4`. "What vaccinations are required for kitchen staff?" scored 0.4353, closer than the worst real question, so a threshold alone cannot block it.
- Eight questions is directional only.

**Absent questions that reach the LLM:** 4 of 12 (33%) across both sets (3 of 8 main, 1 of 4 holdout). These rely on the prompt-level "I don't know".

**Known retrieval miss:** "How often must the Health and Safety Committee meet?" was missed at k=5. All five top chunks came from manual page 8 (distances 0.41 to 0.53). The page 9 chunk that starts at the attendance rules ranks 6th (0.5411), one place outside the top 5. A possible cause is that the committee section starts on page 8 and its answer is on the next page, which per-page chunking separates. I have not tested this.

**Generation check:** `<fill in after the three API calls: model used, three questions, outcomes>`.

**Limitations**
- Small sets: 25 questions plus an 8-question holdout.
- Threshold and chunk size were chosen on the 25-question set. The holdout was written after freezing, but it is too small to confirm more than a direction.
- Retrieval is evaluated in detail. End-to-end generation is checked on a handful of questions only.

**Reproduce**
```
python -m src.eval_retrieval
python -m src.eval_holdout
```
Both PDFs go in `data/` and are not included in this repo.

| File | Where to get it |
|---|---|
| Generic WHS Policy and Procedures Manual (HIISafe, v1, Jan 2024) | `<your link>` |
| Accident/Incident Reporting and Investigation Procedures | `<your link>` |