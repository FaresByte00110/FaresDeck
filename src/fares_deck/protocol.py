"""Fares Deck serial protocol — JSON Lines over USB serial.

This module is the single source of truth for the wire protocol shared by the
Arduino firmware (firmware/fares_deck/fares_deck.ino) and the desktop app.
Both sides speak exactly the messages defined here.

Transport: 115200 baud, 8N1, one JSON object per line, LF terminated.

Messages Arduino -> PC:
    {"t":"hello","id":"FARES-DECK","fw":"1.1.0","buttons":11,"pot":true}
    {"t":"btn","n":1,"s":1}        button press (s=1) / release (s=0)
    {"t":"pot","v":512}            potentiometer raw value 0..1023
    {"t":"pong"}                   reply to {"t":"ping"}
    {"t":"hb"}                     heartbeat, every 2 seconds
    {"t":"err","code":"...","msg":"..."}   firmware error report

Messages PC -> Arduino:
    {"t":"ping"}                   liveness check, Arduino replies pong
    {"t":"ok"}                     handshake acknowledgement after hello

Rules:
- Every line must be valid JSON, an object, with a known "t" value.
- Unknown message types and out-of-range values are rejected (counted as
  malformed), never raise, and never crash the application.
- Button numbers are 1-based and validated against the declared button count
  (default 11, taken from the hello message when known).

Python 3.8 compatible (Windows 7 builds use Python 3.8).
"""

import json

DEVICE_ID = "FARES-DECK"
FIRMWARE_VERSION = "1.1.0"
DEFAULT_BUTTON_COUNT = 11
POT_MIN = 0
POT_MAX = 1023

KNOWN_TYPES = ("hello", "btn", "pot", "ping", "pong", "ok", "hb", "err")


class ProtocolError(ValueError):
    """Raised when a message fails validation (never raised by decode_line)."""


def encode(message):
    """Encode a message dict as one JSON line (without trailing newline)."""
    return json.dumps(message, separators=(",", ":"))


def make_hello(buttons=DEFAULT_BUTTON_COUNT, fw=FIRMWARE_VERSION):
    return {"t": "hello", "id": DEVICE_ID, "fw": fw,
            "buttons": buttons, "pot": True}


def make_btn(number, pressed):
    return {"t": "btn", "n": int(number), "s": 1 if pressed else 0}


def make_pot(value):
    return {"t": "pot", "v": int(value)}


def make_ping():
    return {"t": "ping"}


def make_pong():
    return {"t": "pong"}


def make_ok():
    return {"t": "ok"}


def make_hb():
    return {"t": "hb"}


def make_err(code, msg=""):
    return {"t": "err", "code": str(code), "msg": str(msg)}


def validate(message, button_count=DEFAULT_BUTTON_COUNT):
    """Validate a decoded message dict. Raises ProtocolError on bad input."""
    if not isinstance(message, dict):
        raise ProtocolError("message is not an object")
    mtype = message.get("t")
    if mtype not in KNOWN_TYPES:
        raise ProtocolError("unknown message type: %r" % (mtype,))

    if mtype == "hello":
        if message.get("id") != DEVICE_ID:
            raise ProtocolError("hello with wrong device id: %r"
                                % (message.get("id"),))
        buttons = message.get("buttons")
        if not isinstance(buttons, int) or buttons < 1 or buttons > 64:
            raise ProtocolError("hello with invalid button count: %r"
                                % (buttons,))
        if not isinstance(message.get("pot"), bool):
            raise ProtocolError("hello with invalid pot flag")
        if not isinstance(message.get("fw"), str):
            raise ProtocolError("hello without firmware version")

    elif mtype == "btn":
        n = message.get("n")
        if not isinstance(n, int) or isinstance(n, bool):
            raise ProtocolError("btn with non-integer number: %r" % (n,))
        if n < 1 or n > button_count:
            raise ProtocolError("btn number out of range: %r" % (n,))
        s = message.get("s")
        if s not in (0, 1):
            raise ProtocolError("btn with invalid state: %r" % (s,))

    elif mtype == "pot":
        v = message.get("v")
        if not isinstance(v, int) or isinstance(v, bool):
            raise ProtocolError("pot with non-integer value: %r" % (v,))
        if v < POT_MIN or v > POT_MAX:
            raise ProtocolError("pot value out of range: %r" % (v,))

    elif mtype == "err":
        if not isinstance(message.get("code"), str):
            raise ProtocolError("err without code")

    # ping / pong / ok / hb carry no payload.
    return True


def decode_line(line, button_count=DEFAULT_BUTTON_COUNT):
    """Decode one serial line.

    Returns the validated message dict, or None when the line is malformed
    (bad JSON, wrong shape, unknown type, out-of-range value). Never raises.
    """
    if isinstance(line, bytes):
        try:
            line = line.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            return None
    line = line.strip()
    if not line:
        return None
    try:
        message = json.loads(line)
    except (ValueError, TypeError):
        return None
    try:
        validate(message, button_count=button_count)
    except ProtocolError:
        return None
    return message


def parse_stream(buffer, button_count=DEFAULT_BUTTON_COUNT):
    """Parse a byte buffer that may hold zero or more newline-terminated lines.

    Returns (messages, malformed_count, remainder_bytes). The remainder holds
    the incomplete final line (no newline yet) for the next read.
    """
    messages = []
    malformed = 0
    parts = buffer.split(b"\n")
    remainder = parts.pop()
    for raw in parts:
        msg = decode_line(raw, button_count=button_count)
        if msg is None:
            if raw.strip():
                malformed += 1
        else:
            messages.append(msg)
    return messages, malformed, remainder
