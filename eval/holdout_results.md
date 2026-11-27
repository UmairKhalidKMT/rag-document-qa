# Holdout evaluation (threshold 0.52, chunks 500/100)

## Answerable
- Hit@3 yes | Hit@5 yes | best `0.4349` | kept | How often must the kitchen exhaust ventilation filters be cleaned?
- Hit@3 yes | Hit@5 yes | best `0.3432` | kept | What should a worker do first if they receive a telephone bomb threat?
- Hit@3 yes | Hit@5 yes | best `0.4535` | kept | Who must be advised when an injury could require medical assistance or cause loss of time from work?
- Hit@3 yes | Hit@5 yes | best `0.4003` | kept | What must a contractor do when an incident happens on site?

## Absent
- best `0.6852` | blocked | What is the maximum number of hours a worker can work in a week?
- best `0.6363` | blocked | What is the exposure limit for workplace noise?
- best `0.6805` | blocked | What is the policy on mobile phone use while driving?
- best `0.4353` | PASSES to the LLM | What vaccinations are required for kitchen staff?

## Summary
- Hit@3: 4/4
- Hit@5: 4/4
- Answerable kept by the filter: 4/4
- Absent blocked by the filter: 3/4