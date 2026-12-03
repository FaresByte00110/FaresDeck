"""System tray icon (optional, fully guarded).

Uses pystray when it is available. On Windows the pystray win32 backend
runs on ctypes (no extra dependency); on systems where pystray (or its
backend) cannot be imported — e.g. a headless Linux machine — the whole
feature is silently disabled and the app works exactly as before.

The icon runs on its own thread (pystray's run_detached). The menu offers
Show/Hide, one entry per profile (switch), and Quit. The tray icon image
is the app icon when found next to the executable, otherwise a small
Pillow-generated fallback.

Python 3.8 compatible. Never import pystray at module import time outside
the guarded try/except — importing it can raise on headless systems.
"""

import os
import threading

try:
    import pystray
    from PIL import Image
    _PYSTRAY_AVAILABLE = True
except Exception:  # noqa: BLE001 - any import/backend failure disables tray
    pystray = None
    Image = None
    _PYSTRAY_AVAILABLE = False


def tray_available():
    """True when the tray feature can be used on this machine."""
    return _PYSTRAY_AVAILABLE


def _fallback_image(size=64):
    """Generate a small green 'FD' icon with Pillow."""
    image = Image.new("RGB", (size, size), (18, 20, 23))
    try:
        from PIL import ImageDraw
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle([6, 6, size - 6, size - 6], radius=12,
                               fill=(47, 191, 113))
        draw.text((size // 2, size // 2 - 4), "FD", fill=(255, 255, 255),
                  anchor="mm")
    except Exception:
        pass
    return image


def _load_icon_image(icon_path=None):
    """Load the tray icon image from disk, else the Pillow fallback."""
    candidates = []
    if icon_path:
        candidates.append(icon_path)
    try:
        import sys
        exe_dir = os.path.dirname(os.path.abspath(sys.argv[0]))
        candidates.append(os.path.join(exe_dir, "icon.ico"))
        candidates.append(os.path.join(exe_dir, "packaging", "icon.ico"))
    except Exception:
        pass
    for path in candidates:
        try:
            if path and os.path.exists(path):
                image = Image.open(path)
                image.load()
                return image.convert("RGB")
        except Exception:
            continue
    return _fallback_image()


class TrayIcon(object):
    """A system tray icon with Show/Hide, profile switching and Quit.

    Callbacks:
      on_show()        — show the main window
      on_hide()        — hide the main window
      on_quit()        — quit the application
      on_profile(name) — switch to the named profile
      list_profiles()  — return the current profile names

    All methods are safe to call when the tray is unavailable (no-ops).
    """

    def __init__(self, on_show, on_hide, on_quit, on_profile,
                 list_profiles, icon_path=None, title="Fares Deck"):
        self._on_show = on_show
        self._on_hide = on_hide
        self._on_quit = on_quit
        self._on_profile = on_profile
        self._list_profiles = list_profiles
        self._title = title
        self._icon = None
        self._visible = True
        self._lock = threading.Lock()
        self._icon_image = None
        if _PYSTRAY_AVAILABLE:
            try:
                self._icon_image = _load_icon_image(icon_path)
            except Exception:
                self._icon_image = None

    @property
    def available(self):
        return _PYSTRAY_AVAILABLE

    @property
    def is_visible(self):
        return self._visible

    def _build_menu(self):
        items = [
            pystray.MenuItem("Show", self._menu_show,
                             default=True, visible=lambda _i: not self._visible),
            pystray.MenuItem("Hide", self._menu_hide,
                             visible=lambda _i: self._visible),
            pystray.Menu.SEPARATOR,
        ]
        try:
            profiles = list(self._list_profiles() or [])
        except Exception:
            profiles = []
        for name in profiles:
            items.append(pystray.MenuItem(
                "Profile: %s" % name,
                lambda _i, n=name: self._menu_profile(n)))
        if profiles:
            items.append(pystray.Menu.SEPARATOR)
        items.append(pystray.MenuItem("Quit", self._menu_quit))
        return pystray.Menu(*items)

    def _menu_show(self, _icon, _item):
        self._visible = True
        try:
            self._on_show()
        except Exception:
            pass
        self._refresh_menu()

    def _menu_hide(self, _icon, _item):
        self._visible = False
        try:
            self._on_hide()
        except Exception:
            pass
        self._refresh_menu()

    def _menu_profile(self, name):
        try:
            self._on_profile(name)
        except Exception:
            pass

    def _menu_quit(self, _icon, _item):
        try:
            self._on_quit()
        except Exception:
            pass

    def _refresh_menu(self):
        with self._lock:
            if self._icon is not None:
                try:
                    self._icon.menu = self._build_menu()
                    self._icon.update_menu()
                except Exception:
                    pass

    def refresh_profiles(self):
        """Rebuild the menu (e.g. after a profile was added/removed)."""
        self._refresh_menu()

    def start(self):
        """Create and run the tray icon (detached thread). No-op if N/A."""
        if not _PYSTRAY_AVAILABLE or self._icon is not None:
            return False
        try:
            image = self._icon_image or _fallback_image()
            self._icon = pystray.Icon(self._title, image, self._title,
                                      menu=self._build_menu())
            self._icon.run_detached()
            return True
        except Exception:
            self._icon = None
            return False

    def stop(self):
        """Remove the tray icon. No-op when not running."""
        icon = self._icon
        self._icon = None
        if icon is not None:
            try:
                icon.stop()
            except Exception:
                pass

    def set_visible(self, visible):
        """Update the Show/Hide menu state without invoking callbacks."""
        self._visible = bool(visible)
        self._refresh_menu()
