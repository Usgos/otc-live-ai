# OTC Live AI — Android APK Build

This repository is prepared for GitHub Actions + Buildozer.

## Build
1. Create a GitHub repository.
2. Upload all files from this folder.
3. Push to `main`.
4. Open **Actions → Build Android APK**.
5. Download the artifact `otc-live-ai-debug-apk`.

## Important
- The APK is a signal/research app. It does not place trades automatically.
- Keep private credentials out of GitHub. Configure them only through a secure/local method supported by the collector.
- The included OTC/WebSocket implementation is unofficial and can stop working if Quotex changes its protocol.
- Test on a demo/paper workflow first. The bundled historical sample was small and did not demonstrate high accuracy.
