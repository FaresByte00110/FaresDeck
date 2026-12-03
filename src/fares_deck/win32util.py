"""Windows input APIs via ctypes — no third-party dependencies.

All functions are safe to import on non-Windows platforms: they detect the
platform and become no-ops that return False (actions.py reports that the
action is unavailable there). On Windows they use only Win32 APIs that exist
on Windows 7 and Windows 11:

- SendInput (user32) for keyboard keys and mouse wheel.
- keybd_event is avoided; SendInput is the supported path on Win7+.
- Volume/media keys use the standard virtual-key codes, which work on every
  Windows version without any audio API (and without admin rights).

Virtual-key codes used:
    VK_VOLUME_MUTE 0xAD, VK_VOLUME_DOWN 0xAE, VK_VOLUME_UP 0xAF
    VK_MEDIA_NEXT_TRACK 0xB0, VK_MEDIA_PREV_TRACK 0xB1,
    VK_MEDIA_STOP 0xB2, VK_MEDIA_PLAY_PAUSE 0xB3

Named keys for hotkeys (config "keys" list) map to virtual-key codes here.
Unknown key names are ignored rather than crashing.

Python 3.8 compatible.
"""

import ctypes
import os

IS_WINDOWS = os.name == "nt"

# Virtual-key codes.
VK = {
    "ctrl": 0x11, "control": 0x11, "alt": 0x12, "shift": 0x10,
    "win": 0x5B, "windows": 0x5B,
    "enter": 0x0D, "return": 0x0D, "esc": 0x1B, "escape": 0x1B,
    "space": 0x20, "tab": 0x09, "backspace": 0x08, "delete": 0x2E,
    "insert": 0x2D, "home": 0x24, "end": 0x23, "pageup": 0x21,
    "pagedown": 0x22, "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
    "capslock": 0x14, "numlock": 0x90, "scrolllock": 0x91,
    "printscreen": 0x2C, "pause": 0x13,
    "f1": 0x70, "f2": 0x71, "f3": 0x72, "f4": 0x73, "f5": 0x74,
    "f6": 0x75, "f7": 0x76, "f8": 0x77, "f9": 0x78, "f10": 0x79,
    "f11": 0x7A, "f12": 0x7B, "f13": 0x7C, "f14": 0x7D, "f15": 0x7E,
    "f16": 0x7F, "f17": 0x80, "f18": 0x81, "f19": 0x82, "f20": 0x83,
    "f21": 0x84, "f22": 0x85, "f23": 0x86, "f24": 0x87,
    "volume_mute": 0xAD, "volume_down": 0xAE, "volume_up": 0xAF,
    "media_next": 0xB0, "media_prev": 0xB1, "media_stop": 0xB2,
    "media_play_pause": 0xB3,
    "0": 0x30, "1": 0x31, "2": 0x32, "3": 0x33, "4": 0x34,
    "5": 0x35, "6": 0x36, "7": 0x37, "8": 0x38, "9": 0x39,
    "a": 0x41, "b": 0x42, "c": 0x43, "d": 0x44, "e": 0x45, "f": 0x46,
    "g": 0x47, "h": 0x48, "i": 0x49, "j": 0x4A, "k": 0x4B, "l": 0x4C,
    "m": 0x4D, "n": 0x4E, "o": 0x4F, "p": 0x50, "q": 0x51, "r": 0x52,
    "s": 0x53, "t": 0x54, "u": 0x55, "v": 0x56, "w": 0x57, "x": 0x58,
    "y": 0x59, "z": 0x5A,
    ";": 0xBA, "=": 0xBB, ",": 0xBC, "-": 0xBD, ".": 0xBE, "/": 0xBF,
    "`": 0xC0, "[": 0xDB, "\\": 0xDC, "]": 0xDD, "'": 0xDE,
}

INPUT_KEYBOARD = 1
INPUT_MOUSE = 0
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_UNICODE = 0x0004
MOUSEEVENTF_WHEEL = 0x0800
WHEEL_DELTA = 120


class _KeyboardInput(ctypes.Structure):
    _fields_ = [("wVk", ctypes.c_ushort),
                ("wScan", ctypes.c_ushort),
                ("dwFlags", ctypes.c_ulong),
                ("time", ctypes.c_ulong),
                ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]


class _MouseInput(ctypes.Structure):
    _fields_ = [("dx", ctypes.c_long),
                ("dy", ctypes.c_long),
                ("mouseData", ctypes.c_ulong),
                ("dwFlags", ctypes.c_ulong),
                ("time", ctypes.c_ulong),
                ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]


class _InputUnion(ctypes.Union):
    _fields_ = [("ki", _KeyboardInput), ("mi", _MouseInput)]


class _Input(ctypes.Structure):
    _fields_ = [("type", ctypes.c_ulong), ("u", _InputUnion)]


_user32 = None
if IS_WINDOWS:
    try:
        _user32 = ctypes.windll.user32
        _user32.SendInput.argtypes = (ctypes.c_uint,
                                      ctypes.POINTER(_Input),
                                      ctypes.c_int)
        _user32.SendInput.restype = ctypes.c_uint
    except Exception:
        _user32 = None


