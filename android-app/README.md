# JalRakshak Native Android Application

Native Kotlin + Jetpack Compose + Material 3 Android application for **JalRakshak**, an intelligent water-quality screening platform.

> **Evidence boundary:** Screening prototype only. Confirm findings with appropriate laboratory testing. **This tool cannot certify drinking water.**

## Technology Stack

- **Language:** Kotlin (built-in KGP via AGP `9.4.1`)
- **UI:** Jetpack Compose + Material 3 (light & dark themes)
- **Architecture:** MVVM + Repository pattern + Coroutines & `StateFlow`
- **Navigation:** Navigation Compose with role-based graphs (`village`, `operator`, `admin`)
- **Networking:** OkHttp 5 + `kotlinx.serialization`
- **Security:** Android Keystore (`AES/GCM/NoPadding`) encrypted bearer token storage; zero embedded Gemini keys or hardcoded credentials
- **Build System:** Gradle Kotlin DSL (`build.gradle.kts` + `gradle/libs.versions.toml`)
- **SDK:** `minSdk = 26`, `targetSdk = 36`, `compileSdk = 37`

## Project Structure

```text
android-app/
├── app/src/main/java/com/jalrakshak/mobile/
│   ├── data/
│   │   ├── remote/          # OkHttp client, JSON config, error parser
│   │   ├── repository/      # Auth, Community, Operator, Admin repositories
│   │   └── session/         # Keystore-backed SessionManager + HTTPS URL policy
│   ├── domain/model/        # Serializable contracts & SampleValidator
│   ├── ui/
│   │   ├── theme/           # Deep ocean blue & cyan/teal Material 3 theme
│   │   ├── components/      # Shared components & Canvas scientific charts
│   │   ├── navigation/      # Auth gate & role-scoped NavHosts
│   │   ├── auth/            # Login, registration, pending verification
│   │   ├── community/       # Reports, concern form (manual + optional GPS), timeline, published findings
│   │   ├── operator/        # Jobs, measurements/CSV picker, 4-model results, AI Analyst, lab requests
│   │   └── admin/           # Overview, registration/complaint review, job/operator management, publish summaries
│   ├── JalRakshakApplication.kt
│   └── MainActivity.kt
├── app/src/test/            # JVM unit & MockWebServer contract tests
├── docs/
│   ├── API_INTEGRATION.md
│   └── ARCHITECTURE.md
└── gradle/libs.versions.toml
```

## Opening in Android Studio (Windows)

1. Open Android Studio (`2026.2.3` or compatible with AGP `9.4.1`).
2. Select **Open** and choose the `android-app/` folder inside the repository.
3. Wait for Gradle Sync to finish (uses Android Studio's embedded JBR).
4. Run on an Android Emulator (API 26+) or physical Android device with USB debugging enabled.

## Configuring the Backend HTTPS Address

1. On the **Sign In** screen, tap **Connected Backend → Configure**.
2. Enter the **port 8000 HTTPS URL** from VS Code Dev Tunnels (without trailing slash), e.g.:
   ```text
   https://xxxxx-8000.inc1.devtunnels.ms
   ```
3. Remote backends **must** use HTTPS. Plain HTTP is allowed only for local development:
   - Emulator reaching host loopback: `http://10.0.2.2:8000`
   - Physical device via `adb reverse tcp:8000 tcp:8000`: `http://127.0.0.1:8000`
4. Never point the Android app at browser portal ports `8081` or `8082`.

## Building the Debug APK & Running Tests

From `android-app/` in PowerShell (using Android Studio's embedded JDK if system `JAVA_HOME` differs):

```powershell
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"
.\gradlew.bat testDebugUnitTest
.\gradlew.bat assembleDebug
```

The installable debug APK is generated at:

```text
app/build/outputs/apk/debug/app-debug.apk
```

Install onto a connected device/emulator with:

```powershell
adb install -r app\build\outputs\apk\debug\app-debug.apk
```

## Security & Git Hygiene

Excluded via `android-app/.gitignore`:
- `local.properties`
- Signing keys (`*.jks`, `*.keystore`, `*.p12`, `keystore.properties`)
- Secrets / `.env` / API keys
- Generated build directories (`build/`, `app/build/`) and APKs

No backend Python files, ML artifacts, Member 1 regression code, or frontend web files were modified.
