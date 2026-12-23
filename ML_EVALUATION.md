# JalRakshak model evaluation and missing-measurement screening

The four original screening artifacts remain the active defaults. The separate
candidate artifacts are executable and were compared on the original frozen
split. The Operations and reference dashboards request the validated
missing-measurement policy. On the current data it requires laboratory testing
whenever a measurement is unavailable.

## Dataset and split

The bundled Water Potability dataset has 3,276 rows and a binary
`Potability` dataset label. The training, validation and holdout partitions
contain 1,965, 655 and 656 rows. The source does not document enough site, date,
sampling or adjudication detail to validate geographical transfer or to treat
the label as a drinking-water determination. The fixed holdout was excluded
from fitting, model selection, calibration and threshold selection in these
runs. Earlier project reports evaluated that partition.

All nine inputs are quantitative. No categorical encoding was needed.
Preprocessors are fit inside training folds. The experiments compare median
imputation, missingness indicators and native missing-value handling where
supported. Scaling applies to distance, discriminant and regularized models.
The quadratic Ridge and Logistic Regression candidates add squared terms and
interactions inside the pipeline. All measured features were retained because
there was no independently established improvement from dropping a variable.
The pH regressors use only the other eight measurements and never train on
an imputed pH target. See [dataset audit](evaluation/dataset_audit.json).

## Screening model results

### Classifier

Class 0 is the dataset label used for review prioritization. Randomized search
used five stratified training folds and selected by training-fold average
precision. Sigmoid calibration used out-of-fold training predictions and one
final fitted estimator. A fixed validation cutoff allows at most 40% of
validation samples into the classifier review queue. Candidate metrics were
computed before scoring the fixed holdout.

| Scope | Model | Class-0 precision | Recall | F1 | ROC-AUC | PR-AUC | Average precision | Brier |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Validation | Incumbent RF | .7395 | .4825 | .5840 | .6672 | .7402 | .7411 | .2159 |
| Validation | Tuned calibrated RF | .7557 | .4950 | .5982 | .6774 | .7496 | .7504 | .2133 |
| Holdout | Incumbent RF | .7349 | .4575 | .5639 | .6665 | .7298 | .7307 | .2160 |
| Holdout | Tuned calibrated RF | .7253 | .4225 | .5340 | .6596 | .7391 | .7399 | .2148 |

Compared Logistic Regression, RBF SVM, regularized QDA, Random Forest, Extra
Trees and histogram gradient boosting. SVM led mean training CV AP (.7645).
The Random Forest won the validation review policy with 144 trees, maximum
depth 8, minimum leaf 5, feature fraction .7, balanced class weights, and
median imputation with missingness indicators. Sigmoid calibration improved its
validation Brier score from .2210 to .2133. The validation cutoff was .6678183.
The candidate artifact was 780,018 bytes versus 1,644,638 bytes. On this
machine its measured single-row-model median was 7.35 ms versus 11.33 ms.
The holdout review rate dropped from 38.0% to 35.5% at the fixed cutoffs. The
tuned threshold caught 169 of 400 class-0 cases versus 183 for the incumbent.
Retain the incumbent. Scores concern the source dataset label.
[Complete classifier comparison and hyperparameters](artifacts/tuned-classifier/comparison.json).

### Anomaly detection

Evaluated 18 Isolation Forest combinations of tree count, sample count and
feature fraction, and three Local Outlier Factor neighbor counts. Rank
stability and flag-set Jaccard were measured against three 80% training
refits. The detector received measurements only. `contamination=auto`
and `contamination=0.10` returned identical raw Isolation Forest scores
for the selected configuration. The application sets its separate cutoff on
validation raw scores. The LOF and tuned Isolation Forest validation flag
fractions satisfy the 10% experimental cap.

| Model | Validation flag Jaccard | Holdout flag rate | Both flags | Classifier only | Anomaly only |
|---|---:|---:|---:|---:|---:|
| Incumbent Isolation Forest | .681 | 10.8% | 14 | 235 | 57 |
| Tuned Isolation Forest | .742 | 10.7% | 17 | 232 | 53 |
| LOF, 60 neighbors | .912 | 13.3% | 17 | 232 | 70 |

The best Isolation Forest used 256 trees, 256 samples per tree and 67% of
features. Disagreement counts above use the incumbent classifier. The report
also recomputes disagreement with the tuned classifier. With no verified
anomaly labels and a higher LOF flag workload, keep the incumbent.
[Anomaly comparison, thresholds and parameters](artifacts/tuned-components/anomaly_comparison.json).

### pH regression and clustering

