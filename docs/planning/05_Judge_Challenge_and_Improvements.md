# JalRakshak — Judge Challenge, Limitations and Improvements

## Critical judge verdict

Your concept is stronger than a generic classifier, but judges will attack five points: dataset validity, arbitrary triage weights, modest predictive performance, unproven social impact and whether batch triage distracts from mandatory single-sample integration. Address these before adding features.

## Weaknesses and practical improvements

| Weakness | Judge attack | Practical improvement | Priority |
|---|---|---|---|
| Kaggle label/distributions may not represent drinking water | “Why should anyone trust this?” | State screening-only positioning; show dataset audit; keep reference standards separate; never certify safety | P0 |
| No microbiological measurement | “Chemical parameters cannot prove potability.” | Explicitly state microbial safety is unassessed and lab confirmation is required | P0 |
| Composite weights look arbitrary | “Why 45/25/15/15?” | Label as initial operational assumptions; ablate classifier-only vs composite with Precision@K/capture; adjust on validation only | P0 |
| Signals may double-count similar information | “Is this just the classifier four times?” | Show disagreement cases and component contributions; report correlation/overlap of component ranks | P1 |
| Accuracy may be only about 0.65–0.72 | “The model is weak.” | Report PR-AUC, recall, balanced accuracy, calibration/Brier and ranking capture; explain published results and leakage-free evaluation | P0 |
| Regression signal may be near zero | “Why include a useless regressor?” | Target tournament, mean baseline, MAE improvement and residual-as-consistency-check framing | P0 |
| Anomaly has no ground truth | “How do you know anomalies are contamination?” | Say unusualness only; show profile deviations and verify-measurement action; sensitivity-test contamination rate | P0 |
| Clusters may be arbitrary | “Why these groups?” | Silhouette, stability across seeds, sizes, centroid profiles; descriptive names only | P0 |
| Batch queue is not explicitly mandatory | “Did you meet Member 4 requirements?” | Single-sample flow must display regression, classification, anomaly, summary, validation and limitation notice; batch is an enhancement | P0 |
| Demo cases may be cherry-picked | “Show a random/held-out case.” | Preload held-out batch; disclose selection rule; include routine, P1, disagreement and invalid cases | P1 |
| Missing-data gate may disadvantage low-resource sources | “Will poor records always be deprioritised?” | Separate verify queue from low priority; audit missingness/flags by source if metadata exists | P1 |
| Social impact is hypothetical | “Where is user validation?” | Present impact as hypothesis with prospective metrics; do not invent savings or health outcomes | P0 |
| Competitors are mature | “Why not buy KETOS/Klir?” | Position as low-cost decision layer for existing records, not replacement for instruments, compliance systems or labs | P1 |

## ML limitations to state plainly

1. **Label validity:** Potability in the file is a dataset label, not regulatory certification.
2. **Missing hazards:** No E. coli/coliform or many region-specific contaminants are included.
3. **Domain shift:** Performance on Kaggle rows may not transfer to local sources, seasons, labs, units or instruments.
4. **Calibration:** A risk score is useful only if predicted probabilities approximately match observed frequencies; report Brier score/calibration.
5. **Missingness:** Imputation can hide measurement problems; retain missingness flags.
6. **Anomaly ambiguity:** Unusual can mean novel contamination, benign rare profile or measurement error.
7. **Clustering:** Clusters are descriptive partitions, not natural safety classes.
8. **Regression:** Predicting one parameter from others does not establish causality or recover a missing lab result reliably.
9. **Thresholds:** Operating thresholds depend on lab capacity and error costs; there is no universal ML threshold for safety.
10. **Feedback:** If only P1 samples receive confirmation, future training data become selection-biased unless routine samples are also audited.

## Reference-range caution

Do not introduce unsupported thresholds. If IS 10500 values are displayed, cite the source, show acceptable versus permissible limits correctly, confirm units and label the panel as a reference check separate from ML output. Because Kaggle distributions conflict with ordinary drinking-water ranges, do not blend reference exceedance into the demo priority score without a unit/provenance confirmation step.

## What to cut if behind

Cut SHAP, DBSCAN, what-if sliders, maps and extra visualisations before cutting leakage-free evaluation, mandatory outputs, batch ranking, explanations or demo rehearsal.

## Winning evidence slide

Show one table with: regression MAE/RMSE/R2 versus baseline; classifier PR-AUC, recall, F1, confusion matrix and Brier score; anomaly overlap/disagreement counts; cluster silhouette/stability; and Precision@K/capture for classifier-only versus composite queue. This is more persuasive than a single accuracy number.
