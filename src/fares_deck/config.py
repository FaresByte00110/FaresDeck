"""Fares Deck configuration — persistent local JSON with backup/recovery.

Storage location:
- Windows: %APPDATA%\\FaresDeck\\config.json
- Linux/macOS: ~/.config/fares-deck/config.json

The file is written atomically (temp file + replace) and a backup copy
(config.json.bak) is kept from the previous good save. Loading is defensive:
- missing file            -> defaults
- corrupt JSON            -> try the backup, else defaults (corrupt file is
                             preserved as config.json.corrupt for inspection)
- valid JSON, missing keys -> defaults fill in the gaps
- valid JSON, unknown keys -> preserved (forward compatibility)

The schema is versioned ("version": 1) so future releases can migrate.

Python 3.8 compatible.
"""

import json
import os
import shutil

CONFIG_VERSION = 1
APP_DIR_NAME = "FaresDeck"
CONFIG_FILE_NAME = "config.json"
BACKUP_FILE_NAME = "config.json.bak"
CORRUPT_FILE_NAME = "config.json.corrupt"

# Action types a button can be assigned. "none" = button does nothing.
ACTION_TYPES = (
    "none",
    "launch_app",
    "open_file",
    "open_folder",
    "hotkey",
    "volume_up",
    "volume_down",
    "volume_mute",
    "media_play_pause",
    "media_next",
    "media_prev",
)

POT_FUNCTIONS = ("volume", "scroll", "custom")

MAX_BUTTONS = 64  # protocol limit; initial hardware has 5


def default_config():
    """Return a fresh default configuration dict."""
    return {
        "version": CONFIG_VERSION,
        "com_port": "",            # "" = auto-detect
        "baud": 115200,
        "auto_connect": True,
        "auto_reconnect": True,
        "startup_with_windows": False,
        "theme": "dark",
        "pot": {
            "function": "volume",
            "min": 0,
            "max": 100,
            "sensitivity": 1,      # 1..10, higher = faster response
            "dead_zone": 2,        # raw ADC units ignored as noise
            "invert": False,
        },
        "buttons": [
            {"id": 1, "name": "Play / Pause", "icon": "play",
             "enabled": True,
             "action": {"type": "media_play_pause", "path": "", "keys": []}},
            {"id": 2, "name": "Mute", "icon": "mute",
             "enabled": True,
             "action": {"type": "volume_mute", "path": "", "keys": []}},
            {"id": 3, "name": "Volume Down", "icon": "vol_down",
             "enabled": True,
             "action": {"type": "volume_down", "path": "", "keys": []}},
            {"id": 4, "name": "Volume Up", "icon": "vol_up",
             "enabled": True,
             "action": {"type": "volume_up", "path": "", "keys": []}},
            {"id": 5, "name": "My App", "icon": "app",
             "enabled": True,
             "action": {"type": "launch_app", "path": "", "keys": []}},
        ],
    }


def default_config_dir():
    """Return the platform config directory for Fares Deck."""
    if os.name == "nt":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        return os.path.join(base, APP_DIR_NAME)
    return os.path.join(os.path.expanduser("~"), ".config", "fares-deck")


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _validate_button(button, fallback_id):
    """Sanitize one button entry; returns a clean dict or None to drop it."""
    if not isinstance(button, dict):
        return None
    bid = button.get("id", fallback_id)
    if not _is_int(bid) or bid < 1 or bid > MAX_BUTTONS:
        return None
    action = button.get("action")
    if not isinstance(action, dict):
        action = {"type": "none", "path": "", "keys": []}
    atype = action.get("type", "none")
    if atype not in ACTION_TYPES:
        atype = "none"
    keys = action.get("keys", [])
    if not isinstance(keys, list):
        keys = []
    keys = [str(k) for k in keys if isinstance(k, (str, int))]
    path = action.get("path", "")
    if not isinstance(path, str):
        path = ""
    name = button.get("name", "Button %d" % bid)
    if not isinstance(name, str) or not name.strip():
        name = "Button %d" % bid
    icon = button.get("icon", "app")
    if not isinstance(icon, str):
        icon = "app"
    return {
        "id": bid,
        "name": name[:64],
        "icon": icon[:32],
        "enabled": bool(button.get("enabled", True)),
        "action": {"type": atype, "path": path, "keys": keys},
    }


def _validate_pot(pot):
    """Sanitize the potentiometer section; returns a clean dict."""
    if not isinstance(pot, dict):
        pot = {}
    func = pot.get("function", "volume")
    if func not in POT_FUNCTIONS:
        func = "volume"
    lo = pot.get("min", 0)
    hi = pot.get("max", 100)
    if not _is_int(lo):
        lo = 0
    if not _is_int(hi):
        hi = 100
    if lo > hi:
        lo, hi = hi, lo
    sens = pot.get("sensitivity", 1)
    if not _is_int(sens) or sens < 1:
        sens = 1
    if sens > 10:
        sens = 10
    dz = pot.get("dead_zone", 2)
    if not _is_int(dz) or dz < 0:
        dz = 2
    if dz > 64:
        dz = 64
    return {
        "function": func,
        "min": lo,
        "max": hi,
        "sensitivity": sens,
        "dead_zone": dz,
        "invert": bool(pot.get("invert", False)),
    }


