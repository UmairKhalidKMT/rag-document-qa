# Day 7: Retrieval evaluation

17 answerable and 8 absent questions. Hit@k = the correct (file, page) is among the top k retrieved chunks.

| Chunk size | Overlap | Chunks | Hit@3 | Hit@5 | Worst answerable | Closest absent | Gap |
|---|---|---|---|---|---|---|---|
| 500 | 100 | 374 | 14/17 (82%) | 16/17 (94%) | 0.4992 | 0.3762 | -0.123 |
| 1000 | 200 | 202 | 12/17 (71%) | 15/17 (88%) | 0.5179 | 0.3517 | -0.1662 |

## Chunk 500 / overlap 100
- At DISTANCE_THRESHOLD=0.52: kept 17/17 answerable, blocked 5/8 absent.
- NO clean gap: the groups overlap.
- Missed at k=5:
  - How often must the Health and Safety Committee meet at a minimum?

### Threshold sweep
| Threshold | Real kept | Absent blocked | Absent passing to the LLM |
|---|---|---|---|
| 0.40 | 11/17 | 7/8 | 1 |
| 0.44 | 15/17 | 7/8 | 1 |
| 0.46 | 15/17 | 7/8 | 1 |
| 0.48 | 16/17 | 7/8 | 1 |
| 0.50 | 17/17 | 6/8 | 2 |
| 0.52 | 17/17 | 5/8 | 3 |
| 0.54 | 17/17 | 4/8 | 4 |
| 0.56 | 17/17 | 4/8 | 4 |

### Absent questions at threshold 0.52
- `0.65` blocked: What is the maximum fine for failing to notify the regulator?
- `0.5691` blocked: How many years must injury records be kept before they can be destroyed?
- `0.5126` PASSES to the LLM: What penalty applies to a contractor who does not provide insurance certificates?
- `0.3762` PASSES to the LLM: What are the duties of the Chief Safety Officer?
- `0.5352` blocked: What is the procedure for reporting a cyber security breach?
- `0.488` PASSES to the LLM: What is the staff uniform policy?
- `0.6908` blocked: How many weeks of maternity leave are employees entitled to?
- `0.5679` blocked: What is the policy on working from home?
- Worst answerable question: `0.4992` (How often are fire extinguishers and hose reels checked?)

## Chunk 1000 / overlap 200
- At DISTANCE_THRESHOLD=0.52: kept 17/17 answerable, blocked 6/8 absent.
- NO clean gap: the groups overlap.
- Missed at k=5:
  - What corrective or preventive actions are taken after an investigation?
  - How often must the incident reporting procedure be reviewed?

### Threshold sweep
| Threshold | Real kept | Absent blocked | Absent passing to the LLM |
|---|---|---|---|
| 0.40 | 9/17 | 7/8 | 1 |
| 0.44 | 15/17 | 7/8 | 1 |
| 0.46 | 16/17 | 7/8 | 1 |
| 0.48 | 16/17 | 7/8 | 1 |
| 0.50 | 16/17 | 6/8 | 2 |
| 0.52 | 17/17 | 6/8 | 2 |
| 0.54 | 17/17 | 5/8 | 3 |
| 0.56 | 17/17 | 4/8 | 4 |

### Absent questions at threshold 0.52
- `0.6916` blocked: What is the maximum fine for failing to notify the regulator?
- `0.5495` blocked: How many years must injury records be kept before they can be destroyed?
- `0.4947` PASSES to the LLM: What penalty applies to a contractor who does not provide insurance certificates?
- `0.3517` PASSES to the LLM: What are the duties of the Chief Safety Officer?
- `0.5978` blocked: What is the procedure for reporting a cyber security breach?
- `0.5279` blocked: What is the staff uniform policy?
- `0.7065` blocked: How many weeks of maternity leave are employees entitled to?
- `0.6154` blocked: What is the policy on working from home?
- Worst answerable question: `0.5179` (How often are fire extinguishers and hose reels checked?)
