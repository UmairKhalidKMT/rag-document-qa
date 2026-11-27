# Day 7: Retrieval evaluation

17 answerable and 8 absent questions. Hit@k = the correct (file, page) is among the top k retrieved chunks.

| Chunk size | Overlap | Chunks | Hit@3 | Hit@5 | Worst answerable | Closest absent | Gap |
|---|---|---|---|---|---|---|---|
| 500 | 100 | 374 | 14/17 (82%) | 16/17 (94%) | 0.4992 | 0.3762 | -0.123 |
| 1000 | 200 | 202 | 12/17 (71%) | 15/17 (88%) | 0.5179 | 0.3517 | -0.1662 |

## Chunk 500 / overlap 100
- At DISTANCE_THRESHOLD=0.46: kept 15/17 answerable, blocked 7/8 absent.
- NO clean gap: the groups overlap.
- Missed at k=5:
  - How often must the Health and Safety Committee meet at a minimum?

## Chunk 1000 / overlap 200
- At DISTANCE_THRESHOLD=0.46: kept 16/17 answerable, blocked 7/8 absent.
- NO clean gap: the groups overlap.
- Missed at k=5:
  - What corrective or preventive actions are taken after an investigation?
  - How often must the incident reporting procedure be reviewed?
