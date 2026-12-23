# Architecture Overview

## Layered MVVM Design

1. **`domain/model/`** — Pure Kotlin `@Serializable` models matching `API_CONTRACT.md` and `MOBILE_API_CONTRACT.md`, plus `SampleValidator` (client-side pre-validation enforcing finite non-negative numbers, `0 <= ph <= 14`, and at most one missing nullable predictor among `ph`, `Sulfate`, `Trihalomethanes`).
2. **`data/session/`** — `SessionManager` encrypts bearer tokens at rest using Android Keystore (`AES/GCM/NoPadding`) inside private `SharedPreferences`. `ServerUrlPolicy` enforces HTTPS for remote URLs while allowing loopback HTTP (`127.0.0.1`, `localhost`, `10.0.2.2`) for local development.
3. **`data/remote/`** — `JalRakshakApiClient` centralizes OkHttp timeouts (15s connect / 25s read & write / 35s call), header injection, multipart CSV upload, JSON serialization, and `ApiErrorParser`.
4. **`data/repository/`** — Thin role-focused repositories (`AuthRepository`, `CommunityRepository`, `OperatorRepository`, `AdminRepository`) exposing `ApiResult` and `StateFlow<AuthSessionState>`.
5. **`ui/`** — Jetpack Compose screens with Material 3 civic-scientific ocean/teal theme, custom Compose Canvas charts (`PhScaleChart`, `ThresholdGaugeBar`, `IqrDeviationChart`, `ClusterComparisonBars`), role-gated `NavHost`s, and persistent screening-only disclaimers.

## Scientific & ML Boundaries

- **Zero on-device ML inference or training:** Every prediction comes strictly from the remote FastAPI backend running the project's frozen artifacts (including Member 1's Ridge pH regression).
- **Zero embedded Gemini API keys:** All AI Analyst calls route through `POST /api/v1/analyst` on the backend.
- **No authoritative local database:** All complaints, jobs, screening history, requests, and published summaries synchronize directly with the remote server's SQLite store.
