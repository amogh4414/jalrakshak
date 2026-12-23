# Test & Verification Report

## Automated JVM Unit & Contract Tests (Executed)

Command:

```powershell
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"
.\gradlew.bat testDebugUnitTest assembleDebug --no-daemon
```

Results (XML reports under `app/build/test-results/testDebugUnitTest/`):

| Test Suite | Tests | Skipped | Failures | Errors | Coverage |
|---|---:|---:|---:|---:|---|
| `ApiClientContractTest` | 6 | 0 | 0 | 0 | `POST /api/v1/mobile/login` header & Bearer parsing, `POST /api/v1/screen` headers + 4-model response parsing (regression, classification, anomaly + IQR deviations, clustering), multipart CSV upload (`POST /api/v1/screen-csv/upload`), 401 session callback, 422/409 error parsing, `AnalystRequest` JSON contract |
| `ScreeningValidationTest` | 6 | 0 | 0 | 0 | `FIELD-104` valid contract example, single nullable `ph` omission, rejection of 2 missing nullable fields, required field enforcement, pH `[0,14]` & non-negative bounds, non-finite `NaN` rejection |
| `SessionManagerLogicTest` | 4 | 0 | 0 | 0 | HTTPS normalization & trailing slash trim, local loopback HTTP allowance (`127.0.0.1`, `localhost`, `10.0.2.2`), remote plain HTTP rejection, token expiration check |
| **Total** | **16** | **0** | **0** | **0** | **16 / 16 passing** |

## Build Verification (Executed)

- Debug APK generated: `app/build/outputs/apk/debug/app-debug.apk`
- Approximate size: ~20.97 MB (`20,973,490` bytes prior to final icon-deprecation cleanup rebuild)
- Toolchain: Android Gradle Plugin `9.4.1`, Gradle `9.8.2`, Android Studio embedded OpenJDK `25.0.4.1`, `compileSdk = 37`, `targetSdk = 36`, `minSdk = 26`

## Not Yet Executed (Requires Live Environment)

The following require either a running Android emulator/device or Amogh's live `feature/mobile-api` HTTPS backend and were **not** claimed as executed:

- On-device / emulator UI walkthrough & screenshots (AVD `Medium_Phone_API_37.0` is installed on the machine for interactive testing).
- Live end-to-end integration against Amogh's running `https://<tunnel>-8000...` server for registration approval, complaint submission/tracking, real ML screening, Gemini AI Analyst live response, and admin publishing.
- Physical GPS coordinate capture via Android location hardware (manual location works without permission).
- `androidTest` Compose instrumentation tests on an emulator or device.
