"""Virtual Arduino (simulator) for Fares Deck.

A fake Arduino Nano that speaks the exact same JSON Lines protocol as the
real firmware, served over a TCP socket so the desktop app can connect to it
with pyserial's "socket://localhost:PORT" URL — no hardware, no virtual COM
port driver needed.

Uses:
- Automated tests (tests/test_serial.py) — press/release/pot sequences are
  scripted and the app's reactions are asserted.
- Demo mode — `python -m fares_deck --simulate` starts the simulator and
  opens the UI connected to it, so the full app can be explored without an
  Arduino.
- CI smoke test of the built .exe (no hardware on the runner).

The simulator is deliberately simple: one client at a time, line-buffered,
thread-safe. It sends the hello handshake on connect, answers ping with
pong, emits a heartbeat every 2 seconds, and debounces its scripted button
events the same way the firmware does (press and release are separate
events; a press shorter than the debounce window is still reported once).

Python 3.8 compatible.
"""

import socket
import threading
import time

from . import protocol

DEFAULT_HOST = "127.0.0.1"


class FakeArduino(object):
    """A virtual Fares Deck Arduino served on a TCP socket."""

    def __init__(self, host=DEFAULT_HOST, port=0, buttons=11,
                 pot_value=512):
        self.host = host
        self.port = port          # 0 = pick a free port (see .port after start)
        self.buttons = buttons
        self._pot = pot_value
        self._server = None
        self._client = None
        self._thread = None
        self._hb_thread = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._acked = False       # set when the app acknowledges hello
        self._button_state = {n: 0 for n in range(1, buttons + 1)}
        self.received = []        # messages received from the app (for tests)

    # -- lifecycle -------------------------------------------------------

    def start(self):
        """Start listening. Returns the actual port number."""
        self._server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._server.bind((self.host, self.port))
        self._server.listen(1)
        self._server.settimeout(0.5)
        self.port = self._server.getsockname()[1]
        self._stop.clear()
        self._thread = threading.Thread(target=self._accept_loop,
                                        name="fake-arduino",
                                        daemon=True)
        self._thread.start()
        return self.port

    def stop(self):
        self._stop.set()
        try:
            if self._client is not None:
                self._client.close()
        except OSError:
            pass
        try:
            if self._server is not None:
                self._server.close()
        except OSError:
            pass
        for t in (self._thread, self._hb_thread):
            if t is not None and t.is_alive():
                t.join(timeout=2.0)

    @property
    def url(self):
        """pyserial URL the app connects to, e.g. socket://127.0.0.1:54321."""
        return "socket://%s:%d" % (self.host, self.port)

    # -- scripting API (tests / demo) ------------------------------------

    def press(self, number):
        """Simulate a physical button press (and hold until release())."""
        if number < 1 or number > self.buttons:
            raise ValueError("button out of range: %r" % number)
        self._button_state[number] = 1
        self._send(protocol.make_btn(number, True))

    def release(self, number):
        if number < 1 or number > self.buttons:
            raise ValueError("button out of range: %r" % number)
        self._button_state[number] = 0
        self._send(protocol.make_btn(number, False))

    def tap(self, number, hold=0.05):
        """Press and release a button (blocking, for scripted tests)."""
        self.press(number)
        time.sleep(hold)
        self.release(number)

    def set_pot(self, value):
        """Simulate moving the potentiometer (0..1023)."""
        self._pot = max(0, min(1023, int(value)))
        self._send(protocol.make_pot(self._pot))

    def sweep_pot(self, start, end, steps=10, delay=0.02):
        """Simulate a smooth potentiometer sweep."""
        for i in range(steps + 1):
            value = start + (end - start) * i // steps
            self.set_pot(value)
            time.sleep(delay)

    def send_malformed(self, text):
        """Send a deliberately malformed line (tests validation)."""
        with self._lock:
            if self._client is not None:
                try:
                    self._client.sendall(text.encode("utf-8") + b"\n")
                except OSError:
                    pass

    # -- internals ---------------------------------------------------------

    def _send(self, message):
        with self._lock:
            if self._client is None:
                return False
            try:
                self._client.sendall(
                    (protocol.encode(message) + "\n").encode("utf-8"))
                return True
            except OSError:
                return False

    def _accept_loop(self):
        while not self._stop.is_set():
            try:
                client, _addr = self._server.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            with self._lock:
                self._client = client
            try:
                self._handle_client(client)
            finally:
                with self._lock:
                    if self._client is client:
                        self._client = None
                try:
                    client.close()
                except OSError:
                    pass

    def _handle_client(self, client):
        client.settimeout(0.2)
        self._acked = False
        self._send(protocol.make_hello(buttons=self.buttons))
        self._send(protocol.make_pot(self._pot))
        self._hb_thread = threading.Thread(target=self._heartbeat_loop,
                                           name="fake-arduino-hb",
                                           daemon=True)
        self._hb_thread.start()
        buffer = b""
        # Repeat hello until the app acknowledges it. pyserial's
        # socket:// open() drains the input buffer, so the very first
        # hello can be lost: on a slow machine (seen on Windows 7 32-bit)
        # the simulator sends hello before the client finishes opening,
        # and the drain discards it. Without a repeat, the handshake then
        # times out even though both sides are alive. Re-sending every
        # 0.5 s (for up to 10 s) makes the handshake race-proof; the app
        # answers the first hello it sees with {"t":"ok"}.
        last_hello = time.time()
        hello_deadline = last_hello + 10.0
        while not self._stop.is_set():
            if not self._acked and time.time() < hello_deadline:
                if time.time() - last_hello >= 0.5:
                    self._send(protocol.make_hello(buttons=self.buttons))
                    last_hello = time.time()
            try:
                chunk = client.recv(256)
            except socket.timeout:
                continue
            except OSError:
                break
            if not chunk:
                break
            buffer += chunk
            while b"\n" in buffer:
                line, buffer = buffer.split(b"\n", 1)
                msg = protocol.decode_line(line)
                if msg is not None:
                    self.received.append(msg)
                    if msg["t"] == "ping":
                        self._send(protocol.make_pong())
                    elif msg["t"] == "ok":
                        self._acked = True

    def _heartbeat_loop(self):
        while not self._stop.is_set():
            time.sleep(2.0)
            if self._stop.is_set():
                break
            if not self._send(protocol.make_hb()):
                break
