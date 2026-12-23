# Running the academic submission

The [project quickstart](../README.md#run-locally) covers Python 3.12, the authenticated backend, Operations, Connect and private account provisioning. The [Android Studio guide](../README.md#android-studio) covers the native Gradle project. Run all commands from the repository root.

## Member demonstrations

After installing [requirements](../requirements.txt), use the following read-only demonstrations with the supplied frozen artifacts. Change `--demo` to `--metrics` to print each workstream's evaluation.

```powershell
.\.venv\Scripts\python.exe submission/Member_1/src/run_member1.py --demo
.\.venv\Scripts\python.exe submission/Member_2/src/run_member2.py --demo
.\.venv\Scripts\python.exe submission/Member_3/src/run_member3.py --demo
```

For integration, sign in to Operations and open **Default Demo Job** after preparing the dataset. Follow the [dashboard handbook](Dashboard_and_Report_Explanation/16_Complete_Dashboard_Handbook.pdf) and [API contract](../API_CONTRACT.md). The backend, Android project, training code and reports are stored once at the repository root. The numbered handbooks preserve the academic workstream structure.

## Reproducing the checks

```powershell
.\.venv\Scripts\python.exe -m jalrakshak.prepare_demo --download
.\.venv\Scripts\python.exe -m unittest discover
.\.venv\Scripts\python.exe -m unittest discover -s members/member-3-clustering
```

If a network policy prevents access to the pinned CSV, supply a matching local copy as explained in [dataset acquisition](../data/README.md). A checksum failure requires checking the original CSV version and line endings. Do not change model manifests to accommodate different data.

If a browser returns 401, sign in through the appropriate proxy and verify secure-cookie support on localhost. Remote sites need HTTPS. A 403 on a job requires both the correct request headers and an account with access to the investigation. The backend defaults to an isolated private database path. Use [backup and deployment guidance](../handoff/BACKEND_DEPLOYMENT.md) before working with existing installations.

For optional AI setup, see [Analyst configuration](../handoff/AI_ANALYST.md). Local explanations work without a key. To train experimental models, see [reproduction commands](../ML_EVALUATION.md).
