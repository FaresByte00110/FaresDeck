# Build Guide — Fares Deck

## Dependency table

| Component | Windows 7 builds | Windows 11 build | Why |
|---|---|---|---|
| Python | 3.8.10 | 3.12 | 3.8 is the last Python that runs on Windows 7 |
| PyInstaller | 5.13.2 | 6.10.0 | 5.13.2 is the last PyInstaller with Windows 7 support |
| pyserial | 3.5 | 3.5 | Last version supporting Python 3.8; works on 3.12 too |
| Pillow | 10.4.0 | 10.4.0 | Last version supporting Python 3.8; runtime use: screenshots (ImageGrab) and the tray icon |
| pystray | 0.19.x | 0.19.x | Last line supporting Python 3.8; system tray (optional — guarded import, the app runs without it) |
| UI framework | Tkinter (stdlib) | Tkinter (stdlib) | Built into Python, no extra dependency, Win7-safe |
| Windows APIs | ctypes (stdlib) | ctypes (stdlib) | SendInput virtual keys; no audio library needed |
| pytest | 7.4.4 | 7.4.4 | Tests only, not bundled |

Everything except pyserial, Pillow and pystray is Python's standard
library, which is why the builds stay small and Windows 7-compatible.
Pillow and pystray are the only new runtime dependencies in v1.1.0, and
both are pinned to the last versions that still support Python 3.8.

> **Tray note:** the system tray (`src/fares_deck/ui/tray.py`) imports
> pystray behind a guard: if pystray (or its backend) cannot be imported
> — e.g. on a headless machine — tray features are silently disabled and
> the app works exactly as before. The PyInstaller specs list pystray
> and Pillow in `hiddenimports` so the frozen `.exe` includes them; the
> self-test and pytest never depend on a working tray.

## Building on your own Windows PC (recommended)

GitHub Actions is disabled on the maintainer's account, so the automated
workflow in `.github/workflows/` cannot run there. Until Actions is
re-enabled (via GitHub Support), build on a Windows PC instead:

1. Clone the repo (or download it as a ZIP and extract it).
2. Double-click **`packaging\build-windows.bat`**.
3. The script finds your existing Python 3.8 and uses it (Python 3.8 is
   the last version that runs on Windows 7, so it is exactly the right
   toolchain). If only one architecture is installed, it downloads the
   official Python 3.8.10 installer for the missing one (32-bit for the
   Win7 32-bit build, 64-bit for the other two) to `C:\FaresDeckBuild\`.
   Then for each target: installs the pinned dependencies, runs the
   test suite, builds the `.exe` with PyInstaller 5.13.2, smoke-tests
   it (`--self-test`), and builds the Inno Setup installer when Inno
   Setup 6 is installed. All three local builds use the Win7-safe
   toolchain (Python 3.8 + PyInstaller 5.13.2); the same binaries run
   on Windows 11 too.
4. Results land in `dist\`:
   `FaresDeck-Win7-x86.exe`, `FaresDeck-Win7-x64.exe`,
   `FaresDeck-Win11-x64.exe` (plus the matching `*-Setup.exe` installers).

No Python installation is needed beforehand and no admin rights are
needed for the builds themselves (only the optional installer step uses
Inno Setup). The whole run takes roughly 10–20 minutes on first run
(mostly downloads), a few minutes afterwards.

On 32-bit Windows the script builds only the 32-bit exe — a 64-bit
Python cannot install there. That is fine: the 32-bit exe runs on
64-bit Windows 7 and Windows 11 as well (WoW64), so one build covers
all three targets. The separate 64-bit builds exist for users on a
64-bit PC and are produced by the same script there.

## Building locally on Windows (manual)

```bat
git clone https://github.com/FaresByte00110/FaresDeck.git
cd FaresDeck
py -3.8 -m venv .venv
.venv\Scripts\activate
pip install -r requirements-win7.txt
pyinstaller packaging\fares_deck_win7_64.spec
```

The `.exe` appears in `dist\`. Use `requirements-win11.txt` and
`fares_deck_win11_64.spec` for the Windows 11 build; for the 32-bit build
use a 32-bit Python 3.8 (`py -3.8-32`) with `fares_deck_win7_32.spec`.

The specs build from `packaging/launcher.py`, not from
`src/fares_deck/main.py` directly: PyInstaller bundles the Analysis
script as a top-level module, and `main.py` uses relative imports, which
fail there. The launcher imports the package properly instead. All
paths in the specs are anchored at the repository root via `SPECPATH`,
so they work no matter which directory PyInstaller is run from.

### Installer (optional, needs Inno Setup)

```bat
iscc packaging\fares_deck_win7_64.iss
```

## Automated builds (GitHub Actions)

> **Currently inactive:** GitHub Actions is disabled on the maintainer's
> account, so this workflow does not run. It is kept in the repo so the
> builds work unchanged once Actions is re-enabled (contact GitHub
> Support to re-enable it). Until then, use
> `packaging\build-windows.bat` on a Windows PC (see above).

`.github/workflows/build-windows.yml` builds all three executables on
Windows runners:

| Job | Runner | Python | Arch | PyInstaller |
|---|---|---|---|---|
| `win7-32` | windows-2022 | 3.8.10 | x86 | 5.13.2 |
| `win7-64` | windows-2022 | 3.8.10 | x64 | 5.13.2 |
| `win11-64` | windows-2022 | 3.12 | x64 | 6.10.0 |

Each job runs the test suite, builds the `.exe`, runs
`FaresDeck.exe --self-test` on the built binary, builds the Inno Setup
installer, and uploads both as artifacts. Pushing a tag `vX.Y.Z` creates
a GitHub Release with all six files.

## Protocol notes (for contributors)

The wire protocol is JSON Lines at 115200 baud; the single source of truth
is `src/fares_deck/protocol.py` (the firmware mirrors it by hand).

- `hello` — sent once by the Arduino after boot/reset. The app replies
  with `ok`. The app reads the button count from it.
- `btn` — `{"t":"btn","n":<1-based>,"s":<1 press|0 release>}`.
- `pot` — `{"t":"pot","v":<0..1023>}`, sent on change (>= 4 raw units).
- `ping`/`pong` — liveness check; `hb` — heartbeat every 2 s.
- Unknown types and out-of-range values are rejected and counted as
  malformed; they never crash the app.

To add a second potentiometer channel, add a `"ch"` field to `pot`
messages and a `pot2` section to the config; the firmware's `updatePot()`
and `PotentiometerProcessor` are the only places that need the change.

## Running the tests

```bash
pip install -r requirements.txt
python -m pytest -q            # protocol, config, pot, serial, actions,
                               # theme, long-press
xvfb-run python -m pytest tests/test_ui_smoke.py -q   # UI (needs display)
python -m fares_deck --self-test   # headless checks (also used by CI)
```

The serial tests use the built-in virtual Arduino (`simulator.py`);
no hardware is required. They are labelled SIMULATED in
[test-results.md](test-results.md).
