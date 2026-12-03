"""Serial communication manager for Fares Deck.

Responsibilities:
- Find the Arduino: auto-detect by scanning serial ports and performing the
  hello/ping handshake, or connect to a configured COM port.
- Run a background reader thread that parses JSON Lines (protocol.py) and
  dispatches validated messages to callbacks. Malformed lines are counted
  and ignored — they never crash the app.
- Track connection state and heartbeat; detect a dead link (no message for
  > 5 s after the handshake) and a dropped USB connection.
- Auto-reconnect when the cable is unplugged and plugged back in.
- Support "socket://" URLs (pyserial) so the built-in simulator can act as
  a virtual Arduino for testing and demo mode.

Threading model: one reader thread owns the serial port. Callbacks are
invoked on that thread; the UI must marshal them to its own thread (the
Tkinter UI does this with a queue + after() polling).

Python 3.8 compatible. Requires pyserial.
"""

import queue
import threading
import time

import serial
import serial.tools.list_ports

from . import protocol

DEFAULT_BAUD = 115200
HANDSHAKE_TIMEOUT = 3.0       # seconds to wait for hello after opening
HEARTBEAT_TIMEOUT = 5.0       # seconds without any message -> link dead
PING_INTERVAL = 2.0           # seconds between liveness pings
RECONNECT_INTERVAL = 2.0      # seconds between auto-reconnect attempts


