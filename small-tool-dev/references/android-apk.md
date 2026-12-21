# Android APK build

- This is the path 笔耕 took on 2026-12-18 after the user picked APK over Mini Program. The Mini Program route was set aside because its request domains need ICP filing, and the Cloudflare custom domain has none.

- Build a thin Capacitor shell that loads the live custom domain. 笔耕 uses Capacitor 9.2.0, appId `top.bigeng168.app`, and needs internet to load the page.

- Do not build on this machine. The sandbox blocks the loopback TCP that Gradle needs, so the build fails here even after clean retries.

- Build on Altare instead. SSH as root to the Altare host with the Altare key, and keep the project under `/root/<tool>-android`.

- Use JDK 21. Capacitor 9 with AGP 9.4.1 fails on JDK 17 with an invalid source release error.

- Pin the AndroidX core version to one the installed SDK supports. 笔耕 needed 1.16.0, because 1.19.1 needs compileSdk 37 while the SDK repo tops out at API 36.

- Verify the APK after building. Check the package name, version, targetSdk, minSdk and label, and confirm the debug build installs and runs on his tablet before signing a release.

- Sign the release with a keystore the user creates. The keystore password is his own and is never stored in any file or memory. He must provide it again for every future signing.

- Back up the keystore to Google Drive at once. Losing it means the app can never be updated in place.

- Installing a signed release over a debug build fails with a signature error. Uninstall the debug build first, which clears the app's local data and progress, then install the release.

- Keep the build notes in the tool's `android-app/BUILD-STATUS.md`, with the APK sizes, hashes, signing outcome and the two fixes above.
