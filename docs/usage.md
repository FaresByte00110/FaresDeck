# Usage — Fares Deck

## Dashboard

- **Status pill (top right):** Connected / Connecting / Disconnected.
- **Device card:** device ID, firmware version, number of buttons,
  potentiometer presence.
- **Potentiometer card:** live mapped value (0–100 by default) and a bar.
- **Activity log:** every button press, action result, pot change and
  connection event, newest at the bottom.

## Configuring a button

1. Click a button card (or its name/action text).
2. Set the **name** and **icon**.
3. Choose the **action**:
   - **Launch application** — pick an `.exe`/`.bat` with Browse.
   - **Open file** / **Open folder** — pick the target.
   - **Keyboard shortcut** — click *Record keys*, then press the
     combination (e.g. Ctrl+Alt+T). Click *Stop* when done.
   - **Volume up / down / mute** and **Play/pause / Next / Previous** —
     no further setup.
4. Uncheck **Enabled** to temporarily disable a button.
5. Click **Save**. The configuration is stored immediately and survives
   restarts.

Pressing the physical button runs its action at once; the card flashes
green in the app so you can see it register.

## Potentiometer

Default function: **system volume**. Turn the knob and the volume moves
smoothly; the dashboard shows the current value.

Change it in **Settings → Potentiometer**:

| Option | Meaning |
|---|---|
| Function | `volume` (system volume), `scroll` (mouse wheel), `custom` (a 0–100 style value shown on the dashboard) |
| Range | Output range the raw 0–1023 maps to (e.g. 0–100) |
| Sensitivity (1–10) | Higher = faster response, less smoothing |
| Dead zone | Raw ADC units ignored as noise (prevents jitter) |
| Invert direction | Flip the direction without rewiring |

## Settings

- **COM port:** Auto-detect (recommended) or a fixed port.
- **Baud rate:** 115200 (must match the firmware).
- **Connect automatically on startup / Reconnect automatically:**
  the app reconnects by itself when the USB cable is unplugged and
  plugged back in.
- **Start with Windows:** adds the app to the Windows startup list.
- **Configuration → Import / Export / Reset:** back up your setup as a
  JSON file, restore it later, or reset everything to defaults.

## Diagnostics

**Diagnostics** shows the live connection state, the list of available
COM ports, message/malformed-line counters, and buttons to send a ping
and refresh the port list. In demo mode (`--simulate`) it also offers
buttons to simulate physical presses and a potentiometer sweep.

## Demo mode (no Arduino)

Run `FaresDeck.exe --simulate` (or `python -m fares_deck --simulate`
from source) to explore the full interface with a virtual Arduino.
A yellow "Demo mode" label appears at the bottom.

## Configuration file

Settings live in `%APPDATA%\FaresDeck\config.json` (Windows) or
`~/.config/fares-deck/config.json` (Linux/macOS). A backup
`config.json.bak` is kept from the previous save; if the file is ever
corrupted, the app restores the backup automatically (or defaults,
preserving the corrupt file as `config.json.corrupt`).
