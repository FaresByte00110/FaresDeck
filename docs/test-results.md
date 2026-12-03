# Test Results — Fares Deck

> **How to read this file:** every test is labelled SIMULATED or HARDWARE.
> SIMULATED tests ran against the built-in virtual Arduino
> (`src/fares_deck/simulator.py`), which speaks the exact same protocol as
> the real firmware. HARDWARE tests ran against a physical Arduino Nano V3.
> No test is claimed as HARDWARE unless it was actually run on hardware.

## Automated test suite (pytest)

Run: `python -m pytest -q` (Linux, Python 3.12), on the GitHub Actions
Windows runners for every build, and on a real Windows 7 32-bit machine
for the local build (see the note below).

| Area | Tests | Result |
|---|---|---|
| Protocol (encode/decode/validate, stream parsing, malformed lines) | 7 | PASS |
| Configuration (defaults, v1→v2 migration, save/load, corrupt recovery, import/export, sanitize, profiles, add/delete buttons) | 14 | PASS |
| Potentiometer (smoothing, dead zone, invert, mapping, volume/scroll/custom) | 9 | PASS |
| Serial integration vs virtual Arduino (handshake, press/release, pot, malformed counting, heartbeat, ping/pong, reconnect, hello repeat) | 9 | PASS (SIMULATED) |
| Actions (dispatch, validation, mocked Windows layer, pot events, new action types) | 21 | PASS |
| Themes (dark/light palettes, accent presets + custom hex, fallbacks) | 6 | PASS |
| Long-press decision helper (short/long/duplicate/missing press, threshold clamp) | 6 | PASS |
| UI smoke (window builds, 11 buttons / 5 visible cards, simulated press handled, editor presets + program path, add/delete buttons, hello-sync re-add as disabled) | 3 | PASS (SIMULATED, Xvfb / Windows runner) |
| **Total** | **75** | **PASS** |

### Note: Windows 7 32-bit run found a real bug (fixed)

The first run of the suite on a real Windows 7 32-bit machine failed
5 tests (4 serial integration + UI smoke): the simulated connection
never completed, stuck at "connecting". Root cause was a race:
pyserial's `socket://` open() drains the input buffer, and the
simulator sends its hello immediately on connect — on the slower
machine the hello arrived before the drain and was discarded, so the
handshake timed out. On Linux the client usually won the race, which
is why the suite was green there. Fix: the simulator now repeats
hello every 0.5 s until the app acknowledges it with `{"t":"ok"}`
(`src/fares_deck/simulator.py`), with a regression test
`test_hello_is_repeated_until_acknowledged`. The same fix also makes
the real firmware handshake more robust (the real Arduino sends hello
once after its reset-on-open reboot, so this only affects the
simulator path).

## Built executable smoke test (`--self-test`)

The CI runs `FaresDeck.exe --self-test` on each built binary on the
Windows runner. It checks the protocol, config, potentiometer, serial
manager against the virtual Arduino, and the action layer — headless,
exit code 0 on success. Results are recorded per release below.

## Hardware tests

| Test | Status |
|---|---|
| Arduino detection (real Nano V3 over USB) | PASS — firmware uploaded to the Nano (Arduino IDE 1.8.19, ATmega328P) on 2026-12-03 and the app connected on COM5 (CH340) with a successful hello handshake |
| Button press/release on hardware | NOT RUN yet — press each button and check the Activity log |
| Buttons 6–11 (D7–D12) on hardware | NOT RUN — wire extra buttons and check they register |
| Status LED (D13) on hardware | NOT RUN — check blinking while waiting, solid ON when connected, OFF when the link dies |
| System tray on real Windows 7 | NOT RUN — minimize/close to tray and check the tray icon menu |
| Button debouncing on hardware | NOT RUN — same reason |
| Potentiometer readings on hardware | NOT RUN yet — turn the knob and check the dashboard value |
| USB disconnect/reconnect on hardware | NOT RUN — same reason |
| Windows 7 32-bit launch on a real Win7 machine | PASS — the built `FaresDeck-Win7-x86.exe` was built and smoke-tested on a real Windows 7 32-bit machine (2026-12-03): 44 pytest tests passed and the exe's `--self-test` printed `SELF-TEST OK` |
| Windows 7 64-bit launch on a real Win7 machine | NOT RUN — no 64-bit Windows machine was available; the 32-bit exe runs on 64-bit Windows 7 via WOW64 |
| Windows 11 64-bit launch | PASS (SIMULATED) — the built `.exe` starts and passes `--self-test` on the Windows runner |

## Release v1.1.0 — build results

**Not built yet.** The v1.1.0 executable will be built locally by the
user on the real Windows 7 32-bit machine with
`packaging\build-windows.bat` (GitHub Actions is disabled on the
maintainer's account, so the CI workflow cannot run). After the build,
record the results here — do not claim CI results.

| Build | pytest | `--self-test` on built .exe | Installer built |
|---|---|---|---|
| Win7 32-bit | — (to be run on the build machine) | — | — (needs Inno Setup on the build machine) |
| Win7 64-bit | — | — | — (needs a 64-bit Windows PC; the 32-bit exe runs on 64-bit Windows 7/11) |
| Win11 64-bit | — | — | — (same as above) |

Local verification done during development (Linux, Python 3.12):
all 75 pytest tests pass under Xvfb (72 passed + 3 UI tests skipped
when run headless without a display), `python -m fares_deck
--self-test` prints `SELF-TEST OK`, and the PyInstaller spec builds a
Linux binary that passes its own `--self-test` (this only proves the
spec/launcher work — it is not a Windows `.exe`).

## Release v1.0.0 — build results

Built locally on a real Windows 7 32-bit machine (2026-12-03) with
`packaging\build-windows.bat`. GitHub Actions is disabled on the
maintainer's account, so the CI workflow did not run; see the
[Releases page](https://github.com/FaresByte00110/FaresDeck/releases).

| Build | pytest | `--self-test` on built .exe | Installer built |
|---|---|---|---|
| Win7 32-bit | 44 passed | PASS (on the real Win7 32-bit machine) | No — Inno Setup was not installed on the build machine |
| Win7 64-bit | — | — | — (needs a 64-bit Windows PC; the 32-bit exe runs on 64-bit Windows 7/11) |
| Win11 64-bit | — | — | — (same as above) |

## How to verify on your own hardware

1. Wire the Nano per [wiring.md](wiring.md) and upload the firmware.
2. Run the app and press each button — the Activity log shows each press.
3. Turn the potentiometer — the dashboard value moves smoothly.
4. Unplug USB mid-run: the app reports the disconnect and reconnects
   when you plug it back in.
5. Run `FaresDeck.exe --self-test` — it should print `SELF-TEST OK`.
