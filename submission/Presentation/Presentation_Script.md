# JalRakshak — Presentation Script (8–10 minutes)

**Members:** M1 slides 1–5 · M2 slides 6–10 · M3 slides 11–15 · M4 slides 16–20. Replace placeholders on slide 1 and Android screenshots on slide 15 before presenting.

## Slide 1 — Title (M1, 0:00–0:25)
“JalRakshak is an intelligent water-quality screening and investigation system — from community concerns to data-driven action. It prioritises laboratory follow-up; it does not certify drinking water.”

## Slide 2 — Problem (M1, 0:25–0:55)
Residents notice change first, but reporting is fragmented, nine chemical measurements are hard to interpret, unusual samples hide in records, and complaint-to-answer workflows are disconnected.

## Slide 3 — Problem statement (M1, 0:55–1:25)
The booklet asked for regression, classification plus anomaly detection, clustering, and an integrated app for a local administration — a screening tool to flag unusual samples and prioritise lab testing.

## Slide 4 — Expected vs delivered (M1, 1:25–1:55)
We delivered all four models, then built Operations and Connect portals, Android integration and AI-assisted interpretation around them.

## Slide 5 — Solution (M1, 1:55–2:25)
Connect for citizens, Operations for administrators/operators, Android for mobile, one shared ML backend and AI Analyst. Screenshots are the real applications.

## Slide 6 — Dataset (M2, 2:25–3:00)
3,276 records, nine parameters, binary label, 61/39 class split. Missing pH 491, Sulfate 781, THM 162. Train/validation/test 1,965/655/656; preprocessing fitted on train only. Heatmap shows weak correlations — no shortcut, and no microbiology/site/date fields.

## Slide 7 — Regression (M2, 3:00–3:35)
Ridge estimates pH. Test MAE 1.236 vs median baseline 1.237, R² 0.007, n=548. Honest conclusion: weak context, never a replacement measurement.

## Slide 8 — Classification (M2, 3:35–4:15)
Random Forest at a 40% validation review budget: class-0 precision 73.5%, recall 45.8%, F1 56.4%. It captured 183 of 400 class-0 test samples. The score is a review score, not a probability.

## Slide 9 — Anomaly (M2, 4:15–4:50)
Isolation Forest flagged 71 of 656 held-out samples. Unusual does not mean contaminated; it means verify first.

## Slide 10 — Clustering (M2, 4:50–5:25)
K-Means k=2, silhouette 0.075, counts 295/361. Higher vs lower dissolved-solids profiles. Overlap means descriptive context only.

## Slide 11 — Four models together (M3, 5:25–6:05)
Classifier-only 235, anomaly-only 57, both 14, neither 350. The 57 anomaly-only samples are why complementary signals matter — without claiming proven accuracy improvement.

## Slide 12 — Architecture (M3, 6:05–6:40)
Connect, Operations and Android share one FastAPI backend, SQLite, role/job authorization, four models and grounded AI Analyst with deterministic fallback.

## Slide 13 — Connect (M3, 6:40–7:15)
Registration, guided complaints, location detection, 11 languages, tracking and reviewed findings. Photo UI is ready; persistence is pending the backend attachment endpoint and the UI says so honestly.

## Slide 14 — Operations (M3, 7:15–7:50)
Complaint review, blank jobs, assignment, manual/CSV screening, operator requests and reviewed publication. Only the labelled demo job is preloaded.

## Slide 15 — Android (M3, 7:50–8:15)
Native Kotlin/Jetpack Compose client for three roles against the same HTTPS backend. Replace placeholders with real screenshots.

## Slide 16 — AI Analyst (M4, 8:15–8:45)
The Analyst explains computed evidence and disagreements. Deterministic fallback is tested; live Gemini generation is optional and not yet verified.

## Slide 17 — Workflow (M4, 8:45–9:10)
Cloudy water: resident reports, admin reviews, operator measures, four models screen, AI explains, admin publishes, citizen is updated.

## Slide 18 — Innovation (M4, 9:10–9:35)
Community participation, complementary signals, multi-platform access, grounded explanations, structured investigations and human review — not another notebook.

## Slide 19 — Limitations & future (M4, 9:35–10:00)
Weak regression, recall limits, overlapping clusters and historical data. Next: regional lab data, IoT, geospatial monitoring, prospective validation and authority integration.

## Slide 20 — Conclusion (M4)
“They asked us to analyse water quality using machine learning. We built an ecosystem that connects machine learning with community action.” Thank you — questions welcome.

## References
- Aditya Kadiwal, *Water Quality / Water Potability*, Kaggle, archived v3 CC0 metadata: https://www.kaggle.com/datasets/adityakadiwal/water-potability
- BIS IS 10500:2012 drinking-water limits via Press Information Bureau: https://www.pib.gov.in/PressReleasePage.aspx?PRID=1807834
- WHO/UNICEF Joint Monitoring Programme 2025: https://data.unicef.org/resources/jmp-report-2025/
- scikit-learn, FastAPI and Jetpack Compose official documentation.
- Project artifacts: evaluation JSONs, regression/screening/cluster prediction CSVs, API_CONTRACT.md, Graphify report.
