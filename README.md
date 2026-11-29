# Bot Commander

Unofficial fan app to drive and play with Sphero Star Wars droids (BB-8, BB-9E, R2-D2, R2-Q5) and other Sphero robots (BOLT, BOLT+, Mini, SPRK+, Ollie, RVR / RVR+, and BLE Sphero 2.0 / SPRK).

Not made by or connected to Sphero, Disney or Lucasfilm. It uses no movie logos, fonts or sounds.

This used to be called Droid Commander.

**Saves.** On Windows, memories in `%APPDATA%\DroidCommander` are copied into `%APPDATA%\BotCommander` the first time you run this version; the old folder is left alone. On Linux, saves go in `$XDG_CONFIG_HOME/bot-commander` or `~/.config/bot-commander` if that variable is not set. An older `~/.config/BotCommander` or `~/.config/DroidCommander` folder is copied there on first launch and is not deleted.

Every GitHub release includes a Windows exe, Linux packages (a Debian `.deb`, an Arch `PKGBUILD` plus a prebuilt `.pkg.tar.zst`, an AppImage, and a portable `.tar.gz`), **and** an Android APK.

## How to use (Windows 11)
1. Turn on Bluetooth: Settings > Bluetooth & devices > Bluetooth **On**. Don't pair the robot in Windows; the app connects by itself.
2. Take your droid or robot off the charger and wake it up (pick up / shake). Keep it close to the PC.
3. Close the official Sphero app on any phone, otherwise the robot stays connected to the phone.
4. Double-click `BotCommander.exe`. If Windows SmartScreen pops up, click **More info > Run anyway**.
5. Press **SCAN**, then click each bot to connect. You can connect up to 4 Star Wars droids at once, plus **one** other Sphero robot. **+ Demo droid** and **+ Demo robot** let you try the screens with no hardware.

## How to use (Linux)
Builds are x86_64. Pick one:

- **Debian / Ubuntu and similar:** `sudo apt install ./bot-commander_<version>_amd64.deb` (or `sudo dpkg -i` that file, then `sudo apt-get install -f` if it asks for BlueZ). Start **Bot Commander** from the menu, or run `bot-commander`.
- **Arch / Manjaro and similar:** `sudo pacman -U bot-commander-<version>-1-x86_64.pkg.tar.zst`. Or put `PKGBUILD` and `bot-commander.install` in a folder and run `makepkg -si` (it downloads the portable tarball from the same release).
- **AppImage:** `chmod +x BotCommander-<version>-x86_64.AppImage` and run it. No install needed.
- **Portable tarball:** unpack `BotCommander-linux-x86_64.tar.gz` and run `./BotCommander`. `./install.sh` copies it to `~/.local/bin/bot-commander` and adds a menu entry.

### Bluetooth and udev on Linux
The robots talk Bluetooth Low Energy through BlueZ. You do **not** pair them in the GNOME/KDE Bluetooth settings; the app connects by itself. Close the official Sphero app on any phone first.

1. Install BlueZ and start the service:

       Debian/Ubuntu:  sudo apt install bluez
                       sudo systemctl enable --now bluetooth
       Arch:           sudo pacman -S bluez bluez-utils
                       sudo systemctl enable --now bluetooth

2. Add your user to the `bluetooth` group, then **log out and back in**:

       sudo usermod -aG bluetooth "$USER"

3. The `.deb` and Arch packages already install udev rules for USB Bluetooth adapters. For the AppImage or tarball, install them once:

       sudo cp udev/99-bot-commander.rules /etc/udev/rules.d/
       sudo udevadm control --reload-rules
       sudo udevadm trigger

   (The rule file is inside the tarball; the same file is in the repo at `packaging/linux/99-bot-commander.rules`.)

4. Wake the robot, keep it close, and press **SCAN**.

If SCAN finds nothing: check `bluetoothctl show` says the adapter is on, that you have logged out since joining the group (`groups` should list `bluetooth`), and that no phone is still holding the robot.

## How to use (Android)
1. On your phone, tablet or Chromebook, allow installing apps from this source (Chrome / Files: “Install anyway” or Settings > Security > Install unknown apps).
2. Download `BotCommander-<version>.apk` from the GitHub release and open it to install.
3. Open **Bot Commander**. When Android asks for Bluetooth (and, on Android 11 and older, Location — it is only used to find nearby BLE robots), tap Allow.
4. Wake the robot, keep it close, and press **SCAN**. Don’t pair the robot in the system Bluetooth settings; the app connects by itself. Close the official Sphero app on any other device first.

The Android build has the same features as Windows and Linux: Star Wars droids (moods, levels, friendships, recordings, Data Cubes, idle animations), Force Band including Probe and driving a Sphero robot, every Sphero model with its own screen, the BOLT 8x8 and BOLT+ 128x128 drawers, live sensors and the F8 view, configurable keybinds, and controller support.

