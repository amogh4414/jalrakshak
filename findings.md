# Dataset analysis

## Recommended source — Kaggle Water Quality by Aditya Kadiwal

The published schema has 3,276 rows, nine numeric physicochemical measurements and a binary target. `Potability=1` means labeled potable and `0` means labeled non-potable. Published counts are 1,278 and 1,998 respectively. Use those as dataset labels. The sources examined do not document traceable lab adjudication, sampling sites, sampling times or independent microbiological results. Regression targets are existing continuous measurements with observed values. There is no ground-truth anomaly label or cluster label. [Publisher dataset](https://www.kaggle.com/datasets/adityakadiwal/water-potability) · [Published dataset profile](https://journal.multitechpublisher.com/index.php/ijist/article/download/1874/2072/8198#page=6)

| Canonical CSV/API key | Meaning and unit for dictionary review | Reported missing |
|---|---|---:|
| `ph` | pH, unitless | 491 (15.0%) |
| `Hardness` | Hardness, mg/L | 0 |
| `Solids` | Total dissolved solids, source ppm | 0 |
| `Chloramines` | Chloramines, confirm source ppm/mg/L convention | 0 |
| `Sulfate` | Sulfate, mg/L | 781 (23.8%) |
| `Conductivity` | Conductivity, µS/cm | 0 |
| `Organic_carbon` | Total organic carbon, confirm source ppm/mg/L convention | 0 |
| `Trihalomethanes` | Verify concentration convention with source metadata before offering real-sample entry | 162 (4.9%) |
| `Turbidity` | Turbidity, NTU | 0 |
| `Potability` | Binary label, training/evaluation only | 0 |

Kaggle version 3 metadata captured in a historical export lists **CC0: Public Domain**. The current primary dataset page returned no readable metadata and direct downloads were unreachable from this shell. Missing counts are a published profile, not a fresh CSV calculation. At kickoff record the official source version, license notice and file checksum, and reproduce row/class counts, null counts, duplicates, ranges and available units. Preserve source values and flag unresolved unit ambiguity. Use source-scale examples for affected fields without unit conversion or comparison to regulatory limits. Identify distributions or missingness that differ by label on train. [Historical Kaggle metadata export](https://huggingface.co/datasets/loubnabnl/kaggle_scripts_new_format_subset/viewer) · [Column description cross-reference](https://github.com/akey7/water-potability-modeling)

## UCI candidate — Water Treatment Plant

The booklet suggests searching UCI and does not name a specific UCI dataset. This candidate has 527 daily records and documents 38 numerical attributes for stages of a wastewater plant. Its stated objective concerns plant operating state and faults. The public repository page does not establish that a ground-truth state label is distributed in the file. Input or output pH could be a continuous target for plant monitoring, with downstream variables and derived efficiencies screened for target leakage. There is no drinking-water potability label documented. Keep it out of the shared Kaggle application and any pooled benchmark.

UCI lists **CC BY 4.0** with attribution to Manel Poch (1993), DOI 10.24432/C5FS4C. The landing page says there are no missing values, while a study of the archived dataset reports missing entries. Direct access to the raw file was unavailable during planning, so the discrepancy and exact counts remain unresolved. If reconsidered, inspect the downloaded file for blanks and sentinel tokens, verify dates and target availability, and use chronological evaluation. [UCI dataset record](https://archive.ics.uci.edu/dataset/106/water+treatment+plant) · [Archived-data study](https://www.inf.ed.ac.uk/publications/online/0122.pdf#page=16)

## Evidence boundary

Compare regression and classification against trivial baselines. Technical feasibility does not imply strong predictive signal. The Kaggle holdout can test reproduction of dataset labels and measured targets only. Potential distribution shift, missing hazards, uncertain units and limited provenance rule out using this prototype as a certification tool. WHO treats operational monitoring and verification as distinct activities, with microbial and chemical testing selected for the water system. [WHO verification guidance](https://cdn.who.int/media/docs/default-source/wash-documents/water-safety-and-quality/dwq-guidelines-4/gdwq_4ed_with_third-addenda_water-safety-plans.pdf#page=21)
