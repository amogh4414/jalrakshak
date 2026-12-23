# Dataset Acquisition Instructions

Raw CSV files (`data/water_potability.csv`, `data/cleaned.csv`), row-level evaluation CSVs (`screening_predictions.csv`, `heldout_disagreements.csv`, `regression_predictions.csv`, `demo_samples.csv`), and `frontend/evaluation_snapshot.json` are **intentionally excluded** from `JalRakshak_Final_Submission` because current primary Kaggle redistribution rights could not be independently verified.

> Archived Kaggle v3 metadata cites **CC0: Public Domain** (attributed to Aditya Kadiwal, *Water Quality / Water Potability*), but always verify live license terms before redistributing raw records.

## Sources

- **Primary Publisher:** [Kaggle — Water Quality / Water Potability (Aditya Kadiwal)](https://www.kaggle.com/datasets/adityakadiwal/water-potability)
- **Pinned Audit Mirror:** [jefftrojan/water-quality-analysis (`water_potability.csv`)](https://github.com/jefftrojan/water-quality-analysis/blob/f871f41ee6dabb8b7a1b219842461c8f82bdab28/water_potability.csv)
- **Cross-Check Mirror:** [MainakRepositor/Datasets (`water_potability.csv`)](https://github.com/MainakRepositor/Datasets/blob/master/water_potability.csv)

## Expected File Format & Verification Hashes

- **Expected path for running tests:** `Member_4/backend/data/water_potability.csv`
- **Columns (exact order):** `ph,Hardness,Solids,Chloramines,Sulfate,Conductivity,Organic_carbon,Trihalomethanes,Turbidity,Potability`
- **Rows:** `3,276`
- **Git blob ID:** `c1b0aa938198f6976c0216c14fec19c7a4c966e2`
- **Raw SHA-256:** `904004bde729bfe3d2e195f46343bceead09e32a0eb95bb8184e7e20e029b2bf`
- **Expected `cleaned.csv` SHA-256 (`split_id`, CRLF):** `44a7bf61ee90a80f498421e4d46af285b3b122e084063a31089fa28298a4e6ad`

## Reproduce the Frozen Split

From `Member_4/backend/`:

```powershell
Get-FileHash -Algorithm SHA256 data\water_potability.csv
$env:OMP_NUM_THREADS = '2'
$env:OPENBLAS_NUM_THREADS = '2'
python -m jalrakshak.member3_data data/water_potability.csv --source https://github.com/jefftrojan/water-quality-analysis/blob/f871f41ee6dabb8b7a1b219842461c8f82bdab28/water_potability.csv
```

> Cross-platform tip: On Linux/macOS, use Member 3's updated `Member_3/src/member3_data.py` (which sets `lineterminator="\r\n"`) so the SHA-256 `split_id` matches the Windows-generated artifact manifests byte-for-byte.
