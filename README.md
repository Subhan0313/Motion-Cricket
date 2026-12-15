# Motion Cricket: PC app + Android bat app

Two apps built from the same game:

* **MotionCricket.exe** (Windows): Start button, TV screen, QR code and address for the phone, optional online tunnel.
* **MotionCricketBat.apk** (Android): the motion bat. Reads the phone sensors itself, so there is no HTTPS or tunnel on home Wi-Fi.

## Get the two apps (easiest: GitHub builds them for you)
1. Create a free GitHub repository and upload everything in this folder (keep the `.github` folder).
2. Open the **Actions** tab, wait for "Build apps" to finish (about 5 minutes).
3. Open that run and download the artifacts: `MotionCricket-exe` (the PC app) and `MotionCricketBat-apk` (the phone app).
4. Phone: copy `app-debug.apk` over, open it, allow "install unknown apps" once.

## Or build them yourself
* **PC:** install Python 3.10+ from python.org (tick "Add to PATH"), double-click `build_windows.bat`. Result: `dist\MotionCricket.exe`.
* **Phone:** install Android Studio, open the `android` folder, let it sync, press Build > Build APK(s).
  Before that, run `python tools/sync_bat.py` once (it copies the phone page from `server.py` into the app).

## Playing
1. PC: run MotionCricket.exe, press **START GAME SERVER**, then **Open TV screen** (press Allow on the Windows firewall box).
2. Phone: same Wi-Fi, open Motion Cricket Bat, press **Find my PC** (or **Scan QR** and point it at the code in the PC app).
3. Away from home Wi-Fi: press **Start online tunnel** in the PC app (it downloads cloudflared the first time). The address
   and QR code change to the tunnel address; scan it with the phone app.

## Notes
* If you change `server.py`, run `python tools/sync_bat.py` and rebuild the APK so the phone page matches.
* `python server.py` still works on its own, and the browser /bat page still works with a tunnel.
* The phone app and PC must be on the same network for "Find my PC". Some guest or hotel Wi-Fi blocks this; type the address instead.
