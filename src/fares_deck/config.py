"""Fares Deck configuration — persistent local JSON with backup/recovery.

Storage location:
- Windows: %APPDATA%\\FaresDeck\\config.json
- Linux/macOS: ~/.config/fares-deck/config.json

Profiles live in <config_dir>/profiles/<name>.json; the "Default" profile
is the main config.json itself.

The file is written atomically (temp file + replace) and a backup copy
(config.json.bak) is kept from the previous good save. Loading is defensive:
- missing file            -> defaults
- corrupt JSON            -> try the backup, else defaults (corrupt file is
                             preserved as config.json.corrupt for inspection)
- valid JSON, missing keys -> defaults fill in the gaps
- valid JSON, unknown keys -> preserved (forward compatibility)

The schema is versioned ("version": 2) so future releases can migrate.
Version 1 configs load fine: missing v2 keys are filled with defaults and
the user's buttons are kept.

Python 3.8 compatible.
"""

import json
import os
import re
import shutil

CONFIG_VERSION = 2
APP_DIR_NAME = "FaresDeck"
CONFIG_FILE_NAME = "config.json"
BACKUP_FILE_NAME = "config.json.bak"
CORRUPT_FILE_NAME = "config.json.corrupt"
PROFILES_DIR_NAME = "profiles"

# Action types a button can be assigned. "none" = button does nothing.
# "switch_profile" is intercepted by the app (it cycles profiles); it is
# never executed by actions.execute().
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
    "open_url",
    "lock_pc",
    "type_text",
    "screenshot",
    "switch_profile",
)

POT_FUNCTIONS = ("volume", "scroll", "custom")

# Accent preset names (the actual colors live in ui/theme.py ACCENTS).
# A custom accent is a #RRGGBB hex string instead.
ACCENT_PRESETS = ("green", "blue", "orange", "purple", "red", "teal")
THEMES = ("dark", "light")
_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

MAX_BUTTONS = 64  # protocol limit; initial hardware has 11
MAX_PANEL_BUTTONS = 11  # firmware buttons D2-D12; the app never adds more

DEFAULT_PROFILE = "Default"


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _validate_accent(value):
    """Return a valid accent (preset name or #RRGGBB hex), else 'green'."""
    if isinstance(value, str):
        value = value.strip()
        if value in ACCENT_PRESETS:
            return value
        if _HEX_RE.match(value):
            return value.lower()
    return "green"


def _validate_profile_name(value):
    """Return a safe profile name, or '' when unusable.

    Names become file names, so only letters, digits, space, '-', '_'
    and '.' are kept. 'Default' is always valid.
    """
    if not isinstance(value, str):
        return ""
    name = value.strip()
    if not name or len(name) > 64:
        return ""
    if name in (".", ".."):
        return ""
    clean = "".join(c for c in name
                    if c.isalnum() or c in (" ", "-", "_", "."))
    clean = clean.strip(" .")
    if not clean or clean in (".", ".."):
        return ""
    return clean


def _validate_action(action):
    """Sanitize one action dict; returns a clean dict (never None)."""
    if not isinstance(action, dict):
        action = {}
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
    text = action.get("text", "")
    if not isinstance(text, str):
        text = ""
    return {"type": atype, "path": path, "keys": keys, "text": text[:512]}


def default_button(button_id):
    """Return the default entry for one button id."""
    enabled = button_id <= 5
    names = {
        1: "Play / Pause", 2: "Mute", 3: "Volume Down",
        4: "Volume Up", 5: "My App",
    }
    icons = {
        1: "play", 2: "mute", 3: "vol_down", 4: "vol_up", 5: "app",
    }
    actions = {
        1: "media_play_pause", 2: "volume_mute", 3: "volume_down",
        4: "volume_up", 5: "launch_app",
    }
    return {
        "id": button_id,
        "name": names.get(button_id, "Button %d" % button_id),
        "icon": icons.get(button_id, "app"),
        "color": "",
        "enabled": enabled,
        "action": {"type": actions.get(button_id, "none"), "path": "",
                   "keys": [], "text": ""},
        "long_press_action": {"type": "none", "path": "", "keys": [],
                              "text": ""},
    }


