# Problem B — The Verifier

## Deliverables
- `answers.json`: Verdicts, calibrated confidences (`0.34`–`1.0`), primary source URLs, and concise reasoning for all 30 claims (`c-01` through `c-30`) as of `2026-12-04`.
- `claims_check.json`: Expected correct count (`29`) and expected 3-class Brier score (`0.0554`).
- `research_notes.md`: Summary of primary-source evidence and verdict breakdown.

## Verification
```bash
python3 ../raw_data/problem_b/check_format.py answers.json ../raw_data/problem_b/claims.json
```
Result: `OK: answers.json is well-formed — 30 answers.`