On a touch screen, use the on-screen drive pad and hold buttons (the hit areas are a little larger than on desktop). Plug in a **keyboard** (including a Chromebook keyboard) and the same keybinds as desktop work, and you can still change them under **Keybinds**. A mouse, trackpad or gamepad also works.

**Display** cycles windowed (freeform, system bars visible) and immersive fullscreen (system bars hidden). Press Back, or the Display button again, to leave fullscreen. **Debug log** opens an in-app scrollable viewer; use **Copy** or **Share** to get the log off the device. **Check for updates** / **Offline - try again** actually re-checks GitHub and shows the result (or the reason it could not connect).

Saves stay in the app’s private storage.

## How to use (Chromebook)
**Use the Android APK.** Install it from the release as above (ChromeOS will offer to install the APK). The window is resizable (freeform) and prefers landscape; the UI letterboxes if you change the shape, and clicks (trackpad, mouse or touch) are mapped through that letterbox, including the buttons in the bottom-right corner. The Chromebook keyboard, trackpad and a gamepad all work, and a touchscreen (if you have one) uses the on-screen pad. The APK does **not** require a touchscreen or a phone radio, so it can be installed on clamshell Chromebooks.

You *can* install the Debian `.deb` inside ChromeOS Linux (Crostini): turn on Linux in Settings, download `bot-commander_<version>_amd64.deb`, and run `sudo apt install ./bot-commander_<version>_amd64.deb` in the Linux terminal. The app itself should start (it is a normal Debian-based package, built on Ubuntu 22.04). **Bluetooth Low Energy is usually not available in Crostini** — ChromeOS does not reliably pass the Bluetooth adapter through to the Linux container — so SCAN typically finds no robots. Prefer the APK on a Chromebook if you want to drive a droid or Sphero.

## Star Wars droids
The droid screens, moods, levels, friendships, recordings, Data Cubes, idle animations, Force Band droid control and the Probe band button work as they did in Droid Commander. Keyboard and controller keybinds are the same, and you can still change them under **Keybinds**.

Droid keybinds and memories are saved in the folder described under **Saves** above.

## Other Sphero robots
Each model has its own screen and only shows what that robot actually has.

| Robot | How it's found | What you get | Confidence |
| --- | --- | --- | --- |
| **Sphero BOLT** | BLE name `SB-XXXX` | Drive, aim, front/back LEDs, **8x8 RGB LED matrix drawer** (paint, fill, clear, icons, live preview, save/load, multi-frame animations with fps), compass, ambient light, IR send/receive, motion sensors, battery, sleep | Built on the public spherov2 BOLT API. **Not tested on real hardware in this release.** This is the model the app is tuned for. |
| **Sphero BOLT+** | BLE name `BP-XXXX` | Same driving and sensors as BOLT, plus its **own 128x128 LCD drawer** (full RGB, zoom and pan). Sphero does not accept a custom 128x128 picture over Bluetooth (too much data), so live preview and animations are sent through the official **8x8 matrix emulator** (64 colour circles on the LCD). Designs are still saved at 128x128. Built-in full-screen images/animations use unpublished commands, so they are not included. | Protocol is the BOLT V2 API with the official `BP-` prefix. **Untested** on a real BOLT+. |
| **Sphero Mini** | `SM-XXXX` | Drive, aim, body LED, sensors, battery, sleep. No display. | spherov2 Mini API, **untested** |
| **SPRK+** | `SK-XXXX` | Drive, aim, LED, sensors, battery, sleep (API v1) | spherov2 SPRK+ API, **untested** |
| **Ollie** / **Ollie Darkside** | `2B-XXXX` / `2O-XXXX` | Drive, aim, LED, sensors, battery, sleep (API v1) | spherov2 Ollie API, **untested** |
| **Sphero 2.0 / SPRK** | BLE names starting `Sphero` | Same idea if the ball speaks BLE. Many originals used Classic Bluetooth, which this app cannot use. | **Untested**, and Classic Bluetooth will not show up |
| **RVR / RVR+** | `RV-XXXX` | Drive, aim, headlights and body lights, colour sensor, motion sensors, battery, sleep. No matrix. | spherov2 RVR API, **untested**. RVR+ is treated as the same protocol. |

### Display drawer (BOLT and BOLT+)
- **BOLT:** a large clickable 8x8 LED grid, colour picker, fill and clear, live preview sent to the real LEDs, saved designs, and multi-frame animations with a frame-rate setting.
- **BOLT+:** its own 128x128 LCD editor at the screen's real resolution and full RGB, with zoom and pan. Sending to the robot uses the official 8x8 emulator, as explained above.

Keys: **G** next LED colour, **N** lights off, **B** clear display, **Y** next icon, **T** scroll text, **F8** sensors panel. You can change these in Keybinds. Controllers still work; on Sphero robots the face buttons also cycle LED colours.

## Surface presets (ball robots)
Ball-shaped robots (BB-8, BB-9E, BOLT, BOLT+, Mini, SPRK+, Sphero 2.0) have a **Surface** setting in the robot's Set menu: **Hard floor**, **Carpet**, **Rug**, or **Outdoor**. It is saved per robot. Walking droids (R2-D2, R2-Q5) and two-wheeled / tank robots (Ollie, RVR) are unchanged.

