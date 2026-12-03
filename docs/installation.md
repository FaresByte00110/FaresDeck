# Installation Guide — Fares Deck

## Requirements

| Build | OS | Notes |
|---|---|---|
| `FaresDeck-Win7-x86.exe` | Windows 7 SP1 32-bit | Also runs on 64-bit Windows 7/10/11 |
| `FaresDeck-Win7-x64.exe` | Windows 7 SP1 64-bit | 64-bit Windows 7 only |
| `FaresDeck-Win11-x64.exe` | Windows 11 64-bit | Also runs on Windows 10 64-bit |

- **No Python installation is needed.** Each `.exe` is a standalone,
  portable build with everything bundled.
- **No internet connection is needed** to run the app.
- **No admin rights are needed** to run the portable `.exe`.
- About 30 MB disk space; ~40 MB RAM while running.

## Arduino driver (Windows 7 only)

Windows 11 installs the Nano's USB-serial driver automatically. On
Windows 7, a clone Nano (CH340 chip) usually needs the CH340 driver:

1. Plug in the Nano and open Device Manager.
2. If you see an unknown device or "USB2.0-Serial", install the CH340
   driver from the chip vendor (wch.cn) or the driver supplied with your
   Nano.
3. After installing, the Nano appears as a COM port (e.g. COM3).

Genuine Arduino Nanos (FTDI/ATmega16U2) use the standard Arduino driver.

## Portable version

1. Download the `.exe` for your system from the
   [Releases page](https://github.com/FaresByte00110/FaresDeck/releases).
2. Save it anywhere (e.g. `C:\FaresDeck\` or a USB stick).
3. Double-click to run. Configuration is stored in
   `%APPDATA%\FaresDeck\config.json` and survives restarts.

## Installer version

1. Download the matching `FaresDeck-*-Setup.exe`.
2. Run it (admin rights are needed for installation).
3. The installer creates a Start Menu shortcut and an optional
   "run at startup" entry. Uninstall from Windows Settings → Apps.

## Arduino firmware

1. Install the Arduino IDE (1.8.x or 2.x).
2. Open `firmware/fares_deck/fares_deck.ino`.
3. Select **Tools → Board → Arduino Nano** and
   **Tools → Processor → ATmega328P** (try "ATmega328P (Old Bootloader)"
   if the upload fails).
4. Select the Nano's COM port and click Upload.
5. The Nano prints a hello line on the serial port at 115200 baud.

## First run checklist

1. Wire the hardware per [wiring.md](wiring.md).
2. Upload the firmware.
3. Run Fares Deck — it auto-detects the Arduino and shows "Connected".
4. Press a physical button: the matching card flashes and its action runs.
5. Turn the potentiometer: the volume changes (default function).

If the app does not connect, see [troubleshooting.md](troubleshooting.md).
