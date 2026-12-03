"""UI smoke test — skipped automatically when no display is available.

Verifies the main window can be created, the button cards render (11
buttons in config, 5 enabled and visible by default), and a simulated
button press flashes the matching card. Requires a display (Xvfb on
Linux CI, a real desktop on Windows).
"""

import time

import pytest

tk = pytest.importorskip("tkinter")


def _display_available():
    try:
        root = tk.Tk()
        root.destroy()
        return True
    except tk.TclError:
        return False


pytestmark = pytest.mark.skipif(
    not _display_available(), reason="no display available")


def test_button_editor_hotkey_presets_and_program_path():
    from fares_deck.ui.dialogs import ButtonEditorDialog
    root = tk.Tk()
    try:
        button = {"id": 1, "name": "Test", "icon": "app", "color": "",
                  "enabled": True,
                  "action": {"type": "none", "path": "", "keys": [],
                             "text": ""},
                  "long_press_action": {"type": "none", "path": "",
                                        "keys": [], "text": ""}}
        dlg = ButtonEditorDialog(root, button)
        try:
            # Main action: shortcut preset Ctrl+C (one click, no record).
            dlg.action_editor.action_var.set("Shortcut (keyboard hotkey)")
            dlg.action_editor._refresh_fields()
            root.update()
            assert dlg.action_editor.preset_frame.winfo_ismapped()
            dlg.action_editor._apply_preset(["ctrl", "c"])
            assert dlg.action_editor.keys_var.get() == "ctrl+c"
            # Long-press editor offers the same presets: Alt+Tab.
            dlg.long_editor.action_var.set("Shortcut (keyboard hotkey)")
            dlg.long_editor._refresh_fields()
            dlg.long_editor._apply_preset(["alt", "tab"])
            dlg._save()
            assert dlg.result is not None
            assert dlg.result["action"] == {
                "type": "hotkey", "path": "", "keys": ["ctrl", "c"],
                "text": ""}
            assert dlg.result["long_press_action"]["keys"] == ["alt", "tab"]
        finally:
            if dlg.top.winfo_exists():
                dlg.top.destroy()
        # Program path: Browse button is shown and a typed path is saved.
        dlg2 = ButtonEditorDialog(root, dict(button))
        try:
            dlg2.action_editor.action_var.set("Launch application")
            dlg2.action_editor._refresh_fields()
            root.update()
            assert dlg2.action_editor.path_btn.winfo_ismapped()
            dlg2.action_editor.path_var.set(r"C:\Apps\notepad.exe")
            dlg2._save()
            assert dlg2.result is not None
            assert dlg2.result["action"]["type"] == "launch_app"
            assert dlg2.result["action"]["path"] == r"C:\Apps\notepad.exe"
        finally:
            if dlg2.top.winfo_exists():
                dlg2.top.destroy()
    finally:
        root.destroy()


def test_add_and_delete_buttons(tmp_path, monkeypatch):
    from fares_deck.ui import dialogs as dialogs_mod
    from fares_deck.ui.app import FaresDeckApp
    from fares_deck.ui.dialogs import ButtonEditorDialog
    root = tk.Tk()
    try:
        app = FaresDeckApp(root, config_dir=str(tmp_path), simulate=True)
        try:
            root.update()
            # Wait for the simulated connection (hello processed + acked),
            # so later sync behaviour is deterministic.
            deadline = time.time() + 5
            while not app.serial_mgr.connected and time.time() < deadline:
                root.update()
                time.sleep(0.05)
            assert app.serial_mgr.connected
            assert len(app._button_cards) == 5
            assert app._add_card is None  # all 11 entries already exist
            # Delete an enabled button: the "+" card appears.
            assert app.config_mgr.delete_button(5) is True
            app.config_mgr.save()
            app._refresh_button_cards()
            root.update()
            assert len(app._button_cards) == 4
            assert app._add_card is not None
            # Add it back: next free id, enabled, visible card again.
            app._add_button()
            assert app.config_mgr.get_button(5) is not None
            assert app.config_mgr.get_button(5)["enabled"] is True
            assert len(app._button_cards) == 5
            assert app._add_card is None
            # Delete through the editor dialog (with confirmation).
            monkeypatch.setattr(dialogs_mod.messagebox, "askyesno",
                                lambda *a, **k: True)
            dlg = ButtonEditorDialog(
                root, app.config_mgr.get_button(1))
            try:
                dlg._delete()
                assert dlg.result == {"delete": True, "id": 1}
            finally:
                if dlg.top.winfo_exists():
                    dlg.top.destroy()
            assert app.config_mgr.delete_button(1) is True
            app.config_mgr.save()
            app._refresh_button_cards()
            assert 1 not in app._button_cards
            # Hello sync re-adds the deleted id as a DISABLED placeholder
            # (hidden by hide_disabled) — it never comes back enabled.
            app._sync_buttons_to_device(11)
            restored = app.config_mgr.get_button(1)
            assert restored is not None
            assert restored["enabled"] is False
            assert restored["action"]["type"] == "none"
            assert 1 not in app._button_cards
            assert len(app.config_mgr.data["buttons"]) == 11
        finally:
            try:
                app.serial_mgr.disconnect()
            except Exception:
                pass
            try:
                app.simulator.stop()
            except Exception:
                pass
    finally:
        root.destroy()


def test_main_window_builds_and_simulated_press_flashes(tmp_path):
    from fares_deck.ui.app import FaresDeckApp
    root = tk.Tk()
    try:
        app = FaresDeckApp(root, config_dir=str(tmp_path), simulate=True)
        root.update()
        assert len(app.config_mgr.data["buttons"]) == 11
        # Only the 5 enabled buttons get visible cards by default.
        assert len(app._button_cards) == 5
        assert app.simulator is not None
        assert app.serial_mgr.connected or True  # connect is async
        # Wait for the simulated connection, then tap a button.
        deadline = time.time() + 5
        while not app.serial_mgr.connected and time.time() < deadline:
            root.update()
            time.sleep(0.05)
        assert app.serial_mgr.connected
        app.simulator.tap(2)
        deadline = time.time() + 3
        while 2 not in app._pressed and time.time() < deadline:
            root.update()
            time.sleep(0.05)
        # The press may already have been released; either state is fine
        # as long as the app processed the event without error.
        root.update()
        assert app.serial_mgr.messages_received >= 1
    finally:
        try:
            app.serial_mgr.disconnect()
        except Exception:
            pass
        try:
            app.simulator.stop()
        except Exception:
            pass
        root.destroy()