The app used to send the full target speed on the very first drive command from a standstill. That is now treated as a bug on every surface: the bot always eases in from a stop, including on Hard floor, whether you use the keyboard, a controller, the on-screen pad, or the Force Band.

**Carpet** and **Rug** are built around what happens on medium-pile carpet when that launch is too abrupt: the shell sticks, the inner cart climbs the inside wall and does a full backward loop, then later the shell suddenly breaks free and shoots off because the commanded speed was already high. Those presets:

- start at a modest "breakaway" speed and increase it gradually
- skip very low speeds that only make the motors buzz without moving the shell
- watch the IMU and the locator: if the cart pitches past about 45–60° while the shell itself is not moving, they cut speed, let the bot settle, and retry more gently
- once the locator shows the shell is actually rolling, they ramp smoothly up to the (capped) target instead of jumping to it

Outdoor is a middle ground (slightly capped, still a careful launch). Hard floor does not cap top speed and does not use the carpet retry logic, but it still ramps from a standstill.

## Force Band
Click **Force Band** at the bottom left. Droid control is unchanged: push/pull/left/right/stop/up still drive the **selected** droid when the target is set to **Selected**.

To drive a connected Sphero robot (BOLT, Mini, and so on) with the same gestures, open Force Band > Control and pick that robot as the target. Gestures map to roll, heading and stop (up still plays a cheer). The band's own games (Data Cubes, Reflex, Duel) are unchanged.

Real-band support is still experimental, and the Probe band button is still on the Debug log page.

## Sensors
Every supported bot, including the Star Wars droids, streams the sensors it has. Press **F8** (or the Sensors tab on a Sphero robot screen) for live readings: accelerometer, gyroscope, IMU orientation, locator, velocity, battery and collisions. Compass, ambient light and IR are shown on BOLT / BOLT+. The colour sensor is shown on RVR. Sensors a model does not have are greyed out. Readings are also used by the Carpet / Rug (and Outdoor) surface presets to spot a tip or a stuck shell. They do not change moods, animations or the Force Band droid path.

## Updates
When a new version comes out, a green banner pops up. Click **Update now**, then **Restart & update**. You can also click **Check for updates**. The updater downloads the file for your platform (the `.exe` on Windows, the AppImage if you are running one, or the portable Linux tarball otherwise). On Android it opens the new APK (or the releases page) so you can install it; it cannot replace the running app in place. Desktop updaters ignore the APK. Existing 1.4.7 Windows installs can still find releases through GitHub's repo redirect.

If you installed the Linux `.deb` or Arch package, **Update now** opens the releases page so you can install the new package with `apt` or `pacman`. Those copies live in `/usr` and are not overwritten in place.

If an update ever fails, the new version is saved next to the old one as `BotCommander-new.exe` (Windows), `BotCommander-new.AppImage`, or `BotCommander-new`.

## Problems?
Click **Debug log** to see what the app is doing — it opens an in-app scrollable viewer. On Windows and Linux, **Open folder** opens the saves folder (`%APPDATA%\BotCommander` on Windows, `~/.config/bot-commander` on Linux). On Android, use **Copy** or **Share** to get `log.txt` off the device (saves live in private app storage; the path is shown in the viewer). Send that log if something isn't working. Crashes are saved in `crash.txt`.


## Android limitations
Almost everything in the desktop app is in the Android build. These are the things Android (or the libraries we use) will not let us do the same way:

- The in-app updater cannot swap the running APK itself. **Update now** opens the new APK download (or the releases page) so you can install it. **Offline - try again** re-checks GitHub (the APK includes CA certificates so HTTPS works) and shows why a check failed if it cannot connect.
- **Open folder** cannot open a system file manager into private app storage. Use **Copy** or **Share** on the Debug log page instead; the path is still shown in the viewer.
- **Display** uses immersive fullscreen (hiding the system bars) rather than a desktop-style exclusive/borderless mode, which ChromeOS often rejects in a freeform window. Back returns to a window.
- Bluetooth uses bleak’s python-for-android backend, which is less well tested than the Windows and Linux backends. Scan filters and BLE indications (notifications without a reply) are missing in that backend. Normal connect, write and notify used for Sphero / Force Band are implemented, but this has not been run on a wide range of phones.
- On Android 11 and older, the system treats a BLE scan as a location scan, so Android will ask for the Location permission. The app does not read your GPS.
- Do not pair the robot in the system Bluetooth settings (same as desktop).
- The official Sphero app on the same device, or Crostini’s lack of Bluetooth on a Chromebook, will stop SCAN from seeing the robot.
- Classic Bluetooth Sphero 2.0 still will not connect (the app is BLE-only on every platform).
- A custom 128x128 picture still cannot be sent to a BOLT+ over Bluetooth (same official 8x8 emulator limit as desktop).
