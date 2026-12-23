# JalRakshak — Judge Q&A

1. **Is the water safe if no model flags it?** No. Outputs are screening indicators. Only accredited laboratory testing, including microbiology, can assess drinking-water safety.
2. **Why is accuracy modest?** Features correlate weakly with the label; published results are similar. We report precision/recall at a review budget instead of hiding behind accuracy.
3. **Why recall only 45.8%?** Threshold was chosen for a 40% validation review capacity. Raising capacity raises recall and workload; sensitivity analysis quantifies that tradeoff.
4. **Why keep weak pH regression?** It is a required component and honest context; MAE 1.236 vs baseline 1.237, R² 0.007. We do not use it as a measurement or escalation trigger.
5. **Why can classifier and anomaly detector disagree?** One predicts a dataset label; the other measures statistical unusualness. 57 test samples were anomaly-only.
6. **Does combining models improve accuracy?** Not proven. It improves triage coverage and explanation; prospective lab outcomes are needed to prove benefit.
7. **How was leakage prevented?** Frozen stratified split, duplicate audit, imputers/scalers fitted on train only, thresholds/cluster k selected on validation, test reserved for reporting.
8. **Why k=2 clusters?** Best validation silhouette with minimum cluster size; silhouette 0.075 still means weak, overlapping profiles.
9. **Can a cluster be called unsafe?** No. Profiles are descriptive, mainly dissolved-solids differences.
10. **What about missing values?** Train-median imputation; API allows at most one missing among pH, Sulfate, THM and validates ranges.
11. **What if units are wrong?** No silent conversion. Units are labelled, validation rejects implausible pH, and standards comparisons require unit confirmation.
12. **Dataset provenance?** Kaggle Water Quality by Aditya Kadiwal, archived CC0 metadata; sampling/label adjudication undocumented, distributions conflict with some reference ranges — hence screening only.
13. **How is citizen data protected?** Verified accounts, server-side role/job authorization, reporters see only their complaints and published summaries, secure cookies/CSRF, no raw scores to citizens.
14. **Photo evidence status?** Frontend capture/preview/EXIF-stripping works; backend multipart persistence is pending and UI states photo not uploaded until endpoint exists.
15. **Is Gemini live?** Deterministic grounded Analyst is tested. Gemini is optional server-side section selection; live generation not yet verified, fallback always available.
16. **How does this differ from KETOS/Klir/Aquasight/JJM?** Those provide instruments, compliance or national field/lab systems. JalRakshak is a low-cost triage layer over existing records that complements them.
17. **Android status?** Native Kotlin/Compose client integrated via HTTPS bearer API and mobile contract; insert real screenshots before presenting.
18. **What would you validate next?** Prospective study against accredited lab outcomes: capture in top-K queue, time to decision, workload per confirmed adverse result, performance by locality.
19. **Why 11 languages?** Community reporting must be accessible; manual choice persists and location only suggests a language with consent.
20. **Biggest risk?** Domain shift from historical dataset to local water. Mitigation: human review, lab confirmation, local validation before operational reliance.
