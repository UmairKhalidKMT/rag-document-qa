# Retrieval-Only Evaluation (Top-3 Chunks, No LLM Generation)

## Q1: What types of accidents or incidents must be reported under this procedure?
- Expected: `[('WHS_Accident_incidentReportingInvestigation.pdf', 4)]` -> **HIT**
- Best distance: `0.3534`
  1. `WHS_Accident_incidentReportingInvestigation.pdf` | page `4` | distance: `0.3534`
  2. `WHS_Accident_incidentReportingInvestigation.pdf` | page `1` | distance: `0.3729`
  3. `WHS_Accident_incidentReportingInvestigation.pdf` | page `3` | distance: `0.3733`

## Q2: Who is responsible for reporting an incident or injury when it happens?
- Expected: `[('WHS_Accident_incidentReportingInvestigation.pdf', 1)]` -> **HIT**
- Best distance: `0.3362`
  1. `WHS_Accident_incidentReportingInvestigation.pdf` | page `1` | distance: `0.3362`
  2. `WHS_Accident_incidentReportingInvestigation.pdf` | page `1` | distance: `0.3375`
  3. `Generic Policy and Procedure Manual HIISafe_20240117_v1.pdf` | page `19` | distance: `0.359`

## Q3: What immediate actions or first-aid steps are required after an incident?
- Expected: `[('Generic Policy and Procedure Manual HIISafe_20240117_v1.pdf', 20), ('Generic Policy and Procedure Manual HIISafe_20240117_v1.pdf', 27)]` -> **HIT**
- Best distance: `0.3855`
  1. `Generic Policy and Procedure Manual HIISafe_20240117_v1.pdf` | page `27` | distance: `0.3855`
  2. `Generic Policy and Procedure Manual HIISafe_20240117_v1.pdf` | page `20` | distance: `0.4202`
  3. `Generic Policy and Procedure Manual HIISafe_20240117_v1.pdf` | page `16` | distance: `0.4278`

## Q4: How and to whom are incidents or hazards reported?
- Expected: `[('WHS_Accident_incidentReportingInvestigation.pdf', 1)]` -> **HIT**
- Best distance: `0.3151`
  1. `WHS_Accident_incidentReportingInvestigation.pdf` | page `1` | distance: `0.3151`
  2. `WHS_Accident_incidentReportingInvestigation.pdf` | page `1` | distance: `0.3473`
  3. `Generic Policy and Procedure Manual HIISafe_20240117_v1.pdf` | page `19` | distance: `0.3494`

## Q5: What are the reporting timelines or deadlines for serious or notifiable incidents?
- Expected: `[('WHS_Accident_incidentReportingInvestigation.pdf', 2)]` -> **HIT**
- Best distance: `0.4368`
  1. `WHS_Accident_incidentReportingInvestigation.pdf` | page `2` | distance: `0.4368`
  2. `WHS_Accident_incidentReportingInvestigation.pdf` | page `1` | distance: `0.457`
  3. `WHS_Accident_incidentReportingInvestigation.pdf` | page `1` | distance: `0.4866`

## Q6: How is an incident investigation conducted and what is documented?
- Expected: `[('WHS_Accident_incidentReportingInvestigation.pdf', 2)]` -> **HIT**
- Best distance: `0.4091`
  1. `WHS_Accident_incidentReportingInvestigation.pdf` | page `2` | distance: `0.4091`
  2. `WHS_Accident_incidentReportingInvestigation.pdf` | page `1` | distance: `0.4151`
  3. `WHS_Accident_incidentReportingInvestigation.pdf` | page `2` | distance: `0.4343`

## Q7: What corrective or preventive actions are taken after an investigation?
- Expected: `[('WHS_Accident_incidentReportingInvestigation.pdf', 2)]` -> **HIT**
- Best distance: `0.4283`
  1. `WHS_Accident_incidentReportingInvestigation.pdf` | page `2` | distance: `0.4283`
  2. `WHS_Accident_incidentReportingInvestigation.pdf` | page `2` | distance: `0.4427`
  3. `Generic Policy and Procedure Manual HIISafe_20240117_v1.pdf` | page `19` | distance: `0.4457`

## Q8: What is the maximum fine for failing to notify the regulator?
- Expected: `None` -> **ABSENT (should say I don't know)**
- Best distance: `0.65`
  1. `Generic Policy and Procedure Manual HIISafe_20240117_v1.pdf` | page `26` | distance: `0.65`
  2. `WHS_Accident_incidentReportingInvestigation.pdf` | page `2` | distance: `0.6872`
  3. `Generic Policy and Procedure Manual HIISafe_20240117_v1.pdf` | page `12` | distance: `0.6971`

## Q9: What is the staff uniform policy?
- Expected: `None` -> **ABSENT (should say I don't know)**
- Best distance: `0.488`
  1. `Generic Policy and Procedure Manual HIISafe_20240117_v1.pdf` | page `4` | distance: `0.488`
  2. `Generic Policy and Procedure Manual HIISafe_20240117_v1.pdf` | page `4` | distance: `0.5343`
  3. `Generic Policy and Procedure Manual HIISafe_20240117_v1.pdf` | page `7` | distance: `0.5374`

## Q10: How many weeks of maternity leave are employees entitled to?
- Expected: `None` -> **ABSENT (should say I don't know)**
- Best distance: `0.6908`
  1. `Generic Policy and Procedure Manual HIISafe_20240117_v1.pdf` | page `22` | distance: `0.6908`
  2. `Generic Policy and Procedure Manual HIISafe_20240117_v1.pdf` | page `26` | distance: `0.6913`
  3. `Generic Policy and Procedure Manual HIISafe_20240117_v1.pdf` | page `27` | distance: `0.6924`

## Threshold summary
- Largest best-distance among answerable questions: `0.4368`
- Smallest best-distance among absent questions: `0.488`
- Clean gap. Pick a threshold between `0.4368` and `0.488`.