def default_config():
    """Return a fresh default configuration dict (schema version 2)."""
    return {
        "version": CONFIG_VERSION,
        "profile": DEFAULT_PROFILE,
        "com_port": "",            # "" = auto-detect
        "baud": 115200,
        "auto_connect": True,
        "auto_reconnect": True,
        "startup_with_windows": False,
        "appearance": {
            "theme": "dark",       # "dark" | "light"
            "accent": "green",     # preset name or #RRGGBB hex
            "show_activity": True,
            "show_pot": True,
            "always_on_top": False,
            "columns": 5,          # button grid columns, 3..6
            "hide_disabled": True,
        },
        "behavior": {
            "sound_on_press": False,
            "minimize_to_tray": False,
            "close_to_tray": False,
            "long_press_ms": 600,  # press-and-hold threshold, 200..3000
        },
        "pot": {
            "function": "volume",
            "min": 0,
            "max": 100,
            "sensitivity": 1,      # 1..10, higher = faster response
            "dead_zone": 2,        # raw ADC units ignored as noise
            "invert": False,
            "step": 1,             # volume key presses / scroll notches
                                   # per mapped unit change, 1..20
        },
        "buttons": [default_button(i) for i in range(1, 12)],
    }


def default_config_dir():
    """Return the platform config directory for Fares Deck."""
    if os.name == "nt":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        return os.path.join(base, APP_DIR_NAME)
    return os.path.join(os.path.expanduser("~"), ".config", "fares-deck")


