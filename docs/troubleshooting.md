# Troubleshooting — Fares Deck

## The app says "Disconnected" / never finds the Arduino

1. **Check the COM port in Diagnostics** — is the Nano listed at all?
   If not, the USB driver is missing (Windows 7: install the CH340
   driver, see [installation.md](installation.md)).
2. **Check the firmware** — open the Arduino IDE Serial Monitor at
   115200 baud: you should see the `hello` line. If you see garbage,
   the baud rate is wrong; if you see nothing, the firmware did not
   upload (check board = Arduino Nano, processor = ATmega328P, try
   "Old Bootloader").
3. **Try a different USB cable** — many cheap cables are power-only.
4. **Try a fixed COM port** in Settings instead of Auto-detect.
5. **Another program holds the port** — close the Arduino IDE Serial
   Monitor and any other serial terminal, then press Connect.

## The app connects but button presses do nothing

- Check the button is **Enabled** in its editor and has an action set.
- Watch the **Activity log**: a press should log "Button N (...)".
  If nothing logs, the wiring is wrong — see the button test in
  [wiring.md](wiring.md) (Serial Monitor should show `btn` lines).
- If the log shows the press but the action "failed", the configured
  path does not exist (re-pick it with Browse) or the hotkey has no keys.

## Phantom / repeated button presses

- Almost always a **loose GND wire**. Check the common GND rail.
- A very long wire to a button can pick up noise; keep button wires
  short and twist the pin+GND pair together.

## The potentiometer value jumps or does not move smoothly

- Check the middle pin is on A0 and the outer pins on 5V/GND.
- If the value is stuck at 0 or 1023, an outer pin is unconnected.
- Increase **Dead zone** (Settings → Potentiometer) to 4–8 to kill noise.
- Decrease **Sensitivity** for heavier smoothing.

## Volume does not change when turning the knob

- The default pot function is volume; check Settings → Potentiometer.
- Volume keys need a Windows audio device; on a VM without audio they
  may do nothing (the app still logs the change).
- Some media apps grab exclusive volume control; test with the Windows
  volume mixer open.

## The app crashes or freezes on unplug

- It should not: the serial thread detects the lost link and reconnects.
  If the window freezes, kill it, delete
  `%APPDATA%\FaresDeck\config.json` (a backup is kept as `.bak`), and
  restart. Report the freeze with the contents of the Activity log if
  possible.

## The .exe is flagged by antivirus

- PyInstaller one-file executables are occasionally flagged by
  heuristic scanners. The code is open source — build it yourself
  (see [build.md](build.md)) or add an exception for the file.
  The installer is code-signed only if you sign it yourself.

## Windows 7: the .exe does not start

- Make sure you downloaded the **Win7** build, not the Win11 build.
- Windows 7 SP1 is required (the Win7 builds target SP1+).
- If you see a "missing api-ms-win-crt" error, install the
  [Visual C++ Redistributable for Visual Studio 2015-2019]
  (https://aka.ms/vs/16/release/vc_redist.x86.exe for 32-bit,
  vc_redist.x64.exe for 64-bit) — the Win7 builds bundle the runtime,
  but a damaged system CRT can still need it.
