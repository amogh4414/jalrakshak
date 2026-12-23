# Data Dictionary — JalRakshak

Canonical case-sensitive keys shared across CSV files, `member*.py`, `API_CONTRACT.md`, `MOBILE_API_CONTRACT.md`, web portals, and the Android application.

| Key | Display Unit | Valid API Input | Nullable? | Missing in Raw (`n=3,276`) | Notes / Source Ambiguity |
|---|---|---|---|---:|---|
| `sample_id` | string | Optional, printable (`<=128` chars in Analyst) | Yes | N/A | Display identifier only; never a model feature |
| `ph` | pH | Finite `0 <= ph <= 14` | Yes (max 1 blank total) | 491 (15.0%) | Regression target; predictor for classification/anomaly/clustering |
| `Hardness` | mg/L | Finite `>= 0` | No | 0 | Calcium/magnesium hardness |
| `Solids` | source ppm | Finite `>= 0` | No | 0 | Total dissolved solids; preserve source scale (no conversion) |
| `Chloramines` | source scale | Finite `>= 0` | No | 0 | Confirm ppm vs mg/L convention before real-world use |
| `Sulfate` | mg/L | Finite `>= 0` | Yes (max 1 blank total) | 781 (23.8%) | Highest missingness feature |
| `Conductivity` | µS/cm | Finite `>= 0` | No | 0 | Electrical conductivity |
| `Organic_carbon` | source scale | Finite `>= 0` | No | 0 | Total organic carbon; confirm ppm vs mg/L convention |
| `Trihalomethanes` | source scale | Finite `>= 0` | Yes (max 1 blank total) | 162 (4.9%) | Verify concentration convention before real-sample entry |
| `Turbidity` | NTU | Finite `>= 0` | No | 0 | Optical cloudiness |
| `Potability` | `{0, 1}` | **Rejected by API (`422`)** | No (raw only) | 0 | Dataset label only (`0`=non-potable `1,998`, `1`=potable `1,278`); no documented lab adjudication |

## Derived Columns in `data/cleaned.csv` (Generated Locally)

| Column | Type | Meaning |
|---|---|---|
| `row_id` | string | Stable ID `WQ-0001` .. `WQ-3276` assigned before splitting |
| `split` | string | Deterministic partition: `train` (`1,965`), `validation` (`655`), `test` (`656`) |