class SerialManager(object):
    """Owns one serial connection to a Fares Deck Arduino."""

    def __init__(self, on_event=None, on_status=None):
        # on_event(message_dict)  — validated protocol message
        # on_status(state, detail) — state in
        #   "connecting", "connected", "disconnected", "error", "reconnecting"
        self.on_event = on_event or (lambda msg: None)
        self.on_status = on_status or (lambda state, detail: None)
        self._serial = None
        self._thread = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self.port = None
        self.baud = DEFAULT_BAUD
        self.connected = False
        self.device_info = None       # hello message dict
        self.button_count = protocol.DEFAULT_BUTTON_COUNT
        self.malformed_count = 0
        self.messages_received = 0
        self.last_message_at = 0.0
        self._rx_buffer = b""
        self._last_ping_at = 0.0
        self._wanted_port = ""        # "" = auto-detect
        self._auto_reconnect = True

    # -- public API ------------------------------------------------------

    def connect(self, port="", baud=DEFAULT_BAUD, auto_reconnect=True):
        """Start (or restart) the connection. port "" means auto-detect.

        Returns immediately; the reader thread performs the handshake and
        reports the result through on_status. Safe to call repeatedly.
        """
        self.disconnect()
        self._wanted_port = port or ""
        self.baud = baud
        self._auto_reconnect = auto_reconnect
        self._stop.clear()
        self._thread = threading.Thread(target=self._run_loop,
                                        name="fares-deck-serial",
                                        daemon=True)
        self._thread.start()

    def disconnect(self):
        """Stop the reader thread and close the port (if open)."""
        self._stop.set()
        thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=2.0)
        self._thread = None
        self._close_serial()
        if self.connected:
            self.connected = False
            self._set_status("disconnected", "disconnected by user")

    def send(self, message):
        """Send one protocol message dict. Returns True when written."""
        if not self.connected or self._serial is None:
            return False
        try:
            with self._lock:
                self._serial.write(
                    (protocol.encode(message) + "\n").encode("utf-8"))
            return True
        except (serial.SerialException, OSError):
            return False

    def ping(self):
        return self.send(protocol.make_ping())

    # -- port discovery --------------------------------------------------

    @staticmethod
    def list_ports():
        """Return a list of (device, description) for available serial ports."""
        try:
            return [(p.device, p.description or "")
                    for p in serial.tools.list_ports.comports()]
        except Exception:
            return []

    def _candidate_ports(self):
        if self._wanted_port:
            return [self._wanted_port]
        ports = self.list_ports()
        return [device for device, _desc in ports]

    # -- connection loop -------------------------------------------------

    def _run_loop(self):
        while not self._stop.is_set():
            port = self._try_connect_once()
            if port is None:
                if not self._auto_reconnect or self._stop.is_set():
                    break
                self._set_status("reconnecting",
                                 "waiting for Arduino...")
                self._sleep(RECONNECT_INTERVAL)
                continue
            self._read_loop(port)
            if not self._auto_reconnect or self._stop.is_set():
                break
            self._set_status("reconnecting", "Arduino disconnected")
            self._sleep(RECONNECT_INTERVAL)
        self._close_serial()

    def _try_connect_once(self):
        """Try each candidate port; return the port name on handshake success."""
        for port in self._candidate_ports():
            if self._stop.is_set():
                return None
            self._set_status("connecting", "trying %s..." % port)
            ser = self._open_and_handshake(port)
            if ser is not None:
                self._serial = ser
                self.port = port
                return port
        return None

    def _open_and_handshake(self, port):
        try:
            ser = serial.serial_for_url(port, baudrate=self.baud,
                                        timeout=0.2, write_timeout=1.0)
        except (serial.SerialException, OSError, ValueError):
            return None
        # NOTE: do not flush the input buffer here. The Arduino sends its
        # hello message immediately after the port opens (and again after
        # its reset-on-open reboot); flushing would discard the very
        # message the handshake waits for. The read loop below tolerates
        # any stale bytes because protocol.parse_stream counts them as
        # malformed instead of crashing.
        deadline = time.time() + HANDSHAKE_TIMEOUT
        buffer = b""
        hello = None
        try:
            while time.time() < deadline:
                chunk = ser.read(256)
                if chunk:
                    buffer += chunk
                    messages, _bad, buffer = protocol.parse_stream(
                        buffer, button_count=protocol.DEFAULT_BUTTON_COUNT)
                    for msg in messages:
                        if msg["t"] == "hello":
                            hello = msg
                            break
                    if hello is not None:
                        break
                else:
                    time.sleep(0.02)
        except (serial.SerialException, OSError):
            try:
                ser.close()
            except Exception:
                pass
            return None
        if hello is None:
            try:
                ser.close()
            except Exception:
                pass
            return None
        # Handshake complete: acknowledge and record the device.
        self.device_info = hello
        self.button_count = hello.get("buttons",
                                      protocol.DEFAULT_BUTTON_COUNT)
        try:
            ser.write((protocol.encode(protocol.make_ok()) + "\n")
                      .encode("utf-8"))
        except (serial.SerialException, OSError):
            pass
        self._rx_buffer = buffer
        self.last_message_at = time.time()
        self._last_ping_at = time.time()
        self.connected = True
        self._set_status("connected",
                         "%s on %s" % (hello.get("id", "FARES-DECK"), port))
        return ser

    def _read_loop(self, port):
        while not self._stop.is_set():
            try:
                chunk = self._serial.read(256)
            except (serial.SerialException, OSError):
                break
            if chunk:
                self._rx_buffer += chunk
                messages, bad, self._rx_buffer = protocol.parse_stream(
                    self._rx_buffer, button_count=self.button_count)
                self.malformed_count += bad
                now = time.time()
                for msg in messages:
                    self.messages_received += 1
                    self.last_message_at = now
                    if msg["t"] == "pong":
                        continue
                    try:
                        self.on_event(msg)
                    except Exception:
                        # A buggy callback must never kill the reader thread.
                        pass
            else:
                now = time.time()
                if now - self.last_message_at > HEARTBEAT_TIMEOUT:
                    break  # link is dead
                if now - self._last_ping_at > PING_INTERVAL:
                    self._last_ping_at = now
                    self.send(protocol.make_ping())
                time.sleep(0.02)
        self._close_serial()
        if self.connected:
            self.connected = False
            self.device_info = None
            self._set_status("disconnected", "link lost on %s" % port)

    # -- helpers ----------------------------------------------------------

    def _close_serial(self):
        if self._serial is not None:
            try:
                self._serial.close()
            except Exception:
                pass
            self._serial = None

    def _set_status(self, state, detail=""):
        try:
            self.on_status(state, detail)
        except Exception:
            pass

    def _sleep(self, seconds):
        end = time.time() + seconds
        while time.time() < end and not self._stop.is_set():
            time.sleep(0.05)


class EventQueue(object):
    """Thread-safe queue bridging serial callbacks into the UI thread."""

    def __init__(self):
        self._queue = queue.Queue()

    def push_event(self, message):
        self._queue.put(("event", message))

    def push_status(self, state, detail):
        self._queue.put(("status", state, detail))

    def drain(self):
        """Return all queued items as a list (non-blocking)."""
        items = []
        while True:
            try:
                items.append(self._queue.get_nowait())
            except queue.Empty:
                return items
