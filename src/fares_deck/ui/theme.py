"""Fares Deck themes + vector icons.

Two themes ("dark", "light") and six accent colors (plus any custom
#RRGGBB hex). Colors are plain values so the interface looks identical on
Windows 7 and Windows 11. Icons are drawn with plain Tkinter canvas shapes
— no image files, no emoji fonts — so they render the same on every system.

The active palette lives in this module's globals (BG, CARD, ...). The app
calls set_palette(theme, accent) once at startup and whenever the user
changes the appearance; every widget reads the colors through this module,
so the whole interface follows the change. get_palette() is the pure
version (no side effects) for tests and dialogs.

Python 3.8 compatible.
"""

# -- palettes ------------------------------------------------------------
# Keys: BG, CARD, CARD_HOVER, CARD_BORDER, CARD_PRESSED, TEXT, TEXT_MUTED,
# DANGER, WARN, DISABLED, ENTRY_BG. ACCENT / ACCENT_DARK / OK come from the
# chosen accent color (see get_palette).
THEMES = {
    "dark": {
        "BG": "#121417",
        "CARD": "#1D2127",
        "CARD_HOVER": "#252A32",
        "CARD_BORDER": "#2E343E",
        "CARD_PRESSED": "#1E3D2B",
        "TEXT": "#E8EAED",
        "TEXT_MUTED": "#9AA3AF",
        "DANGER": "#E5484D",
        "WARN": "#F5A524",
        "DISABLED": "#5B6470",
        "ENTRY_BG": "#171A1F",
    },
    "light": {
        "BG": "#ECEEF1",
        "CARD": "#FFFFFF",
        "CARD_HOVER": "#F1F3F5",
        "CARD_BORDER": "#D5DAE0",
        "CARD_PRESSED": "#D9F2E4",
        "TEXT": "#17191C",
        "TEXT_MUTED": "#667085",
        "DANGER": "#DC2626",
        "WARN": "#D97706",
        "DISABLED": "#9AA3AF",
        "ENTRY_BG": "#F6F7F9",
    },
}

ACCENTS = {
    "green": "#2FBF71",
    "blue": "#3B82F6",
    "orange": "#F59E0B",
    "purple": "#8B5CF6",
    "red": "#EF4444",
    "teal": "#14B8A6",
}

PALETTE_KEYS = ("BG", "CARD", "CARD_HOVER", "CARD_BORDER", "CARD_PRESSED",
                "TEXT", "TEXT_MUTED", "ACCENT", "ACCENT_DARK", "DANGER",
                "WARN", "OK", "DISABLED", "ENTRY_BG")

# -- active palette (module globals, dark + green by default) ------------
BG = "#121417"          # window background
CARD = "#1D2127"        # card background
CARD_HOVER = "#252A32"
CARD_BORDER = "#2E343E"
CARD_PRESSED = "#1E3D2B"
TEXT = "#E8EAED"
TEXT_MUTED = "#9AA3AF"
ACCENT = "#2FBF71"      # brand green
ACCENT_DARK = "#1E7A48"
DANGER = "#E5484D"
WARN = "#F5A524"
OK = "#2FBF71"
DISABLED = "#5B6470"
ENTRY_BG = "#171A1F"

FONT_TITLE = ("Segoe UI", 20, "bold")
FONT_SUBTITLE = ("Segoe UI", 10)
FONT_CARD_TITLE = ("Segoe UI", 11, "bold")
FONT_BODY = ("Segoe UI", 10)
FONT_SMALL = ("Segoe UI", 9)
FONT_MONO = ("Consolas", 9)

ICON_KINDS = ("play", "pause", "mute", "vol_down", "vol_up", "next",
              "prev", "app", "folder", "file", "hotkey", "custom",
              "lock", "camera", "link", "text", "profile")


