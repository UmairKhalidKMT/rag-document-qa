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

*Threshold: DISTANCE_THRESHOLD=0.52*, chosen from the sweep below (500/100 setup). It keeps 17/17 answerable questions and blocks 5/8 absent ones, so 3 of 8 absent questions (38%) pass the filter and rely on the prompt-level "I don't know". I chose recall over precision: wrongly blocking a real question gives the user no answer at all. 0.52 is only about 0.02 above the worst answerable question (0.4992), so a new real question could be wrongly blocked. A value of 0.50 would block one more absent question but leaves almost no margin. The threshold was tuned on the same 25 questions, so see the holdout results for an unbiased check.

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