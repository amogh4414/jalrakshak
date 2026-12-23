<div align="center">

<img src="docs/assets/jalarakshak.svg" alt="JALARAKSHAK — community water monitoring" width="100%">

<img src="docs/assets/stack.svg" alt="Python 3.12, FastAPI, scikit-learn, SQLite, Kotlin and Jetpack Compose" width="80%">

[Run locally](#run-locally) · [Android](#android-studio) · [Model results](#model-results) · [API](#rest-api) · [Team](#team-and-contributions)

**[Project report](submission/PROJECT_REPORT.md) · [Presentation](submission/Presentation/JalRakshak_Final_Presentation.pdf) · [Dashboard handbook](submission/Dashboard_and_Report_Explanation/16_Complete_Dashboard_Handbook.pdf)**

</div>

## What problem does JALARAKSHAK solve?

A resident notices a change in the water supply. The local operator can measure a few parameters, but other tests need equipment, time or a specialist laboratory. How should the team investigate without treating missing evidence as a reassuring result?

JalRakshak connects a citizen's complaint to a field investigation, preliminary machine-learning screening and a documented administrative decision. The original **CMP tracking number** stays with the complaint through review, any corrective work and resolution.

> [!IMPORTANT]
> **JalRakshak cannot certify drinking water.** A sample can receive no model flags and still require investigation. The models do not cover every chemical or microbiological hazard. A laboratory must verify consequential findings.

## A tour of the application

<table>
<tr><th width="72%">Muse Operations · staff workspace</th><th>Connect · mobile web</th></tr>
<tr><td valign="top"><img src="operations-frontend/screenshots/overview-1440.png" alt="Operations test administrator overview showing investigation workload and separate model evaluation" width="100%"><p>Administrators review concerns, assign operators and inspect workload. Job evidence and global model metrics appear separately.</p></td><td valign="top"><img src="connect-frontend/screenshots/home-390.png" alt="Connect mobile website with Report a Water Concern and Track Your Complaint actions" width="100%"></td></tr>
</table>

**Inside a screening** · In this recorded test investigation, the anomaly detector flagged an unusual sample while the classifier stayed below its review threshold. The operator can inspect both signals and request laboratory follow-up.

![Operations sample results showing model disagreement and evidence for follow-up](operations-frontend/screenshots/result-1440.png)

These screenshots show the web portals with demonstration data. The [native Android client](android-app/README.md) uses a separate Kotlin interface.

## System architecture

```mermaid
flowchart LR
    C["Connect · 8082"] -->|Same-origin proxy| API["FastAPI · 8000"]
    M["Muse Operations · 8081"] -->|Same-origin proxy| API
    A["Android app"] -->|Bearer session| API
    API --> Guard["Role and job checks"]
    Guard --> DB[("SQLite")]
    Guard --> ML["Frozen ML pipelines"]
    ML --> E["Screening evidence"]
    E --> DB
    E --> AI["Analyst"]
    AI --> Local["Local explanation"]
    AI -.-> G["Optional Gemini selection"]
```

| Interface | Who uses it | What they can do |
|---|---|---|
| [Connect](connect-frontend/) | Approved community reporters | Describe concerns, track their own complaints and read reviewed findings |
| [Operations](operations-frontend/) | Operators | Open assigned investigations, screen individual samples or CSVs, inspect disagreements and submit evidence |
| [Operations](operations-frontend/) | Administrators | Verify complaints, assign jobs, request revisions, approve reports, decide on work and publish updates |
| [Android](android-app/) | Citizens and staff | Sign in, use role-specific screens and reach the same authenticated backend |
| [Reference console](frontend/) | Evaluators | Explore held-out examples, model comparisons and test-set disagreements |

### Citizen and administrative workflow

```mermaid
flowchart TD
    Citizen["Register and describe the concern"] --> CMP["Track the original CMP number"]
    CMP --> Verify["Administrator verifies complaint and assigns job"]
    Verify --> Operator["Operator records samples and screens evidence"]
    Operator --> Report["Submit a versioned investigation report"]
    Report --> Review{"Administrative review"}
    Review -->|Revise or retest| Operator
    Review -->|Approve evidence| Decision{"Separate corrective work decision"}
    Decision -->|Testing needed| Operator
    Decision -->|Work required| Work["Create WRK order and update CMP together"]
    Work --> Check["Track work and verify completion"]
    Decision -->|No work recommended| Publish["Publish approved findings"]
    Check --> Publish
    Publish --> Close["Reporter sees update and resolution"]
```

Report versions preserve a snapshot of evidence. Administrative actions require human review. An internal work order records approval within JalRakshak. External referral submission and acknowledgment require recorded evidence or auditable confirmation. The system does not deliver referrals to a government service.

## Run locally

Use **Python 3.12** and Git. The examples use PowerShell. Run from the repository root on the submission branch, or from the merged checkout. The supplied trained models run on CPU.

### 1. Install and prepare the demo

```powershell
git clone --branch submission/jalarakshak-final https://github.com/amogh4414/jalrakshak.git
Set-Location jalrakshak
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m jalrakshak.prepare_demo --download
```

The last command checks the pinned dataset checksum, recreates the frozen split and builds the local dashboard snapshot and demo CSVs. If the mirror is unavailable, follow [dataset acquisition](data/README.md), place the verified file at `data/water_potability.csv` and run the same command without `--download`. The full row-level exports stay local. The authenticated API can screen new measurements with the bundled artifacts without this preparation.

### 2. Provision local accounts and start the backend

```powershell
.\.venv\Scripts\python.exe -m jalrakshak.workspace review-admin admin
.\.venv\Scripts\python.exe -m jalrakshak.workspace field-operator operator
.\.venv\Scripts\python.exe -m uvicorn jalrakshak.public_app:app --host 127.0.0.1 --port 8000 --workers 1
```

Create each account once. Enter unique passwords at the hidden prompts. The default private database is `.private/workspace.sqlite`. Set `JALRAKSHAK_DB` to the same absolute private path for provisioning and serving if you override it. Never expose the unauthenticated `member4_api` development entry point.

### 3. Start the portals

Keep the backend running. Use two more terminals in the repository root.

| Portal | Command | Open |
|---|---|---|
| Operations | `.\.venv\Scripts\python.exe operations-frontend/server.py` | [localhost:8081](http://localhost:8081/) |
| Connect | `.\.venv\Scripts\python.exe connect-frontend/server.py` | [localhost:8082](http://localhost:8082/) |

Use the same-origin proxies and a browser that supports secure cookies on localhost. For remote access use [HTTPS deployment](handoff/PUBLIC_HTTPS.md). Use separate browser profiles for different roles because cookies can be shared across ports.

**First walkthrough** — Sign in to Operations as the administrator. Open the Default Demo Job and inspect the sample evidence. For a new case, register a reporter through Connect, approve the registration, submit a complaint and assign an investigation. Sign in as the assigned operator to screen samples and submit a report. Return as administrator to review the report and record the work decision.

<details>
<summary><strong>Optional AI Analyst</strong></summary>

Install `requirements-analyst.txt` with the same Python interpreter. Configure `GEMINI_API_KEY` in the backend process environment before startup. See [secure Analyst setup](handoff/AI_ANALYST.md) for hidden entry and the optional `GEMINI_ANALYST_MODEL` setting. No key is required for local explanations. Gemini selects backend evidence sections. The Analyst cannot approve a report or authorize work.

</details>

## Android Studio

1. Open [android-app](android-app/) as the Gradle project. Use an Android Studio installation supporting the [version catalog](android-app/gradle/libs.versions.toml) and the checked-in Gradle wrapper. Install Android SDK Platform 37. The app targets API 36 and supports API 26 or newer.
2. Sync Gradle with the Android Studio JDK, select the `app` configuration and run on an emulator or connected device.
3. Under **Connected Backend → Configure**, select the API origin. The emulator can reach the host at `http://10.0.2.2:8000`. For a USB-connected device run `adb reverse tcp:8000 tcp:8000` and use `http://127.0.0.1:8000`. Other remote connections require HTTPS.
4. Register a citizen account and complete administrative approval before signing in. Mobile sessions use bearer tokens. Avoid setting the server address to a web portal.

```powershell
Push-Location android-app
.\gradlew.bat testDebugUnitTest assembleDebug
Pop-Location
```

[Native setup](android-app/README.md) · [Mobile API](MOBILE_API_CONTRACT.md) · [Android architecture](android-app/docs/ARCHITECTURE.md)

## Machine learning

```mermaid
flowchart TD
    Input["Manual entry or CSV"] --> V{"Validated measurements"}
    V -->|Complete| Core["Nine measured fields"]
    V -->|Missing| Gate{"Validated estimation pattern available?"}
    Gate -->|No| Lab["Insufficient data — laboratory testing required"]
    Gate -->|Yes| Estimate["Show estimated values and uncertainty separately"]
    Estimate --> Verify["Provisional screen with verification required"]
    Core --> R["Ridge · pH cross-check"]
    Core --> F["Random Forest · dataset label"]
    Core --> I["Isolation Forest · unusual patterns"]
    Core --> K["K-Means · descriptive profile"]
    R --> Evidence["Evidence for human review"]
    F --> Evidence
    I --> Evidence
    K --> Evidence
    Verify --> Evidence
    Input -.-> Regional["Optional CGWB comparison using three measured fields"]
```

The validated workflow accepts blank fields. Masking experiments tested 45 single and paired missing-field patterns. **None met the reliability criteria.** The current validated workflow withholds unsupported estimates and requests laboratory testing. Legacy v1 preprocessing remains available to existing clients. It can use training medians internally for a permitted blank field. Those medians are never laboratory readings.

### Model results

The original dataset has **3,276 rows** split into 1,965 training, 655 validation and 656 test records. These are offline results. The original holdout has appeared in earlier project evaluations.

| Component | Verified held-out result | How to interpret it |
|---|---|---|
| Ridge regression | MAE **1.236** pH units, R² **0.0066** | Weak pH cross-check. Prefer a measurement. |
| Random Forest | Class-0 precision **0.735**, recall **0.458**, F1 **0.564**, ROC-AUC **0.666** | The model misses many class-0 rows. Its score describes a dataset label. |
| Isolation Forest | **71 / 656** flagged | No anomaly ground truth was available to assess accuracy. |
| Nine-field K-Means | Silhouette **0.0747** | The descriptive groups overlap substantially. |

**Karnataka groundwater comparison** · The optional CGWB model uses measured conductivity at 25 °C, total hardness as CaCO₃ and sulfate. Across five held-out district groups, the sample-weighted silhouette was **0.668** on 1,220 later records and **0.627** on 1,103 within training ranges. This is a separate mineralization task. These scores do not measure drinking-water safety or replace the nine-feature result.

[Evaluation protocol](ML_EVALUATION.md) · [Frozen results](evaluation/phase3/holdout.json) · [CGWB provenance](EXTERNAL_WATER_DATA.md) · [Regional results](artifacts/cgwb-profiles/evaluation.json)

### Reproduce and test

Run after preparing the dataset. Use fresh output paths for experiments to preserve the frozen artifacts.

```powershell
.\.venv\Scripts\python.exe -m unittest discover
.\.venv\Scripts\python.exe -m unittest discover -s members/member-3-clustering
.\.venv\Scripts\python.exe -m jalrakshak.optimize_profiles --output .private/reproduce-nine
.\.venv\Scripts\python.exe -m jalrakshak.groundwater_profiles --output .private/reproduce-cgwb
```

The [training guide](ML_EVALUATION.md) includes classifier tuning, regression, anomaly detection, missing-value evaluation and seeds. Run the original training scripts in a separate checkout if you intend to replace the frozen pipelines.

## REST API

Use the authenticated FastAPI application. Browser sessions use the secure session cookie. Android sends `Authorization: Bearer <token>`. Writes require `X-Jalrakshak-Request: 1`. Job-scoped requests also require `X-Jalrakshak-Job: <job-id>`.

| Action | Route | Access |
|---|---|---|
| Sign in | `POST /api/v1/login` or `POST /api/v1/mobile/login` | Browser or native client |
| File or list own concerns | `POST` or `GET /api/v1/village/complaints` | Approved reporter |
| Screen measurements | `POST /api/v1/screen?missing_policy=validated` | Assigned staff |
| Upload CSV | `POST /api/v1/screen-csv/upload?missing_policy=validated` | Assigned staff |
| Explain evidence | `POST /api/v1/analyst` | Staff |
| Draft and submit | `POST /api/v1/operator/report` and `POST /api/v1/operator/report/submit` | Operator |
| Review queue | `GET /api/v1/admin/reports` | Administrator |
| Decide on work | `POST /api/v1/admin/reports/{report_id}/corrective-work` | Administrator |
| Review global metrics | `GET /api/v1/evaluation/metrics` | Staff |

[Complete API contract](API_CONTRACT.md) · [Developer handoff](BACKEND_HANDOFF.md) · [Portal integration](DUAL_PORTAL_INTEGRATION.md)

## Repository map

```text
android-app/           Kotlin and Jetpack Compose client
operations-frontend/   Muse staff dashboard and API proxy
connect-frontend/      Citizen web portal and API proxy
frontend/              Reference console and evaluation views
jalrakshak/            Python API, workflow services and ML training
artifacts/             Frozen pipelines and separate research bundles
data/                  Acquisition guide and regional measurements
evaluation/            Metrics, data audit and model comparisons
members/               Original workstream notes and focused tests
submission/            Member handbooks, reports, presentation and charts
docs/                  README assets and planning documents
handoff/               Integration, hosting and operations notes
graphify-out/          Project navigation graph
test_*.py              Platform regression and integration tests
```

## Team and contributions

**Team lead** · Chinmay A S<br>
**Team members** · Amogh B V · Balagangadhara · Adithya · Dakshash M

The project documents contributions by numbered workstream. See the [ownership record](submission/MEMBER_CONTRIBUTIONS.md) for branch and file evidence.

| Workstream | Member documentation | Implementation |
|---|---|---|
| 1 · pH estimation | [Member 1 handbook](submission/Member_1/README.md) · [Branch notes](members/member-1-regression/README.md) | [Regression](jalrakshak/member1_regression.py) |
| 2 · Classification and anomalies | [Member 2 handbook](submission/Member_2/README.md) · [Branch notes](members/member-2-classification-anomaly/README.md) | [Screening](jalrakshak/member2_screening.py) |
| 3 · Data quality and clustering | [Member 3 handbook](submission/Member_3/README.md) · [Branch notes](members/member-3-clustering/README.md) | [Data audit](jalrakshak/member3_data.py) · [Clustering](jalrakshak/member3_clustering.py) |
| 4 · Integration and applications | [Member 4 handbook](submission/Member_4/README.md) · [Branch notes](members/member-4-integration/README.md) | [FastAPI](jalrakshak/public_app.py) · [Android](android-app/) |

## Limits and next steps

- Collect paired laboratory measurements with station, date and method metadata before enabling missing-parameter predictions.
- Evaluate class-0 recall on a fresh, geographically independent dataset with adjudicated labels.
- Validate the regional comparison on future sampling campaigns and document additional lab methods.
- Integrate an external referral service only after the authority and delivery channel have been verified.

[Academic submission](submission/README.md) · [Annotated report](submission/Dashboard_and_Report_Explanation/15_Annotated_Example_Report.pdf) · [Presentation slides](submission/Presentation/JalRakshak_Final_Presentation.pptx) · [Viva and judge questions](submission/Presentation/Judge_QA.md)
