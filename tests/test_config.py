"""Configuration tests — defaults, v1 migration, save/load, corrupt
recovery, import/export, and profiles."""

import json
import os

from fares_deck import config as config_mod


def test_defaults_have_eleven_buttons(tmp_path):
    cm = config_mod.ConfigManager(config_dir=str(tmp_path))
    cm.load()
    assert len(cm.data["buttons"]) == 11
    assert cm.data["baud"] == 115200
    assert cm.data["pot"]["function"] == "volume"
    assert cm.data["com_port"] == ""
    assert cm.data["profile"] == "Default"
    # Buttons 1-5 enabled with v1 defaults; 6-11 disabled.
    assert [b["enabled"] for b in cm.data["buttons"]] == \
        [True] * 5 + [False] * 6
    assert cm.data["buttons"][5]["name"] == "Button 6"
    assert cm.data["buttons"][10]["icon"] == "app"
    assert cm.data["buttons"][0]["action"]["type"] == "media_play_pause"
    assert cm.data["buttons"][0]["color"] == ""
    assert cm.data["buttons"][0]["long_press_action"] == {
        "type": "none", "path": "", "keys": [], "text": ""}
    assert cm.data["appearance"] == {
        "theme": "dark", "accent": "green", "show_activity": True,
        "show_pot": True, "always_on_top": False, "columns": 5,
        "hide_disabled": True}
    assert cm.data["behavior"] == {
        "sound_on_press": False, "minimize_to_tray": False,
        "close_to_tray": False, "long_press_ms": 600}
    assert cm.data["pot"]["step"] == 1


def test_v1_config_migrates_without_losing_buttons(tmp_path):
    # A version 1 config: five buttons, top-level "theme", no appearance /
    # behavior / color / long-press / step keys.
    v1 = {
        "version": 1, "theme": "light", "com_port": "COM5",
        "baud": 115200, "auto_connect": True, "auto_reconnect": True,
        "startup_with_windows": False,
        "pot": {"function": "scroll", "min": 0, "max": 100,
                "sensitivity": 3, "dead_zone": 2, "invert": False},
        "buttons": [
            {"id": 1, "name": "Custom One", "icon": "play",
             "enabled": True,
             "action": {"type": "hotkey", "path": "",
                        "keys": ["ctrl", "c"]}},
            {"id": 2, "name": "Mute", "icon": "mute", "enabled": True,
             "action": {"type": "volume_mute", "path": "", "keys": []}},
            {"id": 3, "name": "Volume Down", "icon": "vol_down",
             "enabled": True,
             "action": {"type": "volume_down", "path": "", "keys": []}},
            {"id": 4, "name": "Volume Up", "icon": "vol_up",
             "enabled": True,
             "action": {"type": "volume_up", "path": "", "keys": []}},
            {"id": 5, "name": "My App", "icon": "app", "enabled": True,
             "action": {"type": "launch_app",
                        "path": r"C:\Apps\app.exe", "keys": []}},
        ],
    }
    clean = config_mod.sanitize(v1)
    assert clean["version"] == config_mod.CONFIG_VERSION
    # The user's buttons survive unchanged.
    assert len(clean["buttons"]) == 5
    assert clean["buttons"][0]["name"] == "Custom One"
    assert clean["buttons"][0]["action"]["keys"] == ["ctrl", "c"]
    assert clean["buttons"][4]["action"]["path"] == r"C:\Apps\app.exe"
    # New keys are filled with defaults; v1 buttons gain the new fields.
    for button in clean["buttons"]:
        assert button["color"] == ""
        assert button["long_press_action"]["type"] == "none"
        assert button["action"]["text"] == ""
    # Legacy top-level theme is honoured.
    assert clean["appearance"]["theme"] == "light"
    assert clean["appearance"]["accent"] == "green"
    assert clean["behavior"]["long_press_ms"] == 600
    assert clean["pot"]["step"] == 1
    assert clean["profile"] == "Default"


def test_save_load_round_trip(tmp_path):
    cm = config_mod.ConfigManager(config_dir=str(tmp_path))
    cm.load()
    cm.data["buttons"][0]["name"] = "My Button"
    cm.data["pot"]["invert"] = True
    assert cm.save()
    cm2 = config_mod.ConfigManager(config_dir=str(tmp_path))
    cm2.load()
    assert cm2.data["buttons"][0]["name"] == "My Button"
    assert cm2.data["pot"]["invert"] is True