def key_code(name):
    """Map a key name to a virtual-key code, or None when unknown."""
    if not isinstance(name, str):
        return None
    return VK.get(name.strip().lower())


def _send_input(inputs):
    if _user32 is None or not inputs:
        return False
    arr = (_Input * len(inputs))(*inputs)
    sent = _user32.SendInput(len(inputs), arr, ctypes.sizeof(_Input))
    return sent == len(inputs)


def _key_event(vk, key_up):
    ki = _KeyboardInput(wVk=vk, wScan=0,
                        dwFlags=KEYEVENTF_KEYUP if key_up else 0,
                        time=0, dwExtraInfo=None)
    return _Input(type=INPUT_KEYBOARD, u=_InputUnion(ki=ki))


def lock_workstation():
    """Lock the PC (Windows lock screen). Returns True when sent."""
    if not IS_WINDOWS or _user32 is None:
        return False
    try:
        return bool(_user32.LockWorkStation())
    except Exception:
        return False


def type_text(text):
    """Type a string as Unicode keyboard input (SendInput).

    Each character is sent as a KEYEVENTF_UNICODE key down/up pair, so
    any Unicode text works regardless of keyboard layout. Newlines are
    sent as Return, tabs as Tab. Returns True when everything was sent.
    Non-Windows platforms return False.
    """
    if not IS_WINDOWS or _user32 is None or not text:
        return False
    inputs = []
    for ch in text:
        if ch == "\n":
            inputs.append(_key_event(VK["enter"], False))
            inputs.append(_key_event(VK["enter"], True))
            continue
        if ch == "\t":
            inputs.append(_key_event(VK["tab"], False))
            inputs.append(_key_event(VK["tab"], True))
            continue
        if ch == "\r":
            continue
        ki_down = _KeyboardInput(wVk=0, wScan=ord(ch),
                                 dwFlags=KEYEVENTF_UNICODE,
                                 time=0, dwExtraInfo=None)
        ki_up = _KeyboardInput(wVk=0, wScan=ord(ch),
                               dwFlags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP,
                               time=0, dwExtraInfo=None)
        inputs.append(_Input(type=INPUT_KEYBOARD,
                             u=_InputUnion(ki=ki_down)))
        inputs.append(_Input(type=INPUT_KEYBOARD,
                             u=_InputUnion(ki=ki_up)))
    return _send_input(inputs)


def press_key(vk):
    """Press and release one virtual key. Returns True when sent."""
    if not IS_WINDOWS or vk is None:
        return False
    return _send_input([_key_event(vk, False), _key_event(vk, True)])


def send_hotkey(key_names):
    """Press a combination (e.g. ["ctrl", "alt", "t"]) and release it.

    Modifiers are held down while the final key is pressed, then everything
    is released in reverse order. Returns True when sent.
    """
    if not IS_WINDOWS:
        return False
    codes = []
    for name in key_names or []:
        code = key_code(name)
        if code is not None and code not in codes:
            codes.append(code)
    if not codes:
        return False
    inputs = [_key_event(c, False) for c in codes]
    inputs += [_key_event(c, True) for c in reversed(codes)]
    return _send_input(inputs)


def volume_up(steps=1):
    return _repeat_key(VK["volume_up"], steps)


def volume_down(steps=1):
    return _repeat_key(VK["volume_down"], steps)


def volume_mute():
    return press_key(VK["volume_mute"])


def media_play_pause():
    return press_key(VK["media_play_pause"])


def media_next():
    return press_key(VK["media_next"])


def media_prev():
    return press_key(VK["media_prev"])


def _repeat_key(vk, steps):
    if not IS_WINDOWS:
        return False
    steps = max(0, min(50, int(steps)))
    ok = True
    for _ in range(steps):
        if not press_key(vk):
            ok = False
    return ok


def mouse_wheel(notches):
    """Scroll the mouse wheel. Positive = up, negative = down."""
    if _user32 is None:
        return False
    notches = max(-50, min(50, int(notches)))
    if notches == 0:
        return True
    mi = _MouseInput(dx=0, dy=0, mouseData=ctypes.c_ulong(
        (notches * WHEEL_DELTA) & 0xFFFFFFFF).value,
        dwFlags=MOUSEEVENTF_WHEEL, time=0, dwExtraInfo=None)
    return _send_input([_Input(type=INPUT_MOUSE, u=_InputUnion(mi=mi))])


def set_startup_with_windows(enabled, app_name="FaresDeck", exe_path=None):
    """Enable/disable 'run at Windows startup' via HKCU Run key.

    Returns True on success (or when not on Windows, returns False).
    """
    if not IS_WINDOWS:
        return False
    try:
        import winreg
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0,
                            winreg.KEY_SET_VALUE) as key:
            if enabled:
                path = exe_path or os.path.abspath(__import__("sys").argv[0])
                winreg.SetValueEx(key, app_name, 0, winreg.REG_SZ,
                                  '"%s"' % path)
            else:
                try:
                    winreg.DeleteValue(key, app_name)
                except OSError:
                    pass
        return True
    except OSError:
        return False