| Held-out pH model | MAE | RMSE | R² |
|---|---:|---:|---:|
| Training median | 1.2368 | 1.6154 | -.0009 |
| Incumbent Ridge | 1.2360 | 1.6093 | .0066 |
| Tuned Extra Trees | 1.2225 | 1.5993 | .0189 |

Compared linear Ridge, quadratic Ridge, Extra Trees and histogram gradient
boosting. Extra Trees used 120 trees, minimum leaf 20, all predictors, and
unrestricted depth. Its validation MAE moved from 1.2151 to 1.2143, while RMSE
increased from 1.5535 to 1.5617. It missed the predeclared requirement of a
2% validation MAE improvement with no RMSE increase. The largest absolute
training Pearson correlation between measured pH and another measurement
was about 0.105. The holdout results indicate weak predictive signal.
[Regression comparison](artifacts/tuned-components/regression_comparison.json).

| Cluster model | Validation silhouette | Validation stability ARI | Holdout silhouette | Holdout Davies–Bouldin |
|---|---:|---:|---:|---:|
| Incumbent K-Means | .0743 | .609 | .0747 | 3.333 |
| Ward agglomerative, 2 groups | .0825 | .083 | .0842 | 3.280 |
| Full-covariance GMM, 2 components | .0755 | .703 | .0757 | 11.164 |

All distances use a common train-scaled geometry. GMM used three initializations,
regularization .0001 and a 400-iteration limit. DBSCAN did not supply useful
two-cluster coverage under the same eligibility rules. For unseen rows, DBSCAN
was extended via nearest core point within its radius and agglomerative
clustering via nearest trained centroid. Ward's small silhouette increase came
with unstable assignments. GMM's holdout groups were much less separated on
Davies–Bouldin. Keep K-Means as a descriptive profile tool.
[Clustering comparison](artifacts/tuned-components/cluster_comparison.json).

### Follow-up on the original nine measurements

The [second comparison](artifacts/profile-comparison/comparison.json) keeps the
original train-fitted median and standard deviation geometry for every score.
We tested two-group K-Means with full or reduced PCA projections, weighting by
mean squared standardized distance raised to 0.5, 1, 1.5 or 2, and Gaussian
mixtures with full, tied, diagonal and spherical covariance. Mixtures used five
initializations, up to 400 iterations and regularization 0.0001, 0.1 or 0.4.
The winner was selected on validation among models improving silhouette and
Davies–Bouldin, covering every row, with each group at least 5% of the rows
and a positive group-average silhouette. Mean stability across twelve 80%
training refits had to reach 0.60 and match or improve the incumbent.

| Two-group model | Validation silhouette | Validation stability ARI | Test silhouette | Test Davies–Bouldin |
|---|---:|---:|---:|---:|
| Frozen K-Means | 0.0743 | 0.5654 | 0.0747 | 3.333 |
| Diagonal GMM, regularization 0.4 | 0.1752 | 0.6566 | 0.2011 | 2.962 |

The new candidate's 609-row group averaged 0.2175 on test and its 47-row
group averaged −0.0123. The smaller group failed the separation check.
The model remains experimental. No further candidate was selected on test.
The earlier three-refit stability estimate used fewer seeds.

### Karnataka groundwater comparison

The [CGWB extract and provenance](EXTERNAL_WATER_DATA.md) support a separate
question about groundwater mineralization. Conductivity, total hardness and
sulfate are measured inputs. A second panel includes pH. Columns, rows and
distance geometry are held constant within each comparison. Cross-panel
differences cannot measure improvement in the original nine-field task.

| Panel and cohort | Original training rows only | Pooled training rows | CGWB training rows only |
|---|---:|---:|---:|
| Mineralization, all 1,220 later rows | 0.2466 | 0.5881 | **0.6679** |
| Mineralization, 1,103 within fold training ranges | 0.1991 | 0.5628 | **0.6271** |
| Four fields including pH, all 1,220 later rows | 0.2646 | 0.4370 | **0.5628** |

These are sample-count-weighted means of five separate held-out silhouettes.
We shuffled the 30 harmonized district names with seed 42 and made five
blocks of six. Each fold uses 18 districts for training and six for validation
from 2019–20. Six other districts supply the 2022–23 test rows. Every eligible
later record appears in one test fold. All comparisons use the same scaler
fitted to the earlier CGWB training districts for scoring. Each model fits
its own median imputer and standard scaler on its training inputs only.
The original-only comparator refits the original training subset on just
the common columns. The pooled model adds the earlier CGWB training subset.