def sanitize(data):
    """Merge loaded data over defaults and validate every field."""
    cfg = default_config()
    if not isinstance(data, dict):
        return cfg
    if _is_int(data.get("baud")) and 1200 <= data["baud"] <= 115200:
        cfg["baud"] = data["baud"]
    if isinstance(data.get("com_port"), str):
        cfg["com_port"] = data["com_port"][:64]
    cfg["auto_connect"] = bool(data.get("auto_connect", True))
    cfg["auto_reconnect"] = bool(data.get("auto_reconnect", True))
    cfg["startup_with_windows"] = bool(data.get("startup_with_windows", False))
    if data.get("theme") in ("dark", "light"):
        cfg["theme"] = data["theme"]
    cfg["pot"] = _validate_pot(data.get("pot"))
    buttons = data.get("buttons")
    if isinstance(buttons, list) and buttons:
        clean = []
        seen = set()
        for i, b in enumerate(buttons, start=1):
            entry = _validate_button(b, i)
            if entry is None or entry["id"] in seen:
                continue
            seen.add(entry["id"])
            clean.append(entry)
        if clean:
            clean.sort(key=lambda b: b["id"])
            cfg["buttons"] = clean
    return cfg


class ConfigManager(object):
    """Load/save the Fares Deck configuration with backup and recovery."""

    def __init__(self, config_dir=None):
        self.config_dir = config_dir or default_config_dir()
        self.path = os.path.join(self.config_dir, CONFIG_FILE_NAME)
        self.backup_path = os.path.join(self.config_dir, BACKUP_FILE_NAME)
        self.corrupt_path = os.path.join(self.config_dir, CORRUPT_FILE_NAME)
        self.data = default_config()
        self.last_error = ""

    def load(self):
        """Load config from disk (defaults on any problem). Returns the data."""
        self.last_error = ""
        if not os.path.exists(self.path):
            self.data = default_config()
            return self.data
        raw = None
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
        except (ValueError, OSError, UnicodeDecodeError) as exc:
            self.last_error = "config corrupt: %s" % exc
            raw = self._load_backup()
            if raw is None:
                self._preserve_corrupt()
                self.data = default_config()
                return self.data
        self.data = sanitize(raw)
        return self.data

    def _load_backup(self):
        if not os.path.exists(self.backup_path):
            return None
        try:
            with open(self.backup_path, "r", encoding="utf-8") as fh:
                return json.load(fh)
        except (ValueError, OSError, UnicodeDecodeError):
            return None

    def _preserve_corrupt(self):
        try:
            shutil.copyfile(self.path, self.corrupt_path)
        except OSError:
            pass

    def save(self):
        """Save config atomically; keeps the previous file as backup."""
        os.makedirs(self.config_dir, exist_ok=True)
        tmp_path = self.path + ".tmp"
        text = json.dumps(self.data, indent=2, ensure_ascii=False)
        try:
            with open(tmp_path, "w", encoding="utf-8") as fh:
                fh.write(text)
            if os.path.exists(self.path):
                shutil.copyfile(self.path, self.backup_path)
            os.replace(tmp_path, self.path)
            return True
        except OSError as exc:
            self.last_error = "config save failed: %s" % exc
            try:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except OSError:
                pass
            return False

    def export_to(self, dest_path):
        """Export the current config to an arbitrary file. Returns bool."""
        try:
            with open(dest_path, "w", encoding="utf-8") as fh:
                json.dump(self.data, fh, indent=2, ensure_ascii=False)
            return True
        except OSError as exc:
            self.last_error = "export failed: %s" % exc
            return False

    def import_from(self, src_path):
        """Import config from a file (validated). Returns True on success."""
        try:
            with open(src_path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
        except (ValueError, OSError, UnicodeDecodeError) as exc:
            self.last_error = "import failed: %s" % exc
            return False
        self.data = sanitize(raw)
        return self.save()

    # -- convenience accessors -------------------------------------------

    def get_button(self, button_id):
        for b in self.data["buttons"]:
            if b["id"] == button_id:
                return b
        return None

    def set_button(self, button_id, button):
        clean = _validate_button(button, button_id)
        if clean is None:
            return False
        for i, b in enumerate(self.data["buttons"]):
            if b["id"] == button_id:
                self.data["buttons"][i] = clean
                return True
        self.data["buttons"].append(clean)
        self.data["buttons"].sort(key=lambda b: b["id"])
        return True

    def reset(self):
        self.data = default_config()
        return self.save()
