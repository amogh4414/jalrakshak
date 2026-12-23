# Dataset Acquisition Instructions

From the project root, run `python -m jalrakshak.prepare_demo --download` in the configured environment. The command verifies the pinned mirror, recreates the frozen split and generates the local row-level test exports, reference dashboard and five demo records without retraining. If you already have the audited CSV, omit `--download`.

The separate [Karnataka CGWB extract](external/README.md) is included for descriptive groundwater comparisons only.

The raw `water_potability.csv` dataset and row-level derived CSV exports are **intentionally excluded** from this Git repository because current redistribution rights on the primary Kaggle publisher page could not be independently verified at publication time.

> Archived Kaggle version 3 metadata cites **CC0: Public Domain**, attributed to Aditya Kadiwal (*Water Quality / Water Potability*), but always verify the current license terms directly before redistributing raw rows.

## Sources

- **Primary publisher:** [Kaggle — Water Quality / Water Potability (Aditya Kadiwal)](https://www.kaggle.com/datasets/adityakadiwal/water-potability)
- **Pinned mirror used for audit:** [jefftrojan/water-quality-analysis (`water_potability.csv`)](https://github.com/jefftrojan/water-quality-analysis/blob/f871f41ee6dabb8b7a1b219842461c8f82bdab28/water_potability.csv)
- **Secondary cross-check mirror:** [MainakRepositor/Datasets (`water_potability.csv`)](https://github.com/MainakRepositor/Datasets/blob/master/water_potability.csv)

## Expected File Checksums

Verify your downloaded `data/water_potability.csv` matches the audited bytes recorded in [`evaluation/dataset_audit.json`](../evaluation/dataset_audit.json):

| Check | Expected Value |
|---|---|
| Filename | `data/water_potability.csv` |
| Rows | `3,276` |
| Columns | `ph, Hardness, Solids, Chloramines, Sulfate, Conductivity, Organic_carbon, Trihalomethanes, Turbidity, Potability` |
| Git blob ID | `c1b0aa938198f6976c0216c14fec19c7a4c966e2` |
| Raw SHA-256 | `904004bde729bfe3d2e195f46343bceead09e32a0eb95bb8184e7e20e029b2bf` |
| Cleaned split SHA-256 | `44a7bf61ee90a80f498421e4d46af285b3b122e084063a31089fa28298a4e6ad` |

## Generate the Frozen Shared Split

From the repository root (Python 3.12, after installing `requirements.txt`):

```powershell
# Verify raw SHA-256
Get-FileHash -Algorithm SHA256 data\water_potability.csv

# Audit raw CSV and generate data/cleaned.csv (1,965 train / 655 validation / 656 test)
$env:OMP_NUM_THREADS = '2'
$env:OPENBLAS_NUM_THREADS = '2'
python -m jalrakshak.member3_data data/water_potability.csv --source https://github.com/jefftrojan/water-quality-analysis/blob/f871f41ee6dabb8b7a1b219842461c8f82bdab28/water_potability.csv
```

Verify the generated `data/cleaned.csv` matches `split_id` (`44a7bf61ee90a80f498421e4d46af285b3b122e084063a31089fa28298a4e6ad`) inside `artifacts/*.json` before training or running `test_mvp.py`.

## Known Data Limitations

- Missing values: `ph` (491), `Sulfate` (781), `Trihalomethanes` (162).
- Label counts: class `0` = `1,998`, class `1` = `1,278`.
- No site ID, date, sampling method, or lab adjudication metadata is present.
- Some source units (`Chloramines`, `Organic_carbon`, `Trihalomethanes`, `Solids`) remain ambiguous; no unit conversion is applied.
- Do not commit `data/*.csv`, row-level evaluation CSVs, or `frontend/evaluation_snapshot.json` (which contains all 656 holdout feature vectors) to Git.
- Note: The v3 dashboard (`frontend/app.js`) requests `/evaluation_snapshot.json` to render the Overview, Disagreements, and Analytics views. Place a locally generated copy in `frontend/evaluation_snapshot.json` (gitignored) when running the full dashboard locally; core screening, login, job workspace, CSV upload, and Analyst API endpoints operate without it.