The fixed two-group reference used K-Means, 25 initializations and seed 42.
On the mineralization panel its weighted validation silhouette was 0.6914.
Its test folds scored 0.6001, 0.4237, 0.7128, 0.8003 and 0.7331. Validation
stability ARI ranged from 0.630 to 0.905 over eight 80% district refits per
fold. Two validation folds had a group smaller than 5%. All five later test
folds had positive average silhouettes in both groups with each group at
least 5% of its fold. Stronger mean separation does not guarantee a similar
score for every district. The exploratory selector for 2, 3 or 4 groups
declined one fold and covered only 879 later samples. Its four-fold score
is excluded from the full-coverage comparison.

The optional Operations model is the fixed two-group configuration refitted
on all 818 earlier CGWB records. The 0.6679 value evaluates the cross-fitted
procedure. The final refit has no separate prospective evaluation. The API
requires all three regional inputs to be measured and within training ranges.
Applying this check independently within each evaluation fold excluded 117
later records from the secondary in-range analysis. The model never fills
missing values, modifies the original clustering or changes screening priority.
The reported values measure cluster separation only. No drinking-water
certification, contamination label or clinical accuracy follows from them.

Reproduce from the project root in fresh output directories with the pinned
dependencies. The commands leave the existing model bundles in place.

```powershell
python -m jalrakshak.optimize_profiles --output .private/reproduce-nine
python -m jalrakshak.groundwater_profiles --output .private/reproduce-cgwb
python -m unittest discover
```

[Regional metrics and fold membership](artifacts/cgwb-profiles/evaluation.json) ·
[Local model metadata](artifacts/cgwb-profiles/mineralization.json)

## Missing-measurement experiments

Previously, the pH model estimated pH separately while each screening model
used training medians for its missing inputs. The backend exposed no interval
or gate for substituting a measured parameter. The new policy accepts nulls
or omitted measurements and distinguishes measured values, validated estimates,
nominal prediction intervals and unavailable fields. It uses an estimate only
for an independently approved missingness pattern and never alters raw values.

All nine targets were compared with linear Ridge, quadratic Ridge, Extra
Trees and histogram gradient boosting using five-fold randomized CV and masked
training-fold evaluation. All 45 one- and two-field patterns were evaluated.
The original validation partition's complete cases were divided into separate
interval-calibration and gate subsets. The fixed holdout's 399 complete cases
were masked only after the candidate models were frozen. Each target had to
improve on the training median by at least 10% on both the validation gate and
holdout, achieve at least 85% empirical coverage for a nominal 90% interval,
and meet the validation interval-width and sample-count checks. These are
comparative screening criteria, with no claim of clinical or regulatory
accuracy. Masking observed values does not establish performance when field
measurements are missing for a systematic reason.

| Single missing field | Baseline median MAE | Tuned model MAE | 90% nominal interval observed coverage |
|---|---:|---:|---:|
| pH | 1.2031 | 1.1903 | 90.5% |
| Hardness | 23.8190 | 23.6027 | 92.2% |
| Solids | 7194.398 | 7158.890 | 84.5% |
| Chloramines | 1.2207 | 1.2242 | 90.0% |
| Sulfate | 30.7276 | 30.5200 | 90.0% |
| Conductivity | 65.7664 | 65.9446 | 89.2% |
| Organic carbon | 2.7927 | 2.7894 | 89.2% |
| Trihalomethanes | 12.4834 | 12.5221 | 89.7% |
| Turbidity | .5804 | .5812 | 93.0% |

Zero patterns qualified. Across all tested masks, the largest held-out MAE
improvement for any target was about 1.29%. In the pH-only mask, plugging in
the research estimate lowered classifier class-0 recall from 31.5% under
median imputation to 26.8%. Anomaly flag agreement with fully measured results
was 96.7% in both cases. These findings support abstaining and requesting
laboratory testing. [Per-pattern estimates, coverage, hyperparameters and downstream comparisons](artifacts/missing-estimation/evaluation.json).

## Reproduce locally

Run from Muse with the existing Python dependencies. Output directories must
be new. The API-compatible research classifier bundle includes frozen copies of
the other three components. The components directory stores separate research
pipelines. The missing-estimator directory stores separate target pipelines and
an approval manifest. The experimental classifiers and other components are
not promoted. The runtime loads only approved estimator targets from the
missing-estimator manifest.

```powershell
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
python -m jalrakshak.tune_classifier --iterations 16 --jobs 2 --output artifacts/retrain-classifier
python -m jalrakshak.tune_components --jobs 2 --output artifacts/retrain-components --classifier-bundle artifacts/retrain-classifier
python -m jalrakshak.train_missing --jobs 2 --output artifacts/retrain-missing
python -m unittest -v test_missing_screening test_mvp test_analyst test_analyst_conversation test_public test_mobile test_platform test_investigations
```
