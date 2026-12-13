# EDUVAULT — Mobile Application Build Guide (Flutter Android & iOS)

## 1. Prerequisites
- Flutter SDK `>= 3.4.0` (Dart `>= 3.4.0`)
- Android Studio / Android SDK (for Android APK / App Bundle)
- Xcode 15+ on macOS (for iOS IPA)

## 2. Initialize Native Platform Runners (First-Time Setup on Build Machine)
From `apps/mobile/`:
```bash
cd apps/mobile
flutter create --platforms=android,ios .
flutter pub get
```
*(Configure camera permission in `Info.plist` / `AndroidManifest.xml` for `mobile_scanner` QR verification, and `NSFaceIDUsageDescription` / `USE_BIOMETRIC` for `local_auth`.)*

## 3. Run & Test
```bash
# Run widget & theme unit tests
flutter test

# Run against local backend (Android emulator uses 10.0.2.2)
flutter run --dart-define=EDUVAULT_API_URL=http://10.0.2.2:8000/api/v1
```

## 4. Production Release Builds
```bash
# Android App Bundle (Google Play)
flutter build appbundle --release --dart-define=EDUVAULT_API_URL=https://api.eduvault.org/api/v1

# iOS Archive (App Store Connect)
flutter build ipa --release --dart-define=EDUVAULT_API_URL=https://api.eduvault.org/api/v1
```
Never pass secret keys into `--dart-define`; only public API base URLs belong in client builds.
