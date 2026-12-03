"""Potentiometer processor tests — smoothing, dead zone, invert, mapping."""

from fares_deck.pot import PotentiometerProcessor


def _proc(**overrides):
    cfg = {"function": "volume", "min": 0, "max": 100,
           "sensitivity": 10, "dead_zone": 2, "invert": False}
    cfg.update(overrides)
    return PotentiometerProcessor(cfg)


def _settle(proc, raw, samples=15):
    """Feed the same raw value until the EMA settles; return all events."""
    events = []
    for _ in range(samples):
        events.extend(proc.process(raw))
    return events


def test_first_sample_emits_nothing_for_volume():
    p = _proc()
    assert p.process(512) == []
    assert p.current_value == 50


def test_volume_delta_on_big_move():
    p = _proc()
    p.process(0)
    assert p.current_value == 0
    events = _settle(p, 1023)
    assert p.current_value == 100
    total = sum(v for kind, v in events if kind == "volume_delta")
    assert total == 100
    events = _settle(p, 0)
    assert p.current_value == 0
    total = sum(v for kind, v in events if kind == "volume_delta")
    assert total == -100


def test_dead_zone_ignores_jitter():
    p = _proc(dead_zone=5)
    p.process(500)
    assert p.process(503) == []
    assert p.process(497) == []
    assert p.process(520) != []


def test_invert_flips_direction():
    p = _proc(invert=True)
    p.process(0)
    assert p.current_value == 100
    events = _settle(p, 1023)
    assert p.current_value == 0
    total = sum(v for kind, v in events if kind == "volume_delta")
    assert total == -100


def test_custom_function_reports_value():
    p = _proc(function="custom", min=0, max=255)
    events = p.process(512)
    assert events == [("value", 128)]
    events = _settle(p, 1023)
    assert p.current_value == 255
    assert events[-1] == ("value", 255)


def test_scroll_function_reports_delta():
    p = _proc(function="scroll")
    p.process(0)
    events = _settle(p, 1023)
    assert p.current_value == 100
    total = sum(v for kind, v in events if kind == "scroll_delta")
    assert total == 100


def test_no_event_when_mapped_value_unchanged():
    p = _proc()
    p.process(512)
    # 512 -> 50; a small move that still maps to 50 emits nothing.
    assert p.process(515) == []


def test_smoothing_dampens_single_spike():
    p = _proc(sensitivity=1)  # heavy smoothing
    p.process(512)
    p.process(1023)
    # One spike should not jump the mapped value all the way to 100.
    assert p.current_value < 80


def test_out_of_range_raw_is_clamped():
    p = _proc()
    assert p.process(5000) == []
    assert p.current_value == 100
    _settle(p, -50)
    assert p.current_value == 0
