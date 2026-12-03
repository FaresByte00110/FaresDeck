"""Configuration tests — defaults, save/load, corrupt recovery, import/export."""

import json
import os

from fares_deck import config as config_mod


def test_defaults_have_five_buttons(tmp_path):
    cm = config_mod.ConfigManager(config_dir=str(tmp_path))
    cm.load()
    assert len(cm.data["buttons"]) == 5
    assert cm.data["baud"] == 115200
    assert cm.data["pot"]["function"] == "volume"
    assert cm.data["com_port"] == ""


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
    assert len(cm2.data["buttons"]) == 5
    # Corrupt both main and backup: defaults, corrupt file preserved.
    with open(cm2.backup_path, "w", encoding="utf-8") as fh:
        fh.write("{also bad")
    cm3 = config_mod.ConfigManager(config_dir=str(tmp_path))
    cm3.load()
    assert cm3.data["buttons"][0]["name"] == "Play / Pause"
    assert os.path.exists(cm3.corrupt_path)


def test_sanitize_rejects_bad_values(tmp_path):
    cm = config_mod.ConfigManager(config_dir=str(tmp_path))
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
    assert clean["theme"] == "dark"
    assert clean["pot"]["function"] == "volume"
    assert clean["pot"]["min"] == 0 and clean["pot"]["max"] == 100
    assert clean["pot"]["sensitivity"] == 10
    assert clean["pot"]["dead_zone"] == 2
    assert clean["pot"]["invert"] is True
    assert len(clean["buttons"]) == 1
    assert clean["buttons"][0]["action"]["type"] == "none"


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
