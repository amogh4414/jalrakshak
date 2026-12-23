# Muse & Android Integration Handoff

Branch: `feature/android-app` (synchronized with `origin/main` `5aafd9f`, which includes `origin/feature/mobile-api` `512d5e3`).

## Responsibility Split

- **Backend / Networking / Security / Build / Testing (Owner: Antigravity):**
  - `android-app/app/src/main/java/com/jalrakshak/mobile/data/**`
  - `android-app/app/src/main/java/com/jalrakshak/mobile/domain/**`
  - `android-app/app/src/test/**`
  - `android-app/app/build.gradle.kts`, `android-app/gradle/libs.versions.toml`, `android-app/gradle.properties`
  - `android-app/app/src/main/AndroidManifest.xml`, `android-app/app/src/main/res/xml/network_security_config.xml`

- **Compose UI / Visual Design / Interaction / Responsive Layouts (Safe for Muse to Edit):**
  - `android-app/app/src/main/java/com/jalrakshak/mobile/ui/theme/**`
  - `android-app/app/src/main/java/com/jalrakshak/mobile/ui/components/**`
  - `android-app/app/src/main/java/com/jalrakshak/mobile/ui/auth/LoginScreen.kt`, `RegisterScreen.kt`, `PendingVerificationScreen.kt`
  - `android-app/app/src/main/java/com/jalrakshak/mobile/ui/community/CommunityHomeScreen.kt`, `ReportConcernScreen.kt`, `ComplaintDetailScreen.kt`, `PublicFindingsScreen.kt`
  - `android-app/app/src/main/java/com/jalrakshak/mobile/ui/operator/OperatorHomeScreen.kt`, `WaterMeasurementScreen.kt`, `ScreeningResultsScreen.kt`, `AnalystScreen.kt`, `OperatorRequestsScreen.kt`
  - `android-app/app/src/main/java/com/jalrakshak/mobile/ui/admin/AdminOverviewScreen.kt`, `AdminRegistrationsScreen.kt`, `AdminComplaintsScreen.kt`, `AdminJobsScreen.kt`, `AdminRequestsScreen.kt`
  - `android-app/app/src/main/java/com/jalrakshak/mobile/ui/navigation/JalRakshakNavHost.kt`, `Routes.kt`
  - `android-app/app/src/main/res/values/*`, `drawable/*`, `mipmap-*/*`

## Contract Rules Muse Must Preserve in UI

1. Keep `ScreeningDisclaimerBanner` visible on every result, analyst brief, and published finding screen (`"Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water."`). Never use `"safe"` as a display label.
2. Keep `AuthViewModel`, `CommunityViewModel`, `OperatorViewModel`, and `AdminViewModel` state contracts intact when polishing screens (or coordinate ViewModel changes cleanly).
3. Use `additional_investigation`, `additional_lab_testing`, `resource_requirement`, `clarification`, or `other` for operator request categories, and require a non-empty rejection reason on admin registration/complaint rejections.
4. Never embed Gemini API keys, hardcoded passwords, or on-device ML inference.