def _darken(hex_color, factor=0.62):
    """Return a darker shade of a #RRGGBB color."""
    try:
        r = int(hex_color[1:3], 16)
        g = int(hex_color[3:5], 16)
        b = int(hex_color[5:7], 16)
    except (ValueError, IndexError, TypeError):
        return "#1E7A48"
    r = max(0, min(255, int(r * factor)))
    g = max(0, min(255, int(g * factor)))
    b = max(0, min(255, int(b * factor)))
    return "#%02X%02X%02X" % (r, g, b)


def resolve_accent(accent):
    """Return a #RRGGBB hex for a preset name or a custom hex, else green."""
    if isinstance(accent, str):
        accent = accent.strip()
        if accent in ACCENTS:
            return ACCENTS[accent]
        if len(accent) == 7 and accent.startswith("#"):
            try:
                int(accent[1:], 16)
                return accent.upper()
            except ValueError:
                pass
    return ACCENTS["green"]


def get_palette(theme_name="dark", accent="green"):
    """Return the full palette dict for a theme + accent.

    theme_name falls back to "dark", an unknown accent falls back to
    green. The dict always has every key in PALETTE_KEYS.
    """
    base = THEMES.get(theme_name) or THEMES["dark"]
    palette = dict(base)
    accent_hex = resolve_accent(accent)
    palette["ACCENT"] = accent_hex
    palette["ACCENT_DARK"] = _darken(accent_hex)
    palette["OK"] = accent_hex
    return palette


def set_palette(theme_name="dark", accent="green"):
    """Activate a palette: rebind this module's color globals.

    Every widget in the app reads colors through this module, so the
    interface follows the change. Returns the palette dict.
    """
    palette = get_palette(theme_name, accent)
    for key in PALETTE_KEYS:
        globals()[key] = palette[key]
    return palette


