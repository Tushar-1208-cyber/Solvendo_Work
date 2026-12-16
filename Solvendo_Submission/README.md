# Solvendo Internship 2026 — Submission

## Structure
- `Problem_A/`: Company record reconciler (`reconcile.py`, `run.sh`, `matches.csv`, `claims.json`, `evaluate.py`, `requirements.txt`, `SETUP.md`, `README.md`)
- `Problem_B/`: Geopolitical claim verifier (`answers.json`, `claims_check.json`, `research_notes.md`, `README.md`)
- `prompt_history.jsonl` / `prompt_history.md`: Actual, unedited AI conversation history from this session.

## How to Run Problem A (Clean Linux, Offline)
```bash
cd Problem_A
chmod +x run.sh
./run.sh /path/to/register_a.csv /path/to/register_b.csv matches.csv
```
Requires only Python 3.8+ (standard library only, no internet or `pip` packages needed).

## How to Verify Formats
```bash
python3 path/to/problem_a/check_format.py Problem_A/matches.csv
python3 path/to/problem_b/check_format.py Problem_B/answers.json path/to/claims.json
```
