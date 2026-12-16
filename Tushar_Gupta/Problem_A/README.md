# Problem A — The Reconciler

## Approach
`reconcile.py` implements a 3-stage entity resolution pipeline in pure Python 3 (standard library only, zero external dependencies, offline-capable):

1. **Normalization**:
   - Cleans null-like tokens (`-`, `N/A`, etc.), folds Unicode to ASCII, normalizes punctuation and `&` -> `and`.
   - Strips multi-word and single-word legal suffixes (up to 4 tokens, e.g., `P.L.C.`, `S.A.R.L.`, `Pte. Ltd.`, `Private Limited`, `Aktiengesellschaft`) into canonical suffix groups while preserving the core name.
   - Expands common abbreviations (`Tech` -> `Technologies`, `Elec` -> `Electronics`, `Inds` -> `Industries`, `Intl` -> `International`, `Bros` -> `Brothers`, etc.).
   - Parses dates across `YYYY-MM-DD`, `DD/MM/YYYY`, `MM/DD/YYYY` (handling ambiguous slash dates), `D Mon YYYY`, and `YYYY`.
   - Normalizes cities (including 3-letter prefix codes like `SIN`, `DEN`, `BIR` and aliases like `Munchen`/`Munich`) and extracts city fallback from `address_line`.

2. **Multi-Key Blocking**:
   - Indexes `register_b.csv` by compact core name, sorted token key, distinctive tokens, consonant skeletons (for typo tolerance), `registry_ref` numeric suffix, normalized address, and `(jurisdiction, city_prefix, exact_date)`.

3. **Multi-Field Scoring & Multiplicity**:
   - Scores name similarity (bigram-Dice prefilter + `SequenceMatcher` + token Jaccard + distinctive-token overlap), suffix compatibility, jurisdiction, city, address, incorporation date compatibility, and `registry_ref` corroboration.
   - Supports 1-to-many / many-to-many duplicate matches by retaining near-ties within `0.05` of the best score or `name_sim >= 0.96`.

## Measured Performance (Full 50,000 x 50,000 Dataset)
- **Runtime**: 16.99 seconds (17.33 seconds wall time; isolated `python -I` single-threaded pure Python, well under the 90s single-core limit)
- **Total matched pairs**: 30,617
- **Sample Evaluation (`sample_key.csv`, 2,500 A-records / 1,649 gold pairs)**:
  - TP = 1,520 | FP = 49 | FN = 129
  - **Precision**: 0.9688
  - **Recall**: 0.9218
  - **F1**: 0.9447
- **Format Check (`check_format.py`)**: Passed (`OK: matches.csv is well-formed — 30,617 unique pairs.`)

## Limitations
- Renamed companies with missing incorporation dates or missing addresses cannot be linked without a name signal.
- `sample_key.csv` covers 2,500 A-records (5% of the dataset); performance on unseen test files depends on similar noise/schema characteristics.