def _validate_button(button, fallback_id):
    """Sanitize one button entry; returns a clean dict or None to drop it."""
    if not isinstance(button, dict):
        return None
    bid = button.get("id", fallback_id)
    if not _is_int(bid) or bid < 1 or bid > MAX_BUTTONS:
        return None
    name = button.get("name", "Button %d" % bid)
    if not isinstance(name, str) or not name.strip():
        name = "Button %d" % bid
    icon = button.get("icon", "app")
    if not isinstance(icon, str):
        icon = "app"
    color = button.get("color", "")
    if not isinstance(color, str):
        color = ""
    color = color.strip()
    if color and not _HEX_RE.match(color):
        color = ""
    if color:
        color = color.lower()
    return {
        "id": bid,
        "name": name[:64],
        "icon": icon[:32],
        "color": color,
        "enabled": bool(button.get("enabled", True)),
        "action": _validate_action(button.get("action")),
        "long_press_action": _validate_action(
            button.get("long_press_action")),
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
    step = pot.get("step", 1)
    if not _is_int(step) or step < 1:
        step = 1
    if step > 20:
        step = 20
    return {
        "function": func,
        "min": lo,
        "max": hi,
        "sensitivity": sens,
        "dead_zone": dz,
        "invert": bool(pot.get("invert", False)),
        "step": step,
    }


def _validate_appearance(appearance, legacy_theme=None):
    """Sanitize the appearance section; returns a clean dict."""
    if not isinstance(appearance, dict):
        appearance = {}
    theme = appearance.get("theme", legacy_theme)
    if theme not in THEMES:
        theme = "dark"
    columns = appearance.get("columns", 5)
    if not _is_int(columns) or columns < 3:
        columns = 3
    if columns > 6:
        columns = 6
    return {
        "theme": theme,
        "accent": _validate_accent(appearance.get("accent", "green")),
        "show_activity": bool(appearance.get("show_activity", True)),
        "show_pot": bool(appearance.get("show_pot", True)),
        "always_on_top": bool(appearance.get("always_on_top", False)),
        "columns": columns,
        "hide_disabled": bool(appearance.get("hide_disabled", True)),
    }


def _validate_behavior(behavior):
    """Sanitize the behavior section; returns a clean dict."""
    if not isinstance(behavior, dict):
        behavior = {}
    ms = behavior.get("long_press_ms", 600)
    if not _is_int(ms) or ms < 200:
        ms = 200
    if ms > 3000:
        ms = 3000
    return {
        "sound_on_press": bool(behavior.get("sound_on_press", False)),
        "minimize_to_tray": bool(behavior.get("minimize_to_tray", False)),
        "close_to_tray": bool(behavior.get("close_to_tray", False)),
        "long_press_ms": ms,
    }


def sanitize(data):
    """Merge loaded data over defaults and validate every field.

    Accepts version 1 configs (no "appearance"/"behavior" sections, five
    buttons, no "color"/"long_press_action"/"step") and migrates them:
    new keys are filled with defaults, existing buttons are kept.
    """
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
    profile = _validate_profile_name(data.get("profile"))
    if profile:
        cfg["profile"] = profile
    # v1 configs stored the theme at the top level; v2 keeps it in
    # appearance.theme. The top-level key still wins when present.
    legacy_theme = data.get("theme")
    cfg["appearance"] = _validate_appearance(data.get("appearance"),
                                             legacy_theme)
    cfg["behavior"] = _validate_behavior(data.get("behavior"))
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
        self.profiles_dir = os.path.join(self.config_dir,
                                         PROFILES_DIR_NAME)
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

    def _write_json_atomic(self, dest_path, data):
        """Write a dict as JSON atomically. Returns True on success."""
        try:
            os.makedirs(os.path.dirname(dest_path), exist_ok=True)
        except OSError:
            pass
        tmp_path = dest_path + ".tmp"
        try:
            with open(tmp_path, "w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=2, ensure_ascii=False)
            os.replace(tmp_path, dest_path)
            return True
        except OSError as exc:
            self.last_error = "config save failed: %s" % exc
            try:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except OSError:
                pass
            return False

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

    # -- profiles ----------------------------------------------------------

    def _profile_path(self, name):
        return os.path.join(self.profiles_dir, name + ".json")

    def list_profiles(self):
        """Return profile names: always 'Default' first, then saved ones."""
        names = [DEFAULT_PROFILE]
        try:
            if os.path.isdir(self.profiles_dir):
                for fname in sorted(os.listdir(self.profiles_dir)):
                    if fname.endswith(".json"):
                        name = _validate_profile_name(fname[:-5])
                        if name and name != DEFAULT_PROFILE \
                                and name not in names:
                            names.append(name)
        except OSError:
            pass
        return names

    def save_profile(self, name):
        """Save the current config as the named profile. Returns bool."""
        name = _validate_profile_name(name)
        if not name:
            self.last_error = "invalid profile name"
            return False
        if name == DEFAULT_PROFILE:
            self.data["profile"] = DEFAULT_PROFILE
            return self.save()
        data = sanitize(self.data)
        data["profile"] = name
        return self._write_json_atomic(self._profile_path(name), data)

    def load_profile(self, name):
        """Load a profile and make it the active config. Returns bool."""
        name = _validate_profile_name(name)
        if not name:
            self.last_error = "invalid profile name"
            return False
        if name == DEFAULT_PROFILE:
            self.load()
            self.data["profile"] = DEFAULT_PROFILE
            return self.save()
        path = self._profile_path(name)
        if not os.path.exists(path):
            self.last_error = "profile not found: %s" % name
            return False
        try:
            with open(path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
        except (ValueError, OSError, UnicodeDecodeError) as exc:
            self.last_error = "profile load failed: %s" % exc
            return False
        self.data = sanitize(raw)
        self.data["profile"] = name
        return self.save()

    def delete_profile(self, name):
        """Delete a saved profile (not 'Default'). Returns bool."""
        name = _validate_profile_name(name)
        if not name or name == DEFAULT_PROFILE:
            self.last_error = "cannot delete the Default profile"
            return False
        path = self._profile_path(name)
        if not os.path.exists(path):
            self.last_error = "profile not found: %s" % name
            return False
        try:
            os.remove(path)
        except OSError as exc:
            self.last_error = "profile delete failed: %s" % exc
            return False
        if self.data.get("profile") == name:
            self.data["profile"] = DEFAULT_PROFILE
            self.save()
        return True

    def rename_profile(self, old_name, new_name):
        """Rename a saved profile (not 'Default'). Returns bool."""
        old_name = _validate_profile_name(old_name)
        new_name = _validate_profile_name(new_name)
        if not old_name or not new_name or old_name == DEFAULT_PROFILE:
            self.last_error = "invalid profile rename"
            return False
        old_path = self._profile_path(old_name)
        new_path = self._profile_path(new_name)
        if not os.path.exists(old_path):
            self.last_error = "profile not found: %s" % old_name
            return False
        if os.path.exists(new_path):
            self.last_error = "a profile named %s already exists" % new_name
            return False
        try:
            os.replace(old_path, new_path)
        except OSError as exc:
            self.last_error = "profile rename failed: %s" % exc
            return False
        if self.data.get("profile") == old_name:
            self.data["profile"] = new_name
            self.save()
        return True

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

    def add_button(self):
        """Add a new ENABLED button with the next free id (1..11).

        The new button is a blank slate: name "Button N", icon "app",
        action none. Returns the new button dict, or None when all 11
        panel buttons already exist. (Does not save; the caller saves.)
        """
        used = {b["id"] for b in self.data["buttons"]
                if isinstance(b, dict) and _is_int(b.get("id"))}
        for bid in range(1, MAX_PANEL_BUTTONS + 1):
            if bid not in used:
                button = default_button(bid)
                button["enabled"] = True
                button["name"] = "Button %d" % bid
                button["icon"] = "app"
                button["action"] = {"type": "none", "path": "",
                                    "keys": [], "text": ""}
                self.data["buttons"].append(button)
                self.data["buttons"].sort(key=lambda b: b["id"])
                return button
        return None

    def delete_button(self, button_id):
        """Remove a button by id (any id 1..11; none is protected).

        Remaining buttons keep their ids (no renumbering). Returns True
        when a button was removed. (Does not save; the caller saves.)
        """
        before = len(self.data["buttons"])
        self.data["buttons"] = [
            b for b in self.data["buttons"] if b.get("id") != button_id]
        return len(self.data["buttons"]) < before

    def reset(self):
        self.data = default_config()
        return self.save()