def draw_icon(canvas, kind, x, y, size, color, bg=None):
    """Draw a simple vector icon centered at (x, y) on a canvas.

    kind is one of ICON_KINDS. Unknown kinds fall back to "custom".
    All coordinates are computed from `size` so icons scale cleanly.
    `bg` is the canvas background color (used for cut-out details such
    as the "file" icon's lines); it defaults to the card color.
    """
    canvas.delete("icon")
    if bg is None:
        bg = CARD
    s = float(size)
    h = s / 2.0
    if kind == "play":
        canvas.create_polygon(x - h * 0.5, y - h * 0.7,
                              x - h * 0.5, y + h * 0.7,
                              x + h * 0.8, y,
                              fill=color, outline="", tags="icon")
    elif kind == "pause":
        w = s * 0.16
        canvas.create_rectangle(x - h * 0.55, y - h * 0.6,
                                x - h * 0.55 + w, y + h * 0.6,
                                fill=color, outline="", tags="icon")
        canvas.create_rectangle(x + h * 0.55 - w, y - h * 0.6,
                                x + h * 0.55, y + h * 0.6,
                                fill=color, outline="", tags="icon")
    elif kind == "mute":
        _speaker(canvas, x, y, s, color)
        canvas.create_line(x + h * 0.1, y - h * 0.5, x + h * 0.7, y + h * 0.5,
                           fill=color, width=max(2, int(s * 0.08)), tags="icon")
        canvas.create_line(x + h * 0.1, y + h * 0.5, x + h * 0.7, y - h * 0.5,
                           fill=color, width=max(2, int(s * 0.08)), tags="icon")
    elif kind in ("vol_down", "vol_up"):
        _speaker(canvas, x, y, s, color)
        waves = 1 if kind == "vol_down" else 2
        for i in range(waves):
            r = h * (0.45 + i * 0.28)
            canvas.create_arc(x - r, y - r, x + r, y + r,
                              start=-55, extent=110, style="arc",
                              outline=color, width=max(2, int(s * 0.07)),
                              tags="icon")
    elif kind == "next":
        canvas.create_polygon(x - h * 0.7, y - h * 0.6,
                              x - h * 0.7, y + h * 0.6,
                              x + h * 0.15, y,
                              fill=color, outline="", tags="icon")
        canvas.create_rectangle(x + h * 0.35, y - h * 0.6,
                                x + h * 0.6, y + h * 0.6,
                                fill=color, outline="", tags="icon")
    elif kind == "prev":
        canvas.create_polygon(x + h * 0.7, y - h * 0.6,
                              x + h * 0.7, y + h * 0.6,
                              x - h * 0.15, y,
                              fill=color, outline="", tags="icon")
        canvas.create_rectangle(x - h * 0.6, y - h * 0.6,
                                x - h * 0.35, y + h * 0.6,
                                fill=color, outline="", tags="icon")
    elif kind == "folder":
        canvas.create_polygon(x - h * 0.8, y - h * 0.2,
                              x - h * 0.8, y + h * 0.6,
                              x + h * 0.8, y + h * 0.6,
                              x + h * 0.8, y - h * 0.5,
                              x + h * 0.1, y - h * 0.5,
                              x - h * 0.1, y - h * 0.2,
                              fill=color, outline="", tags="icon")
    elif kind == "file":
        canvas.create_polygon(x - h * 0.45, y - h * 0.7,
                              x + h * 0.25, y - h * 0.7,
                              x + h * 0.55, y - h * 0.4,
                              x + h * 0.55, y + h * 0.7,
                              x - h * 0.45, y + h * 0.7,
                              fill=color, outline="", tags="icon")
        canvas.create_line(x - h * 0.2, y - h * 0.3, x + h * 0.3, y - h * 0.3,
                           fill=bg, width=max(1, int(s * 0.05)), tags="icon")
        canvas.create_line(x - h * 0.2, y, x + h * 0.3, y,
                           fill=bg, width=max(1, int(s * 0.05)), tags="icon")
        canvas.create_line(x - h * 0.2, y + h * 0.3, x + h * 0.3, y + h * 0.3,
                           fill=bg, width=max(1, int(s * 0.05)), tags="icon")
    elif kind == "hotkey":
        canvas.create_rectangle(x - h * 0.75, y - h * 0.5,
                                x + h * 0.75, y + h * 0.5,
                                outline=color, width=max(2, int(s * 0.08)),
                                tags="icon")
        for cx in (-0.35, 0.0, 0.35):
            canvas.create_rectangle(x + cx * s - s * 0.07, y - s * 0.12,
                                    x + cx * s + s * 0.07, y + s * 0.12,
                                    fill=color, outline="", tags="icon")
    elif kind == "app":
        canvas.create_rectangle(x - h * 0.7, y - h * 0.7,
                                x - h * 0.05, y - h * 0.05,
                                fill=color, outline="", tags="icon")
        canvas.create_rectangle(x + h * 0.05, y - h * 0.7,
                                x + h * 0.7, y - h * 0.05,
                                fill=color, outline="", tags="icon")
        canvas.create_rectangle(x - h * 0.7, y + h * 0.05,
                                x - h * 0.05, y + h * 0.7,
                                fill=color, outline="", tags="icon")
        canvas.create_rectangle(x + h * 0.05, y + h * 0.05,
                                x + h * 0.7, y + h * 0.7,
                                outline=color, width=max(2, int(s * 0.07)),
                                tags="icon")
    elif kind == "lock":
        # Shackle: half-circle arc above the body.
        canvas.create_arc(x - h * 0.4, y - h * 0.75, x + h * 0.4, y + h * 0.05,
                          start=0, extent=180, style="arc",
                          outline=color, width=max(2, int(s * 0.08)),
                          tags="icon")
        canvas.create_rectangle(x - h * 0.6, y - h * 0.15,
                                x + h * 0.6, y + h * 0.7,
                                fill=color, outline="", tags="icon")
        canvas.create_oval(x - h * 0.08, y + h * 0.1,
                           x + h * 0.08, y + h * 0.26,
                           fill=bg, outline="", tags="icon")
    elif kind == "camera":
        canvas.create_rectangle(x - h * 0.8, y - h * 0.45,
                                x + h * 0.8, y + h * 0.55,
                                outline=color, width=max(2, int(s * 0.07)),
                                tags="icon")
        canvas.create_rectangle(x - h * 0.3, y - h * 0.7,
                                x + h * 0.3, y - h * 0.45,
                                fill=color, outline="", tags="icon")
        canvas.create_oval(x - h * 0.28, y - h * 0.28,
                           x + h * 0.28, y + h * 0.28,
                           outline=color, width=max(2, int(s * 0.07)),
                           tags="icon")
        canvas.create_oval(x - h * 0.08, y - h * 0.08,
                           x + h * 0.08, y + h * 0.08,
                           fill=color, outline="", tags="icon")
    elif kind == "link":
        # Globe: circle with a horizontal line and a vertical ellipse.
        canvas.create_oval(x - h * 0.65, y - h * 0.65,
                           x + h * 0.65, y + h * 0.65,
                           outline=color, width=max(2, int(s * 0.07)),
                           tags="icon")
        canvas.create_line(x - h * 0.62, y, x + h * 0.62, y,
                           fill=color, width=max(2, int(s * 0.06)),
                           tags="icon")
        canvas.create_arc(x - h * 0.25, y - h * 0.65,
                          x + h * 0.25, y + h * 0.65,
                          start=270, extent=180, style="arc",
                          outline=color, width=max(2, int(s * 0.06)),
                          tags="icon")
        canvas.create_arc(x - h * 0.25, y - h * 0.65,
                          x + h * 0.25, y + h * 0.65,
                          start=90, extent=180, style="arc",
                          outline=color, width=max(2, int(s * 0.06)),
                          tags="icon")
    elif kind == "text":
        # Capital T with two text lines underneath.
        w = max(2, int(s * 0.07))
        canvas.create_line(x - h * 0.6, y - h * 0.65, x + h * 0.6, y - h * 0.65,
                           fill=color, width=w, tags="icon")
        canvas.create_line(x, y - h * 0.65, x, y - h * 0.05,
                           fill=color, width=w, tags="icon")
        canvas.create_line(x - h * 0.5, y + h * 0.2, x + h * 0.5, y + h * 0.2,
                           fill=color, width=max(1, int(s * 0.05)),
                           tags="icon")
        canvas.create_line(x - h * 0.5, y + h * 0.45, x + h * 0.3, y + h * 0.45,
                           fill=color, width=max(1, int(s * 0.05)),
                           tags="icon")
    elif kind == "profile":
        # Person: head circle + shoulders half-oval.
        canvas.create_oval(x - h * 0.3, y - h * 0.7, x + h * 0.3, y - h * 0.1,
                           fill=color, outline="", tags="icon")
        canvas.create_arc(x - h * 0.7, y - h * 0.1, x + h * 0.7, y + h * 0.9,
                          start=0, extent=180, style="chord",
                          fill=color, outline="", tags="icon")
    else:  # "custom" — a gear-ish dot grid
        canvas.create_oval(x - h * 0.7, y - h * 0.7, x + h * 0.7, y + h * 0.7,
                           outline=color, width=max(2, int(s * 0.08)),
                           tags="icon")
        canvas.create_oval(x - h * 0.18, y - h * 0.18,
                           x + h * 0.18, y + h * 0.18,
                           fill=color, outline="", tags="icon")


def _speaker(canvas, x, y, s, color):
    h = s / 2.0
    canvas.create_polygon(x - h * 0.75, y - h * 0.25,
                          x - h * 0.25, y - h * 0.25,
                          x + h * 0.15, y - h * 0.65,
                          x + h * 0.15, y + h * 0.65,
                          x - h * 0.25, y + h * 0.25,
                          x - h * 0.75, y + h * 0.25,
                          fill=color, outline="", tags="icon")
