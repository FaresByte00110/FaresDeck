"""Fares Deck entry point.

Usage:
    python -m fares_deck                 launch the application
    python -m fares_deck --simulate      launch with a virtual Arduino
    python -m fares_deck --self-test     headless checks, exit 0/1
    python -m fares_deck --config-dir DIR
                                         use a custom config directory

--self-test is used by CI to verify a built .exe actually works: it exercises
the protocol, configuration, potentiometer processing, the serial manager
against the virtual Arduino, and (on Windows) the action layer. It prints
one PASS/FAIL line per check and exits non-zero on any failure.
"""

import argparse
import sys
import time

from . import __version__


def _check(name, fn):
    try:
        fn()
    except Exception as exc:  # noqa: BLE001 - self-test reports, not raises
        print("FAIL %s: %s" % (name, exc))
        return False
    print("PASS %s" % name)
    return True


def self_test():
    """Run headless checks. Returns True when all pass."""
    from . import actions, config as config_mod, protocol, pot as pot_mod
    from .serial_comm import SerialManager
    from .simulator import FakeArduino

    ok = True

    def t_protocol():
        msg = protocol.decode_line(
            '{"t":"btn","n":3,"s":1}', button_count=5)
        assert msg == {"t": "btn", "n": 3, "s": 1}
        assert protocol.decode_line('{"t":"btn","n":9,"s":1}',
                                    button_count=5) is None
        assert protocol.decode_line('not json') is None
        assert protocol.decode_line('{"t":"pot","v":1024}') is None
        assert protocol.decode_line('{"t":"pot","v":512}') == {
            "t": "pot", "v": 512}

    def t_config(tmpdir):
        import os
        cm = config_mod.ConfigManager(config_dir=tmpdir)
        cm.load()
        assert len(cm.data["buttons"]) == 11
        assert cm.save()
        cm2 = config_mod.ConfigManager(config_dir=tmpdir)
        cm2.load()
        assert cm2.data["buttons"][0]["name"] == cm.data["buttons"][0]["name"]
        # corrupt file -> defaults, corrupt preserved
        with open(cm.path, "w", encoding="utf-8") as fh:
            fh.write("{not json")
        cm3 = config_mod.ConfigManager(config_dir=tmpdir)
        cm3.load()
        assert len(cm3.data["buttons"]) == 11
        assert os.path.exists(cm3.corrupt_path) or os.path.exists(
            cm3.backup_path)

    def t_pot():
        proc = pot_mod.PotentiometerProcessor({
            "function": "volume", "min": 0, "max": 100,
            "sensitivity": 10, "dead_zone": 2, "invert": False})
        assert proc.process(512) == []
        events = proc.process(1023)
        assert events and events[0][0] == "volume_delta" and events[0][1] > 0
        # dead zone: tiny movement produces nothing
        proc2 = pot_mod.PotentiometerProcessor({
            "function": "custom", "min": 0, "max": 100,
            "sensitivity": 10, "dead_zone": 5, "invert": False})
        proc2.process(500)
        assert proc2.process(502) == []

    def t_serial_simulator():
        events = []
        statuses = []
        sim = FakeArduino()
        port = sim.start()
        mgr = SerialManager(on_event=events.append,
                            on_status=lambda s, d: statuses.append((s, d)))
        try:
            mgr.connect(port=sim.url, auto_reconnect=False)
            deadline = time.time() + 5
            while not mgr.connected and time.time() < deadline:
                time.sleep(0.05)
            assert mgr.connected, "did not connect to simulator: %s" % statuses
            assert mgr.device_info["id"] == "FARES-DECK"
            sim.tap(2)
            sim.set_pot(900)
            deadline = time.time() + 3
            while len(events) < 3 and time.time() < deadline:
                time.sleep(0.05)
            kinds = [(e["t"], e.get("n"), e.get("s")) for e in events]
            assert ("btn", 2, 1) in kinds, kinds
            assert ("btn", 2, 0) in kinds, kinds
            assert any(e["t"] == "pot" and e["v"] == 900 for e in events), kinds
            assert mgr.malformed_count == 0
            sim.send_malformed("garbage{{{")
            time.sleep(0.3)
            assert mgr.malformed_count >= 1
        finally:
            mgr.disconnect()
            sim.stop()

    def t_actions():
        ok_, _msg = actions.execute({"type": "none"})
        assert ok_
        ok_, _msg = actions.execute({"type": "launch_app", "path": ""})
        assert not ok_
        ok_, _msg = actions.execute({"type": "hotkey", "keys": []})
        assert not ok_

    import tempfile
    ok &= _check("protocol", t_protocol)
    with tempfile.TemporaryDirectory() as tmpdir:
        ok &= _check("config", lambda: t_config(tmpdir))
    ok &= _check("potentiometer", t_pot)
    ok &= _check("serial+simulator", t_serial_simulator)
    ok &= _check("actions", t_actions)
    return ok


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="fares-deck",
        description="Fares Deck %s — Arduino macro control panel"
                    % __version__)
    parser.add_argument("--self-test", action="store_true",
                        help="run headless checks and exit")
    parser.add_argument("--simulate", action="store_true",
                        help="run with a virtual Arduino (demo mode)")
    parser.add_argument("--config-dir", default=None,
                        help="use a custom configuration directory")
    args = parser.parse_args(argv)

    if args.self_test:
        ok = self_test()
        print("SELF-TEST %s" % ("OK" if ok else "FAILED"))
        sys.exit(0 if ok else 1)

    from .ui.app import run_app
    run_app(config_dir=args.config_dir, simulate=args.simulate)


if __name__ == "__main__":
    main()
