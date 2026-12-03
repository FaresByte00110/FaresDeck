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
    assert actions_mod.describe(
        {"type": "open_url", "path": "https://example.com"}
        ).startswith("Open URL:")
    assert actions_mod.describe(
        {"type": "type_text", "text": "hello"}) == "Type text: hello"
    assert actions_mod.describe(
        {"type": "lock_pc"}) == "Lock computer"
    assert actions_mod.describe(
        {"type": "screenshot"}) == "Take screenshot"
    assert actions_mod.describe(
        {"type": "switch_profile"}) == "Switch profile"


def test_open_url_adds_scheme_and_calls_browser(monkeypatch):
    opened = []
    monkeypatch.setattr(actions_mod.webbrowser, "open",
                        lambda url: opened.append(url) or True)
    ok, msg = actions_mod.execute({"type": "open_url",
                                   "path": "example.com"})
    assert ok and opened == ["https://example.com"]
    ok, _msg = actions_mod.execute({"type": "open_url",
                                    "path": "http://example.com/x"})
    assert ok and opened[-1] == "http://example.com/x"


def test_open_url_without_url_fails():
    ok, msg = actions_mod.execute({"type": "open_url", "path": ""})
    assert not ok and "no URL" in msg


def test_lock_pc_calls_win32(monkeypatch):
    calls = []
    monkeypatch.setattr(win32util, "lock_workstation",
                        lambda: calls.append(True) or True)
    ok, msg = actions_mod.execute({"type": "lock_pc"})
    assert ok and calls and "locked" in msg


def test_lock_pc_unavailable_reports_failure(monkeypatch):
    monkeypatch.setattr(win32util, "lock_workstation", lambda: False)
    ok, msg = actions_mod.execute({"type": "lock_pc"})
    assert not ok and "not available" in msg


def test_type_text_calls_win32(monkeypatch):
    typed = []
    monkeypatch.setattr(win32util, "type_text",
                        lambda text: typed.append(text) or True)
    ok, msg = actions_mod.execute({"type": "type_text", "text": "Hello"})
    assert ok and typed == ["Hello"] and "5 characters" in msg


def test_type_text_without_text_fails():
    ok, msg = actions_mod.execute({"type": "type_text", "text": ""})
    assert not ok and "no text" in msg


def test_type_text_unavailable_reports_failure(monkeypatch):
    monkeypatch.setattr(win32util, "type_text", lambda text: False)
    ok, msg = actions_mod.execute({"type": "type_text", "text": "x"})
    assert not ok and "not available" in msg


def test_screenshot_saves_to_pictures(monkeypatch, tmp_path):
    import os
    from PIL import ImageGrab

    class _FakeImage(object):
        def save(self, dest, fmt):
            with open(dest, "wb") as fh:
                fh.write(b"fake png")

    monkeypatch.setattr(ImageGrab, "grab", lambda: _FakeImage())
    # Redirect the destination directly: patching HOME alone does not
    # redirect os.path.expanduser("~") on Windows (it uses USERPROFILE).
    monkeypatch.setattr(
        actions_mod, "_pictures_dir", lambda: str(tmp_path / "Pictures"))
    ok, msg = actions_mod.execute({"type": "screenshot"})
    assert ok
    pictures = tmp_path / "Pictures"
    saved = list(pictures.glob("FaresDeck-*.png"))
    assert len(saved) == 1
    assert str(saved[0]) in msg


def test_screenshot_without_pillow_reports_failure(monkeypatch):
    import builtins
    real_import = builtins.__import__

    def _blocked_import(name, *args, **kwargs):
        if name == "PIL" or name.startswith("PIL."):
            raise ImportError("no PIL")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", _blocked_import)
    ok, msg = actions_mod.execute({"type": "screenshot"})
    assert not ok and "Pillow" in msg


def test_switch_profile_is_not_executed_here():
    ok, msg = actions_mod.execute({"type": "switch_profile"})
    assert not ok and "handled by the app" in msg
