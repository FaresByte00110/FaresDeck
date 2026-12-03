"""Button action execution.

An action is the dict stored in the configuration for one button:

    {"type": "launch_app"|"open_file"|"open_folder"|"hotkey"|
             "volume_up"|"volume_down"|"volume_mute"|
             "media_play_pause"|"media_next"|"media_prev"|
             "open_url"|"lock_pc"|"type_text"|"screenshot"|
             "switch_profile"|"none",
     "path": "<file/folder/app path or URL, when relevant>",
     "keys": ["ctrl", "alt", "t"],   # hotkey only
     "text": "<text to type>"}        # type_text only

Execution is defensive: a missing file, an unknown key, or a platform that
cannot perform the action is reported as a (success=False, message) result —
it never raises and never crashes the app.

Volume and media actions go through win32util (SendInput virtual keys), so
they work on Windows 7 and Windows 11 without admin rights and without any
audio library. On non-Windows platforms they report "not available".

"switch_profile" is intercepted by the application itself (it cycles the
active profile); actions.execute() deliberately does not perform it.

Python 3.8 compatible.
"""

import datetime
import os
import subprocess
import sys
import webbrowser

from . import win32util


def _launch(path):
    """Open an executable / file / folder with the OS default handler."""
    if not path:
        return False, "no path configured for this button"
    if not os.path.exists(path):
        return False, "path does not exist: %s" % path
    try:
        if os.name == "nt":
            os.startfile(path)  # noqa: S606 - user-configured local path
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
        return True, "launched %s" % os.path.basename(path)
    except OSError as exc:
        return False, "could not launch: %s" % exc


def _open_url(path):
    """Open a URL in the default browser."""
    url = (path or "").strip()
    if not url:
        return False, "no URL configured for this button"
    if "://" not in url:
        url = "https://" + url
    try:
        if webbrowser.open(url):
            return True, "opened %s" % url
        return False, "could not open URL: %s" % url
    except Exception as exc:  # noqa: BLE001 - report, don't crash
        return False, "could not open URL: %s" % exc


def _pictures_dir():
    """Return the folder screenshots are saved to.

    Kept as a tiny helper (instead of inlining the path) so tests can
    redirect it deterministically: on Windows, os.path.expanduser("~")
    ignores a patched HOME and resolves via USERPROFILE, so a test
    cannot redirect the folder with an env var alone.
    """
    return os.path.join(os.path.expanduser("~"), "Pictures")


def _take_screenshot():
    """Capture the screen to ~/Pictures/FaresDeck-YYYYMMDD-HHMMSS.png.

    Pillow (ImageGrab) is optional: when it is unavailable the action
    reports failure instead of crashing.
    """
    try:
        from PIL import ImageGrab
    except ImportError:
        return False, "screenshots need Pillow (not installed)"
    pictures = _pictures_dir()
    try:
        os.makedirs(pictures, exist_ok=True)
    except OSError:
        pass
    name = "FaresDeck-%s.png" % datetime.datetime.now().strftime(
        "%Y%m%d-%H%M%S")
    dest = os.path.join(pictures, name)
    try:
        image = ImageGrab.grab()
        image.save(dest, "PNG")
    except Exception as exc:  # noqa: BLE001 - report, don't crash
        return False, "screenshot failed: %s" % exc
    return True, "screenshot saved to %s" % dest


def execute(action):
    """Execute one action dict. Returns (success, message)."""
    if not isinstance(action, dict):
        return False, "invalid action"
    atype = action.get("type", "none")

    if atype == "none":
        return True, "no action assigned"

    if atype in ("launch_app", "open_file", "open_folder"):
        return _launch(action.get("path", ""))

    if atype == "hotkey":
        keys = action.get("keys") or []
        if not keys:
            return False, "hotkey has no keys configured"
        if win32util.send_hotkey(keys):
            return True, "sent hotkey %s" % "+".join(str(k) for k in keys)
        return False, "hotkey not available on this system"

    if atype == "volume_up":
        if win32util.volume_up(1):
            return True, "volume up"
        return False, "volume control not available on this system"

    if atype == "volume_down":
        if win32util.volume_down(1):
            return True, "volume down"
        return False, "volume control not available on this system"

    if atype == "volume_mute":
        if win32util.volume_mute():
            return True, "mute toggled"
        return False, "volume control not available on this system"

    if atype == "media_play_pause":
        if win32util.media_play_pause():
            return True, "play/pause toggled"
        return False, "media keys not available on this system"

    if atype == "media_next":
        if win32util.media_next():
            return True, "next track"
        return False, "media keys not available on this system"

    if atype == "media_prev":
        if win32util.media_prev():
            return True, "previous track"
        return False, "media keys not available on this system"

    if atype == "open_url":
        return _open_url(action.get("path", ""))

    if atype == "lock_pc":
        if win32util.lock_workstation():
            return True, "computer locked"
        return False, "lock not available on this system"

    if atype == "type_text":
        text = action.get("text", "")
        if not text:
            return False, "no text configured for this button"
        if win32util.type_text(text):
            return True, "typed %d characters" % len(text)
        return False, "typing not available on this system"

    if atype == "screenshot":
        return _take_screenshot()

    if atype == "switch_profile":
        # Handled by the application (it cycles the active profile);
        # executing it here would do nothing useful.
        return False, "switch_profile is handled by the app"

    return False, "unknown action type: %s" % atype


def execute_pot_event(event):
    """Execute one potentiometer event from pot.PotentiometerProcessor.

    event is ("volume_delta", steps) | ("scroll_delta", steps) |
    ("value", mapped). Returns (success, message). Volume steps are capped
    per call so a fast pot sweep cannot flood the system with key events.
    """
    kind, value = event
    if kind == "volume_delta":
        steps = max(-50, min(50, int(value)))
        if steps > 0:
            ok = win32util.volume_up(steps)
        elif steps < 0:
            ok = win32util.volume_down(-steps)
        else:
            return True, "volume unchanged"
        return (ok, "volume %+d" % steps) if ok else (
            False, "volume control not available on this system")
    if kind == "scroll_delta":
        if win32util.mouse_wheel(value):
            return True, "scrolled %+d" % value
        return False, "scroll not available on this system"
    if kind == "value":
        return True, "value %d" % value
    return False, "unknown pot event: %s" % kind


def describe(action):
    """Human-readable one-line description of an action dict."""
    if not isinstance(action, dict):
        return "No action"
    atype = action.get("type", "none")
    labels = {
        "none": "No action",
        "launch_app": "Launch app",
        "open_file": "Open file",
        "open_folder": "Open folder",
        "hotkey": "Hotkey",
        "volume_up": "Volume up",
        "volume_down": "Volume down",
        "volume_mute": "Mute / unmute",
        "media_play_pause": "Play / pause",
        "media_next": "Next track",
        "media_prev": "Previous track",
        "open_url": "Open URL",
        "lock_pc": "Lock computer",
        "type_text": "Type text",
        "screenshot": "Take screenshot",
        "switch_profile": "Switch profile",
    }
    text = labels.get(atype, atype)
    if atype in ("launch_app", "open_file", "open_folder"):
        path = action.get("path") or ""
        if path:
            text += ": " + os.path.basename(path)
    elif atype == "open_url":
        url = action.get("path") or ""
        if url:
            text += ": " + url
    elif atype == "type_text":
        value = action.get("text") or ""
        if value:
            text += ": " + (value[:24] + ("..." if len(value) > 24 else ""))
    elif atype == "hotkey":
        keys = action.get("keys") or []
        if keys:
            text += ": " + "+".join(str(k) for k in keys)
    return text
