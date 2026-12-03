"""Long-press decision helper (pure logic, no Tkinter).

A physical button reports press (s=1) and release (s=0) events. The app
needs to tell a short tap from a press-and-hold without firing both
actions:

- press(now_ms): record the press time.
- due(now_ms): True exactly once when the hold threshold is reached
  (the app fires the long-press action then).
- release(now_ms): returns "long" when the long-press action already
  fired, "short" when the button was released before the threshold,
  None when there was no matching press.

Times are milliseconds (time.time() * 1000). The helper keeps no
threads and no Tkinter state, so it is unit-testable on its own.

Python 3.8 compatible.
"""


class LongPressTracker(object):
    """Track one button's press/release timing."""

    def __init__(self, threshold_ms=600):
        self.threshold_ms = max(200, min(3000, int(threshold_ms)))
        self._press_ms = None
        self._long_fired = False

    def press(self, now_ms):
        """Record a press. Returns None."""
        self._press_ms = now_ms
        self._long_fired = False
        return None

    def due(self, now_ms):
        """True exactly once when the threshold is reached while held."""
        if self._press_ms is None or self._long_fired:
            return False
        if now_ms - self._press_ms >= self.threshold_ms:
            self._long_fired = True
            return True
        return False

    def release(self, now_ms):
        """Classify a release: 'long', 'short', or None (no press)."""
        if self._press_ms is None:
            return None
        if self._long_fired or \
                now_ms - self._press_ms >= self.threshold_ms:
            self._press_ms = None
            return "long"
        self._press_ms = None
        return "short"

    @property
    def is_pressed(self):
        return self._press_ms is not None
