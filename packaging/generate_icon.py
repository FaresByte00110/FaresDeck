"""Generate the Fares Deck application icon (PNG + ICO).

Run at build time (CI and local builds) so the repository stays text-only:
    python packaging/generate_icon.py

Draws a dark rounded square with five green button pads in a row and a
potentiometer slider beneath — the Fares Deck mark. No image assets are
checked in; Pillow is only needed at build time.
"""

import os

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
BG = (18, 20, 23, 255)        # #121417
CARD = (29, 33, 39, 255)      # #1D2127
ACCENT = (47, 191, 113, 255)  # #2FBF71
ACCENT_DIM = (30, 122, 72, 255)
TRACK = (46, 52, 62, 255)


def draw_icon(size):
    scale = size / 256.0
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r = int(52 * scale)
    d.rounded_rectangle([0, 0, size - 1, size - 1], radius=r, fill=BG)
    # Five button pads.
    pad = int(34 * scale)
    gap = int(10 * scale)
    total = 5 * pad + 4 * gap
    x0 = (size - total) // 2
    y0 = int(62 * scale)
    for i in range(5):
        x = x0 + i * (pad + gap)
        color = ACCENT if i != 2 else ACCENT_DIM
        d.rounded_rectangle([x, y0, x + pad, y0 + pad],
                            radius=int(8 * scale), fill=color)
    # Potentiometer slider track + knob.
    track_y = int(168 * scale)
    track_h = max(2, int(8 * scale))
    d.rounded_rectangle([x0, track_y, x0 + total, track_y + track_h],
                        radius=track_h // 2, fill=TRACK)
    knob_r = int(16 * scale)
    knob_cx = x0 + int(total * 0.68)
    knob_cy = track_y + track_h // 2
    d.ellipse([knob_cx - knob_r, knob_cy - knob_r,
               knob_cx + knob_r, knob_cy + knob_r], fill=ACCENT)
    return img


def main():
    png_path = os.path.join(HERE, "icon.png")
    ico_path = os.path.join(HERE, "icon.ico")
    big = draw_icon(256)
    big.save(png_path, "PNG")
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64),
             (128, 128), (256, 256)]
    big.save(ico_path, "ICO", sizes=[(s, s) for s, _ in
                                     [(a, a) for a in
                                      (16, 24, 32, 48, 64, 128, 256)]])
    print("wrote %s and %s" % (png_path, ico_path))


if __name__ == "__main__":
    main()
