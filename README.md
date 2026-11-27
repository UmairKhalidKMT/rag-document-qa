# Evaluation

Retrieval is evaluated on its own, without calling the LLM, so runs are fast and repeatable.

*Dataset* (`eval/questions.json`): 25 hand-written questions over two PDFs: a 44-page generic WHS policy manual (NSW) and a 7-page incident reporting procedure (SA).
- 17 answerable questions, each labelled with the file and page(s) holding the answer, verified by reading the PDFs.
- 8 absent questions whose answers are in neither document. Four are plausible-but-absent (a fine, record retention, a contractor penalty, a named role). Absence was checked with keyword search and by reading.

*Metrics*
- Hit@k: the labelled (file, page) appears in the top k retrieved chunks.
- Absent questions are used to calibrate the distance threshold.

*Chunk size experiment* (MiniLM embeddings, cosine distance)

| Chunk size | Overlap | Chunks | Hit@3 | Hit@5 |
|---|---|---|---|---|
| 500 | 100 | 374 | 82% (14/17) | 94% (16/17) |
| 1000 | 200 | 202 | 71% (12/17) | 88% (15/17) |

I kept 500/100. The gap is only 1 to 2 questions out of 17, so it is a modest advantage.

*Threshold*: `DISTANCE_THRESHOLD=0.52`. The distance scores of answerable and absent questions overlap (worst answerable 0.50, closest absent 0.38), so the threshold is only a loose pre-filter. At 0.46 it blocked 7/8 absent questions but also wrongly blocked 2 real ones, so I chose 0.52 to keep all real questions. The prompt-level "I don't know" instruction is the main safeguard.

*Limitations*
- Small set (25 questions), so one question is worth about 6 points.
- The threshold was tuned on the same questions it is evaluated on.
- Retrieval only. End-to-end answer quality (Gemini) is not measured yet.
- Remaining miss at k=5: the committee-meeting-frequency question (state what you found with the command above).

*Reproduce*
```
python -m src.eval_retrieval
```
Put the two PDFs in `data/`. The HIISafe manual is not included in this repo because of its terms of use.