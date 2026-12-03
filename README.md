# Fares Deck — Arduino Macro Control Panel

**Fares Deck** is a lightweight, fully functional desktop application that turns an
Arduino Nano V3 with up to 11 push buttons and 1 potentiometer into a professional
macro control panel for Windows.

Connect the Arduino over USB, assign an action to each button (launch an app,
open a file or folder, send a keyboard shortcut, control volume or media), and
use the potentiometer for volume, scrolling, or a custom value. No internet
connection is required. The app is designed to run on old hardware and on
Windows 7 as well as Windows 11.

## Features

- **Dashboard** — Arduino connection status, COM port, device identification,
  button count, live potentiometer value, hardware activity log.
- **11 customizable buttons** — name, icon, color, action, long-press
  action, enable/disable, per-button editor. Physical presses light up
  the matching virtual button. Add or delete buttons so the grid matches
  the buttons you actually wired (up to 11, D2–D12).
- **Button actions** — launch app (Browse for `.exe`/`.bat`/`.cmd`/`.lnk`
  or paste a path), open file, open folder, keyboard shortcut (record
  keys or one-click presets like Ctrl+C / Alt+Tab / Win+D), open URL,
  lock PC, type text, screenshot, switch profile, volume up/down/mute,
  media play/pause/next/previous.
- **Long-press** — hold a button past the configured time (default
  600 ms) to run a second action; a long-press never also fires the
  short-press action.
- **Appearance** — dark/light theme, accent color (presets or custom
  hex), show/hide panels, always on top, 3–6 button columns,
  hide disabled buttons. Applies live, no restart.
- **Profiles** — named, switchable setups (header dropdown, Settings,
  or a button action). Save, rename, delete.
- **System tray** — minimize/close to tray with Show/Hide, profile
  switching and Quit (optional; needs pystray, the app runs fine
  without it).
- **Status LED** — the Nano's built-in LED (D13) blinks while waiting
  for the app, stays solid ON when linked, and turns OFF if the link dies.
- **Potentiometer** — volume, scroll, or custom value, with min/max,
  step, sensitivity, dead zone, invert, and live indicator. Smoothing and change
  detection prevent jitter and repeated commands.
- **Reliable serial protocol** — JSON Lines over USB serial at 115200 baud,
  device identification, handshake, press/release events, heartbeat, and
  strict message validation (malformed lines are counted and ignored, never
  crash the app).
- **Auto-reconnect** — the app survives USB unplug/replug without crashing
  and reconnects automatically when possible.
- **Persistent configuration** — saved locally as JSON, with backup and
  recovery from a corrupt config. Import/export supported.
- **Arduino simulator** — a built-in virtual Arduino (over a TCP serial link)
  for testing the app without hardware, plus a demo mode.
- **Lightweight** — Python + Tkinter (standard library) + pyserial +
  Pillow + pystray (optional tray). No heavy frameworks, no background
  services, fast startup, low RAM.

## Hardware

- Arduino Nano V3 (ATmega328P)
- Up to 11 push buttons on D2–D12 (one side to the pin, other side to GND,
  `INPUT_PULLUP`, LOW = pressed) — wire as many as you need
- 1 potentiometer: middle pin to A0, outer pins to 5V and GND
- D13 is the built-in status LED (no wiring needed)
- USB cable

Full wiring guide with diagram: [docs/wiring.md](docs/wiring.md)

## Downloads

See the [Releases page](https://github.com/FaresByte00110/FaresDeck/releases)
for the standalone executables (no Python installation needed):

| Build | File |
|---|---|
| Windows 7 32-bit | `FaresDeck-Win7-x86.exe` |
| Windows 7 64-bit | `FaresDeck-Win7-x64.exe` |
| Windows 11 64-bit | `FaresDeck-Win11-x64.exe` |

Installers (Inno Setup) are provided next to each portable `.exe`.

> **Honest testing note:** GitHub Actions is disabled on the
> maintainer's account, so the automated builds do not run. v1.0.0 was
> built and smoke-tested on a real Windows 7 32-bit machine; v1.1.0 is
> built the same way (`packaging\build-windows.bat` on the Windows 7
> PC). The Win7 builds use the Windows 7-compatible toolchain
> (Python 3.8.10 + PyInstaller 5.13.2), the Win11 build uses Python 3.12
> + PyInstaller 6. The Arduino tests use the built-in simulator unless
> a row in [docs/test-results.md](docs/test-results.md) says HARDWARE.
> See that file for exactly what was tested and what was not.

## Quick start

1. Wire the Arduino as shown in [docs/wiring.md](docs/wiring.md).
2. Upload `firmware/fares_deck/fares_deck.ino` with the Arduino IDE
   (board: Arduino Nano, processor: ATmega328P).
3. Run `FaresDeck.exe` (or `python -m fares_deck` from source).
4. The app auto-detects the Arduino. Click a button card to assign its action.
5. Turn the potentiometer — volume changes smoothly by default.

## Run from source

```bash
pip install -r requirements.txt
python -m fares_deck
```

Python 3.8+ is supported (3.8 required for Windows 7 builds).

## Project layout

```
src/fares_deck/     Desktop application (Python)
  protocol.py       JSON Lines serial protocol (encode/decode/validate)
  serial_comm.py    Serial manager: connect, auto-detect, auto-reconnect
  config.py         Persistent JSON configuration with backup/recovery,
                    profiles, add/delete buttons (schema v2)
  actions.py        Button action execution (launch, hotkey, volume, media,
                    URL, lock, type text, screenshot)
  win32util.py      Windows APIs via ctypes (SendInput, volume/media keys,
                    lock workstation, unicode typing)
  pot.py            Potentiometer filtering, mapping, change detection
  simulator.py      Virtual Arduino for testing / demo mode
  ui/               Tkinter interface (dark/light themes, tray, long-press)
firmware/fares_deck/fares_deck.ino   Arduino Nano firmware
tests/              pytest suite (protocol, config, pot, serial, actions,
                    theme, long-press, UI smoke)
docs/               Wiring, installation, usage, build, troubleshooting
packaging/          PyInstaller specs, icon generator, Inno Setup scripts
.github/workflows/  CI: build the 3 Windows executables + release
```

## Documentation

- [docs/wiring.md](docs/wiring.md) — wiring diagram, pin table, testing guide
- [docs/installation.md](docs/installation.md) — installation guide
- [docs/usage.md](docs/usage.md) — usage instructions
- [docs/build.md](docs/build.md) — how to build each executable, dependency table
- [docs/troubleshooting.md](docs/troubleshooting.md) — troubleshooting guide
- [docs/test-results.md](docs/test-results.md) — test results (simulated vs hardware)

## License

MIT — see [LICENSE](LICENSE).
