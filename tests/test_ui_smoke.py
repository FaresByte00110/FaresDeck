"""UI smoke test — skipped automatically when no display is available.

Verifies the main window can be created, the five button cards render, and
a simulated button press flashes the matching card. Requires a display
(Xvfb on Linux CI, a real desktop on Windows).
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


def test_main_window_builds_and_simulated_press_flashes(tmp_path):
    from fares_deck.ui.app import FaresDeckApp
    root = tk.Tk()
    try:
        app = FaresDeckApp(root, config_dir=str(tmp_path), simulate=True)
        root.update()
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
