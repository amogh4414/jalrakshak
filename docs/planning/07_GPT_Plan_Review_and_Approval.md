# GPT Phase 1 Plan — Muse Review and Approval Recommendation

## Verdict

**Approve Phase 2 with amendments.** GPT’s plan is technically disciplined and more feasible than leading with a full batch-triage product. Its strongest decisions are single-sample first, separate evidence signals, no arbitrary composite risk percentage, train/validation/test discipline, dummy fixtures by minute 45, and explicit screening-only language.

The winning hybrid is:

1. Mandatory single-sample dashboard first.
2. Disagreement case as the hero demo.
3. Rule-based follow-up recommendation from validated classifier/anomaly flags.
4. Small batch review queue only as a stretch goal after end-to-end integration passes.
5. Social-impact story based on prioritising confirmatory lab follow-up, without claiming certification or proven health outcomes.

## What GPT got right

- Correctly maps every booklet requirement to submission evidence.
- Member assignments match the four required components.
- Regression compares median baseline, Ridge and Random Forest with MAE/RMSE/R2.
- Classification treats class 0 as the follow-up event and compares Logistic Regression with Random Forest.
- Isolation Forest remains independent; disagreement is explained rather than averaged away.
- K-Means profiles are descriptive and carry no safety designation.
- 60/20/20 stratified split, duplicate audit, train-only transformations, validation-only choices and one final test evaluation.
- Input/output contract, partial-failure states, golden fixtures and offline demo are specified.
- Dataset provenance, licence and unit ambiguity are treated as kickoff checks, not hidden.

## Required amendments before implementation

### 1. Add artifact v1 deadline

Hour 4 is acceptable for final handoff only if dummy fixtures work by minute 45 and loadable model v1 artifacts exist by Hour 3. Otherwise integration risk concentrates too late.

### 2. Add a frontend fallback

FastAPI plus static frontend is polished but riskier than a single-process dashboard. If the fixture-backed form/API is not working by Hour 2, switch immediately to the simplest local dashboard that loads artifacts reliably. Demo reliability beats architecture elegance.

### 3. Clarify score language

Call the classifier output a **class-0 review score**, not probability, unless calibration is evaluated. The UI should say what the score ranks and show the validation-chosen threshold/review budget.

### 4. Keep regression scope controlled

Predeclare pH, conductivity and turbidity as final candidates. A quick all-target EDA diagnostic is allowed, but do not expand final selection after seeing validation results. If no candidate beats the median baseline, retain the interpretable target, show the weak result and disable residual-based escalation.

### 5. Protect Member 3 and Member 4 from overload

Member 3 owns shared data plus clustering; Member 4 owns service, integration and packaging. Members 1 and 2 should help with the Hour 1 data audit, and packaging ownership should be shared in the final hour.

### 6. Map agents explicitly

- Codex: backend/model integration support and debugging, without replacing human member ownership.
- Antigravity: frontend implementation and browser testing against the frozen contract.
- Muse: strategy, evidence, presentation, demo narrative and judge Q&A.
- Each human member must be able to explain and defend their component.

### 7. Strengthen differentiation without adding scope

If the small queue is built, report review volume and, on held-out data, capture of class-0 samples in the referred set. Do not introduce a weighted composite score unless classifier-only versus composite ranking is ablated. A transparent rule is safer: classifier flag OR anomaly flag triggers follow-up; incomplete/out-of-support input triggers verification.

## Remaining risks

- Kaggle label provenance and distributions may not represent real drinking water.
- No microbiological result means potability cannot be established.
- Regression signal may be weak; anomaly and clustering have no ground-truth labels.
- FastAPI/frontend integration can consume time.
- Social impact remains a hypothesis until prospective local validation.

## Exact approval message to send

“Approved to proceed with Approach B, with these amendments: single-sample flow first; dummy fixtures by minute 45; loadable model v1 artifacts by Hour 3 and final handoffs by Hour 4; fallback to a simpler local dashboard if the API/frontend fixture is not working by Hour 2; classifier output labelled as a class-0 review score unless calibration is validated; regression finalists limited to pH, conductivity and turbidity; batch queue only as a stretch goal after mandatory integration passes; no composite risk percentage without ablation; visible screening-only notice on every result.”
