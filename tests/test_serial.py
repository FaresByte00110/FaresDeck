"""Serial integration tests — SerialManager against the virtual Arduino.

These tests exercise the full path: handshake, button press/release,
potentiometer updates, malformed-line counting, and disconnect/reconnect.
No hardware is involved; the FakeArduino speaks the same protocol as the
real firmware. They are labelled SIMULATED in the test results doc.
"""

import time

import pytest

from fares_deck.serial_comm import SerialManager
from fares_deck.simulator import FakeArduino


def _wait_until(predicate, timeout=5.0, interval=0.05):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return predicate()


@pytest.fixture()
def connected_pair():
    events = []
    statuses = []
    sim = FakeArduino()
    sim.start()
    mgr = SerialManager(on_event=events.append,
                        on_status=lambda s, d: statuses.append((s, d)))
    mgr.connect(port=sim.url, auto_reconnect=False)
    assert _wait_until(lambda: mgr.connected), statuses
    yield sim, mgr, events, statuses
    mgr.disconnect()
    sim.stop()


def test_handshake_identifies_device(connected_pair):
    _sim, mgr, _events, statuses = connected_pair
    assert mgr.device_info["id"] == "FARES-DECK"
    assert mgr.device_info["buttons"] == 11
    assert mgr.port.startswith("socket://")
    assert any(s == "connected" for s, _ in statuses)


def test_button_press_and_release_events(connected_pair):
    sim, _mgr, events, _statuses = connected_pair
    events.clear()
    sim.tap(3)
    assert _wait_until(
        lambda: ("btn", 3, 1) in [(e["t"], e.get("n"), e.get("s"))
                                  for e in events])
    assert _wait_until(
        lambda: ("btn", 3, 0) in [(e["t"], e.get("n"), e.get("s"))
                                  for e in events])


def test_potentiometer_events(connected_pair):
    sim, _mgr, events, _statuses = connected_pair
    events.clear()
    sim.set_pot(900)
    assert _wait_until(
        lambda: any(e["t"] == "pot" and e["v"] == 900 for e in events))


def test_malformed_lines_are_counted_not_crashing(connected_pair):
    sim, mgr, _events, _statuses = connected_pair
    before = mgr.malformed_count
    sim.send_malformed("garbage{{{")
    sim.send_malformed('{"t":"btn","n":99,"s":1}')
    assert _wait_until(lambda: mgr.malformed_count >= before + 2)
    assert mgr.connected  # still connected after bad lines
    # A good message still flows afterwards.
    sim.tap(1)
    assert _wait_until(lambda: any(
        e["t"] == "btn" and e.get("n") == 1 for e in _events))


def test_heartbeat_keeps_link_alive(connected_pair):
    _sim, mgr, _events, _statuses = connected_pair
    time.sleep(3.0)
    assert mgr.connected
    assert mgr.messages_received >= 1  # at least one heartbeat arrived


def test_ping_pong_round_trip(connected_pair):
    sim, mgr, _events, _statuses = connected_pair
    sim.received.clear()
    assert mgr.ping()
    assert _wait_until(
        lambda: any(m["t"] == "ping" for m in sim.received))


def test_disconnect_and_reconnect(connected_pair):
    sim, mgr, _events, _statuses = connected_pair
    mgr.disconnect()
    assert not mgr.connected
    mgr.connect(port=sim.url, auto_reconnect=False)
    assert _wait_until(lambda: mgr.connected)
    assert mgr.device_info["id"] == "FARES-DECK"


def test_hello_is_repeated_until_acknowledged():
    """Regression test (Windows 7 32-bit): pyserial's socket:// open()
    drains the input buffer, which can discard the simulator's first
    hello on a slow machine. The simulator must repeat hello until the
    app acknowledges it with ok. Here we throw the first hello away,
    exactly like that drain does, and expect another one to follow."""
    import socket as _socket

    sim = FakeArduino()
    sim.start()
    try:
        raw = _socket.create_connection(("127.0.0.1", sim.port), timeout=5)
        raw.settimeout(5)
        first = raw.recv(4096)
        assert b'"hello"' in first
        # The next chunks may first carry the pot message that the
        # simulator sends right after hello at connect time (TCP does
        # not preserve message boundaries), so keep reading until a
        # repeated hello arrives. The simulator repeats it every 0.5 s
        # until it is acknowledged.
        deadline = time.time() + 5
        seen_again = False
        while time.time() < deadline:
            try:
                chunk = raw.recv(4096)
            except _socket.timeout:
                break
            if b'"hello"' in chunk:
                seen_again = True
                break
        assert seen_again, "no repeated hello arrived"
        raw.close()
    finally:
        sim.stop()


def test_connect_to_dead_port_fails_cleanly():
    statuses = []
    mgr = SerialManager(on_status=lambda s, d: statuses.append((s, d)))
    mgr.connect(port="socket://127.0.0.1:1", auto_reconnect=False)
    time.sleep(1.0)
    assert not mgr.connected
    mgr.disconnect()
