# Model & System Limitations — JalRakshak

> **Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.**

1. **No drinking-water certification:** JalRakshak provides exploratory prioritization signals for follow-up lab testing. It cannot declare water safe, potable, or compliant with WHO, BIS, or EPA standards.
2. **Dataset provenance & missing hazards:** The Kaggle dataset contains only 9 physicochemical numbers with no sampling location, timestamp, source type, lab adjudication, or **microbiological / heavy-metal / pathogen / pesticide / arsenic / fluoride / nitrate** measurements.
3. **Unresolved source units:** `Solids`, `Chloramines`, `Organic_carbon`, and `Trihalomethanes` carry unverified concentration conventions in the source dataset. No unit conversion is performed.
4. **Weak pH regression signal (Member 1):** Holdout Ridge MAE `1.236` vs median baseline `1.237`, RMSE `1.609`, **R² `0.007`**. Estimated pH must never replace a physical pH probe.
5. **Dataset-label classifier limits (Member 2):** Random Forest predicts historical dataset labels, not calibrated health risk. At the 40% validation review cap (`thr=0.6553`), it missed **217 of 400** class-0 holdout rows (`recall=0.458`, `precision=0.735`).
6. **No anomaly ground truth (Member 2):** Isolation Forest (`71/656` flagged, `10.8%`) measures geometric rarity only. An unusual sample may be harmless (e.g., mineral-rich water), and a contaminated sample may look statistically ordinary.
7. **Weak clustering separation (Member 3):** K-Means `k=2` holdout silhouette is **`0.075`**, with PC1+PC2 explaining only `26.5%` of training variance. Clusters reflect a weak dissolved-solids gradient and carry zero safety meaning.
8. **Median imputation limits:** Missing inputs (`ph`, `Sulfate`, `Trihalomethanes`) are filled with training medians; live requests allow at most 1 missing nullable field and warn operators to verify measurements.
9. **No temporal or grouped validation:** Without site/date IDs, generalization to new regions, seasons, or real field sensors remains untested.
10. **AI Analyst grounding & privacy:** Gemini selects approved backend section IDs only; it cannot diagnose causes, prescribe treatment, or generate uncited prose. Questions sent while Gemini is enabled leave the host toward Google's API (sample identifiers are stripped from structured payloads, and API keys are redacted).
11. **Operational boundaries:** Government referral preparation creates a local tracking record only (external submission must occur through verified channels). Secure `__Host-` browser cookies require HTTPS or localhost.