def test_corrupt_config_falls_back_to_backup_then_defaults(tmp_path):
    cm = config_mod.ConfigManager(config_dir=str(tmp_path))
    cm.load()
    cm.data["buttons"][0]["name"] = "Saved Name"
    assert cm.save()
    # Corrupt the main file: the backup (previous good save) is used.
    with open(cm.path, "w", encoding="utf-8") as fh:
        fh.write("{not valid json")
    cm2 = config_mod.ConfigManager(config_dir=str(tmp_path))
    cm2.load()
    assert len(cm2.data["buttons"]) == 11
    # Corrupt both main and backup: defaults, corrupt file preserved.
    with open(cm2.backup_path, "w", encoding="utf-8") as fh:
        fh.write("{also bad")
    cm3 = config_mod.ConfigManager(config_dir=str(tmp_path))
    cm3.load()
    assert cm3.data["buttons"][0]["name"] == "Play / Pause"
    assert os.path.exists(cm3.corrupt_path)


def test_sanitize_rejects_bad_values(tmp_path):
    raw = {
        "baud": 999999, "theme": "pink",
        "pot": {"function": "teleport", "min": 100, "max": 0,
                "sensitivity": 99, "dead_zone": -5, "invert": "yes"},
        "buttons": [
            {"id": 1, "name": "", "action": {"type": "explode"}},
            {"id": 1, "name": "dup"},
            {"id": 99, "name": "too big"},
            "not a dict",
        ],
    }
    clean = config_mod.sanitize(raw)
    assert clean["baud"] == 115200
    assert clean["appearance"]["theme"] == "dark"
    assert clean["pot"]["function"] == "volume"
    assert clean["pot"]["min"] == 0 and clean["pot"]["max"] == 100
    assert clean["pot"]["sensitivity"] == 10
    assert clean["pot"]["dead_zone"] == 2
    assert clean["pot"]["invert"] is True
    assert len(clean["buttons"]) == 1
    assert clean["buttons"][0]["action"]["type"] == "none"


def test_sanitize_clamps_v2_values():
    clean = config_mod.sanitize({
        "appearance": {"theme": "sepia", "accent": "pink", "columns": 99},
        "behavior": {"long_press_ms": 50},
        "pot": {"step": 99},
    })
    assert clean["appearance"]["theme"] == "dark"
    assert clean["appearance"]["accent"] == "green"
    assert clean["appearance"]["columns"] == 6
    assert clean["behavior"]["long_press_ms"] == 200
    assert clean["pot"]["step"] == 20

    clean = config_mod.sanitize({
        "appearance": {"accent": "#FF8800", "columns": 1},
        "behavior": {"long_press_ms": 99999},
        "pot": {"step": 0},
    })
    # A custom #RRGGBB accent is accepted (lowercased).
    assert clean["appearance"]["accent"] == "#ff8800"
    assert clean["appearance"]["columns"] == 3
    assert clean["behavior"]["long_press_ms"] == 3000
    assert clean["pot"]["step"] == 1

    clean = config_mod.sanitize({
        "buttons": [{"id": 1, "name": "X", "color": "not-a-color",
                     "action": {"type": "none", "text": "y" * 600}}],
    })
    assert clean["buttons"][0]["color"] == ""
    # Action text is capped at 512 characters.
    assert len(clean["buttons"][0]["action"]["text"]) == 512


def test_import_export_round_trip(tmp_path):
    cm = config_mod.ConfigManager(config_dir=str(tmp_path))
    cm.load()
    cm.data["buttons"][2]["name"] = "Exported"
    assert cm.save()
    export_path = str(tmp_path / "export.json")
    assert cm.export_to(export_path)
    cm2 = config_mod.ConfigManager(config_dir=str(tmp_path / "other"))
    assert cm2.import_from(export_path)
    assert cm2.data["buttons"][2]["name"] == "Exported"
    assert cm2.import_from(str(tmp_path / "missing.json")) is False


