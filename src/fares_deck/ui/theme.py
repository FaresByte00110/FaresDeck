"""Fares Deck dark theme + vector icons.

Colors are fixed (dark theme) so the interface looks identical on
Windows 7 and Windows 11. Icons are drawn with plain Tkinter canvas shapes
— no image files, no emoji fonts — so they render the same on every system.
"""

# -- palette -------------------------------------------------------------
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
              "prev", "app", "folder", "file", "hotkey", "custom")


def draw_icon(canvas, kind, x, y, size, color):
    """Draw a simple vector icon centered at (x, y) on a canvas.

    kind is one of ICON_KINDS. Unknown kinds fall back to "custom".
    All coordinates are computed from `size` so icons scale cleanly.
    """
    canvas.delete("icon")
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
                           fill=BG, width=max(1, int(s * 0.05)), tags="icon")
        canvas.create_line(x - h * 0.2, y, x + h * 0.3, y,
                           fill=BG, width=max(1, int(s * 0.05)), tags="icon")
        canvas.create_line(x - h * 0.2, y + h * 0.3, x + h * 0.3, y + h * 0.3,
                           fill=BG, width=max(1, int(s * 0.05)), tags="icon")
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
