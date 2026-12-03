"""Action execution tests — with the Windows layer mocked.

On Linux the real SendInput path is unavailable, so win32util functions are
monkeypatched to record calls. This verifies dispatch, validation, and
potentiometer event handling; the actual Windows key injection is verified
by the CI smoke test running on a Windows runner.
"""

import fares_deck.actions as actions_mod
from fares_deck import win32util


def test_none_action_is_a_noop():
    ok, msg = actions_mod.execute({"type": "none"})
    assert ok and "no action" in msg


def test_launch_with_missing_path_fails(tmp_path):
    ok, msg = actions_mod.execute(
        {"type": "launch_app", "path": str(tmp_path / "nope.exe")})
    assert not ok and "does not exist" in msg


def test_launch_with_empty_path_fails():
    ok, _msg = actions_mod.execute({"type": "launch_app", "path": ""})
    assert not ok


def test_unknown_action_type_fails():
    ok, _msg = actions_mod.execute({"type": "explode"})
    assert not ok


def test_hotkey_without_keys_fails():
    ok, _msg = actions_mod.execute({"type": "hotkey", "keys": []})
    assert not ok


def test_volume_action_calls_win32(monkeypatch):
    calls = []
    monkeypatch.setattr(win32util, "volume_up",
                        lambda steps=1: calls.append(("up", steps)) or True)
    ok, msg = actions_mod.execute({"type": "volume_up"})
    assert ok and calls == [("up", 1)]


def test_media_action_calls_win32(monkeypatch):
    calls = []
    monkeypatch.setattr(win32util, "media_play_pause",
                        lambda: calls.append("play") or True)
    ok, _msg = actions_mod.execute({"type": "media_play_pause"})
    assert ok and calls == ["play"]


def test_hotkey_dispatch(monkeypatch):
    seen = []
    monkeypatch.setattr(win32util, "send_hotkey",
                        lambda keys: seen.append(list(keys)) or True)
    ok, msg = actions_mod.execute(
        {"type": "hotkey", "keys": ["ctrl", "alt", "t"]})
    assert ok and seen == [["ctrl", "alt", "t"]]
    assert "ctrl+alt+t" in msg


def test_pot_volume_delta(monkeypatch):
    calls = []
    monkeypatch.setattr(win32util, "volume_up",
                        lambda steps=1: calls.append(steps) or True)
    monkeypatch.setattr(win32util, "volume_down",
                        lambda steps=1: calls.append(-steps) or True)
    ok, msg = actions_mod.execute_pot_event(("volume_delta", 3))
    assert ok and calls == [3] and "volume +3" in msg
    ok, msg = actions_mod.execute_pot_event(("volume_delta", -2))
    assert ok and calls == [3, -2]


def test_pot_scroll_delta(monkeypatch):
    calls = []
    monkeypatch.setattr(win32util, "mouse_wheel",
                        lambda n: calls.append(n) or True)
    ok, msg = actions_mod.execute_pot_event(("scroll_delta", 5))
    assert ok and calls == [5]


def test_describe():
    assert actions_mod.describe({"type": "none"}) == "No action"
    assert actions_mod.describe(
        {"type": "hotkey", "keys": ["ctrl", "c"]}) == "Hotkey: ctrl+c"
    assert actions_mod.describe(
        {"type": "launch_app", "path": r"C:\Apps\notepad.exe"}
        ).startswith("Launch app:")
