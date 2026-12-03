"""Button action execution.

An action is the dict stored in the configuration for one button:

    {"type": "launch_app"|"open_file"|"open_folder"|"hotkey"|
             "volume_up"|"volume_down"|"volume_mute"|
             "media_play_pause"|"media_next"|"media_prev"|"none",
     "path": "<file/folder/app path, when relevant>",
     "keys": ["ctrl", "alt", "t"]}   # hotkey only

Execution is defensive: a missing file, an unknown key, or a platform that
cannot perform the action is reported as a (success=False, message) result —
it never raises and never crashes the app.

Volume and media actions go through win32util (SendInput virtual keys), so
they work on Windows 7 and Windows 11 without admin rights and without any
audio library. On non-Windows platforms they report "not available".

Python 3.8 compatible.
"""

import os
import subprocess
import sys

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
    }
    text = labels.get(atype, atype)
    if atype in ("launch_app", "open_file", "open_folder"):
        path = action.get("path") or ""
        if path:
            text += ": " + os.path.basename(path)
    elif atype == "hotkey":
        keys = action.get("keys") or []
        if keys:
            text += ": " + "+".join(str(k) for k in keys)
    return text
