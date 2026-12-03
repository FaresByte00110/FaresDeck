# Usage — Fares Deck

## Dashboard

- **Status pill (top right):** Connected / Connecting / Disconnected.
- **Device card:** device ID, firmware version, number of buttons,
  potentiometer presence.
- **Potentiometer card:** live mapped value (0–100 by default) and a bar.
- **Activity log:** every button press, action result, pot change and
  connection event, newest at the bottom.
- **Profiles dropdown (header):** switch between saved profiles.
- **"+" card (end of the grid):** add a new button (see below).

## Configuring a button

1. Click a button card (or its name/action text).
2. Set the **name** and **icon** (live preview on the right).
3. Pick a **color**: Default (uses the appearance accent), one of the
   preset swatches, or a custom `#RRGGBB` hex.
4. Choose the **action** (short press):
   - **Launch application** — click **Browse...** to pick a program
     (`.exe`, `.bat`, `.cmd`, `.lnk` Windows shortcut), or paste/type
     the path in the text field. The chosen path is shown in the field.
   - **Open file** / **Open folder** — pick the target with Browse.
   - **Shortcut (keyboard hotkey)** — either click **Record keys** and
     press the combination (e.g. Ctrl+Alt+T), or pick a one-click
     preset: Ctrl+C, Ctrl+V, Ctrl+X, Alt+Tab, Win+D, Ctrl+Z, Ctrl+S.
   - **Open URL** — type or paste a URL (`https://` is added if missing).
   - **Lock computer** — locks Windows (Win+L equivalent).
   - **Type text** — types the text you enter, as if from the keyboard.
   - **Take screenshot** — saves a PNG to `~/Pictures` (your Pictures
     folder) named `FaresDeck-YYYYMMDD-HHMMSS.png`.
   - **Switch profile** — cycles to the next profile.
   - **Volume up / down / mute** and **Play/pause / Next / Previous** —
     no further setup.
5. **Long-press action (hold the button):** a second, identical action
   editor. Set an action to run when the button is held down past the
   long-press time (Settings → Behavior, default 600 ms). Leave it on
   "No action" and the button behaves exactly as before (fires on press).
   A long-press never also fires the short-press action.
6. Uncheck **Enabled** to temporarily disable a button.
7. Click **Save**. The configuration is stored immediately and survives
   restarts.

Pressing the physical button runs its action at once; the card flashes
green in the app so you can see it register. A long-press flashes the
card in the accent color instead.

## Adding and deleting buttons

The grid matches the buttons you actually have wired (up to 11,
D2–D12):

- **Add:** click the **"+" card** at the end of the grid. It creates a
  new button with the next free id, enabled, named "Button N", icon
  "app", action none — then click its card to configure it. The "+"
  card disappears once all 11 buttons exist.
- **Delete:** open the button editor and click **Delete**, then confirm.
  The button and its card are removed. All buttons (1–11) can be
  deleted; the remaining buttons keep their ids (no renumbering).
- **No hardware, no problem:** an added button with nothing wired to
  its pin simply never receives press events — its card still shows and
  the app stays idle for it. Wire the button later and it starts working
  with no app change.
- **Reappearing after reconnect:** when the Arduino connects, it reports
  how many buttons the firmware has (11). Any id missing from the config
  is re-added as a **disabled** placeholder (hidden by default). So a
  button you deleted may quietly reappear as a hidden disabled entry
  after a reconnect — it stays invisible and does nothing. To use it
  again, turn off "Hide disabled buttons" in Settings → Appearance (or
  delete the placeholder's id from the config file).

## Appearance (Settings → Appearance)

- **Theme:** dark or light. Applies immediately, no restart.
- **Accent color:** a preset (green, blue, orange, purple, red, teal)
  or a custom `#RRGGBB` hex. Used for highlights and for buttons whose
  color is "Default".
- **Show activity log / Show potentiometer panel:** hide panels you
  don't need.
- **Always on top:** keep the window above other windows.
- **Hide disabled buttons:** hide cards for disabled buttons.
- **Button columns (3–6):** how many cards per row.

## Behavior (Settings → Behavior)

- **Play a sound on button press:** a short beep on Windows.
- **Minimize to system tray / Close to system tray:** hide the window
  to the tray instead of minimizing/quitting (needs the tray icon;
  right-click it for Show/Hide, profile switching, Quit). If the tray
  is unavailable, these settings do nothing and the app behaves as
  before.
- **Long-press time (ms, 200–3000):** how long a button must be held
  before its long-press action fires.

## Profiles (Settings → Profiles, or the header dropdown)

A profile is a complete saved setup (buttons, appearance, behavior,
potentiometer). The active profile name is shown in the header.

- **Switch:** pick a profile from the header dropdown, or assign a
  button the **Switch profile** action to cycle through them.
- **Save current settings as:** type a name and click **Save profile**.
- **Manage profile:** pick a saved profile to **Rename** or **Delete**
  it. The "Default" profile cannot be deleted.
- Profiles live in `<config dir>/profiles/<name>.json` and use the same
  format as the main config, so they can be copied or edited by hand.

## Potentiometer

Default function: **system volume**. Turn the knob and the volume moves
smoothly; the dashboard shows the current value.

Change it in **Settings → Potentiometer**:

| Option | Meaning |
|---|---|
| Function | `volume` (system volume), `scroll` (mouse wheel), `custom` (a 0–100 style value shown on the dashboard) |
| Range | Output range the raw 0–1023 maps to (e.g. 0–100) |
| Step (1–20) | Volume key presses / scroll notches per mapped unit change |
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

## System tray

When "Minimize to system tray" or "Close to system tray" is on (and the
tray is available), the app hides to the tray icon instead of closing.
Right-click the tray icon for **Show/Hide**, the profile list (switch
with one click), and **Quit**. The tray needs `pystray`; if it cannot
be loaded the app simply runs without a tray — nothing else changes.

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

Old version-1 configs still load: the app fills in the new sections
(appearance, behavior, long-press actions, button colors, pot step)
with defaults and keeps all your buttons.
