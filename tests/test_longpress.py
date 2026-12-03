"""Long-press decision helper tests.

The helper is pure logic: press() records a time, due() fires exactly
once at the threshold, release() classifies the gesture. The app wires
it to root.after(); the timing itself is tested here without Tkinter.
"""

from fares_deck.ui.longpress import LongPressTracker


def test_short_press_releases_as_short():
    tracker = LongPressTracker(600)
    assert tracker.press(1000) is None
    assert tracker.due(1500) is False
    assert tracker.release(1599) == "short"
    assert tracker.is_pressed is False


def test_long_press_fires_due_exactly_once():
    tracker = LongPressTracker(600)
    tracker.press(1000)
    assert tracker.due(1599) is False
    assert tracker.due(1600) is True
    # due() must not fire twice for the same press.
    assert tracker.due(2000) is False
    assert tracker.due(5000) is False
    assert tracker.release(5000) == "long"


def test_release_after_threshold_without_due_is_long():
    tracker = LongPressTracker(600)
    tracker.press(0)
    assert tracker.release(10000) == "long"


def test_release_without_press_is_none():
    tracker = LongPressTracker(600)
    assert tracker.release(1000) is None
    assert tracker.due(1000) is False


def test_press_resets_previous_state():
    tracker = LongPressTracker(600)
    tracker.press(0)
    tracker.press(5000)  # a new press forgets the old one
    assert tracker.due(5500) is False
    assert tracker.release(5599) == "short"


def test_threshold_is_clamped():
    assert LongPressTracker(10).threshold_ms == 200
    assert LongPressTracker(99999).threshold_ms == 3000
    assert LongPressTracker(600).threshold_ms == 600
