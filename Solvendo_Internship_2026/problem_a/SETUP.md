# Problem A — Setup & Execution (Clean Linux, Offline)

## Requirements
- Python 3.8 or higher (`python3`)
- No third-party packages or internet access required (standard library only).

## Run
```bash
chmod +x run.sh
./run.sh register_a.csv register_b.csv matches.csv
```

## Verify Format
```bash
python3 check_format.py matches.csv
```