def test_set_button_adds_and_updates(tmp_path):
    cm = config_mod.ConfigManager(config_dir=str(tmp_path))
    cm.load()
    assert cm.set_button(1, {"id": 1, "name": "Renamed", "icon": "play",
                             "enabled": True,
                             "action": {"type": "media_next",
                                        "path": "", "keys": []}})
    assert cm.get_button(1)["name"] == "Renamed"
    assert cm.set_button(7, {"id": 7, "name": "Extra", "icon": "app",
                             "enabled": True,
                             "action": {"type": "none", "path": "",
                                        "keys": []}})
    assert cm.get_button(7)["name"] == "Extra"
    assert cm.set_button(1, {"id": 0, "name": "bad"}) is False


def test_missing_file_loads_defaults(tmp_path):
    cm = config_mod.ConfigManager(config_dir=str(tmp_path / "nope"))
    data = cm.load()
    assert data["version"] == config_mod.CONFIG_VERSION


def test_profiles_save_list_load_delete(tmp_path):
    cm = config_mod.ConfigManager(config_dir=str(tmp_path))
    cm.load()
    assert cm.list_profiles() == ["Default"]
    cm.data["buttons"][0]["name"] = "Gaming"
    assert cm.save_profile("Gaming")
    assert cm.list_profiles() == ["Default", "Gaming"]
    # Changing the active config, then loading the profile, restores it.
    cm.data["buttons"][0]["name"] = "Something else"
    assert cm.load_profile("Gaming")
    assert cm.data["buttons"][0]["name"] == "Gaming"
    assert cm.data["profile"] == "Gaming"
    # Loading a missing profile fails without touching the active config.
    assert cm.load_profile("Nope") is False
    assert cm.data["profile"] == "Gaming"
    # Default cannot be deleted; a saved profile can.
    assert cm.delete_profile("Default") is False
    assert cm.delete_profile("Gaming") is True
    assert cm.list_profiles() == ["Default"]
    assert cm.data["profile"] == "Default"
    assert cm.delete_profile("Gaming") is False


def test_profiles_rename(tmp_path):
    cm = config_mod.ConfigManager(config_dir=str(tmp_path))
    cm.load()
    assert cm.save_profile("Work")
    assert cm.save_profile("Home")
    assert cm.rename_profile("Work", "Office") is True
    assert cm.list_profiles() == ["Default", "Home", "Office"]
    # Cannot rename Default, cannot rename onto an existing name.
    assert cm.rename_profile("Default", "X") is False
    assert cm.rename_profile("Home", "Office") is False
    assert cm.rename_profile("Missing", "X") is False
    # Invalid names are rejected.
    assert cm.save_profile("") is False
    assert cm.save_profile("...") is False


def test_add_button_uses_next_free_id_and_is_enabled(tmp_path):
    cm = config_mod.ConfigManager(config_dir=str(tmp_path))
    cm.load()
    # Default config already has all 11: nothing to add.
    assert cm.add_button() is None
    assert cm.delete_button(3) is True
    assert cm.delete_button(3) is False  # already gone
    assert len(cm.data["buttons"]) == 10
    added = cm.add_button()
    assert added is not None
    assert added["id"] == 3  # smallest free id is reused
    assert added["enabled"] is True
    assert added["name"] == "Button 3"
    assert added["icon"] == "app"
    assert added["action"]["type"] == "none"
    assert len(cm.data["buttons"]) == 11
    assert cm.add_button() is None  # full again


def test_delete_button_keeps_other_ids(tmp_path):
    cm = config_mod.ConfigManager(config_dir=str(tmp_path))
    cm.load()
    assert cm.delete_button(1) is True
    assert cm.delete_button(11) is True
    assert [b["id"] for b in cm.data["buttons"]] == \
        [2, 3, 4, 5, 6, 7, 8, 9, 10]
    assert cm.delete_button(99) is False
    # Deleting does not renumber: button 2 is still button 2.
    assert cm.get_button(2)["name"] == "Mute"


def test_profile_files_are_sanitized_on_load(tmp_path):
    cm = config_mod.ConfigManager(config_dir=str(tmp_path))
    cm.load()
    assert cm.save_profile("Odd")
    # Corrupt the profile file by hand: garbage values + a v1-style body.
    path = os.path.join(str(tmp_path), "profiles", "Odd.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"appearance": {"columns": 99},
                   "buttons": [{"id": 1, "name": "Kept"}]}, fh)
    assert cm.load_profile("Odd")
    assert cm.data["appearance"]["columns"] == 6
    assert cm.data["buttons"][0]["name"] == "Kept"
    assert len(cm.data["buttons"]) == 1
    assert cm.data["profile"] == "Odd"
