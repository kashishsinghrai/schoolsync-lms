# VidyaSetu Mobile (`apps/mobile`)

Single Flutter client (Android and iOS) serving verified `TEACHER`, `PARENT`, and `STUDENT` accounts against the shared SchoolSync FastAPI backend (`apps/api`).

## Local Commands

```powershell
cd apps/mobile
flutter pub get
flutter gen-l10n
flutter analyze --fatal-infos
flutter test
```

## Running Against Local FastAPI

Android emulators connect to host loopback `10.0.2.2`:

```powershell
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:4000 --dart-define=APP_ENV=development
```

Release builds strictly require `https://` for `API_BASE_URL`:

```powershell
flutter build apk --release --dart-define=API_BASE_URL=https://api.example.com --dart-define=APP_ENV=production
```
