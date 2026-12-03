"""Theme palette tests — both themes expose every key, accents resolve,
and invalid input falls back to the dark/green defaults."""

from fares_deck.ui import theme

EXPECTED_KEYS = {
    "BG", "CARD", "CARD_HOVER", "CARD_BORDER", "CARD_PRESSED", "TEXT",
    "TEXT_MUTED", "ACCENT", "ACCENT_DARK", "DANGER", "WARN", "OK",
    "DISABLED", "ENTRY_BG",
}


def test_palettes_have_all_keys():
    for name in ("dark", "light"):
        palette = theme.get_palette(name, "green")
        assert set(palette) == EXPECTED_KEYS
    # Light and dark really differ.
    assert theme.get_palette("dark", "green")["BG"] != \
        theme.get_palette("light", "green")["BG"]


def test_accent_presets_change_the_accent():
    for name, hex_color in theme.ACCENTS.items():
        palette = theme.get_palette("dark", name)
        assert palette["ACCENT"] == hex_color
    assert len(theme.ACCENTS) >= 6


def test_custom_hex_accent_is_accepted():
    palette = theme.get_palette("dark", "#FF8800")
    assert palette["ACCENT"] == "#FF8800"
    palette = theme.get_palette("light", "#123abc")
    assert palette["ACCENT"] == "#123ABC"


def test_invalid_theme_and_accent_fall_back():
    palette = theme.get_palette("sepia", "pink")
    assert palette == theme.get_palette("dark", "green")
    palette = theme.get_palette("dark", "")
    assert palette["ACCENT"] == theme.ACCENTS["green"]


def test_resolve_accent():
    assert theme.resolve_accent("blue") == theme.ACCENTS["blue"]
    assert theme.resolve_accent("#aabbcc") == "#AABBCC"
    assert theme.resolve_accent("nope") == theme.ACCENTS["green"]
    assert theme.resolve_accent(None) == theme.ACCENTS["green"]


def test_set_palette_rebinds_module_colors():
    try:
        theme.set_palette("light", "blue")
        assert theme.BG == theme.THEMES["light"]["BG"]
        assert theme.ACCENT == theme.ACCENTS["blue"]
        theme.set_palette("dark", "#FF0000")
        assert theme.ACCENT == "#FF0000"
    finally:
        theme.set_palette("dark", "green")
    assert theme.BG == theme.THEMES["dark"]["BG"]
    assert theme.ACCENT == theme.ACCENTS["green"]
