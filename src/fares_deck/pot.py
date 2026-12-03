"""Potentiometer processing — smoothing, dead zone, invert, mapping.

The raw ADC value (0..1023) from the Arduino is noisy and jittery, so it is
filtered before it drives anything:

1. Exponential moving average (alpha from sensitivity 1..10) smooths the
   signal. Higher sensitivity = faster response, less smoothing.
2. Dead zone: changes smaller than the configured raw-unit threshold are
   ignored (prevents jitter around a resting position).
3. Invert: optionally flips the direction (0..1023 -> 1023..0).
4. Mapping: the filtered value is mapped to the configured output range
   [min, max] (e.g. 0..100 for volume).
5. Change detection: an event is emitted only when the mapped output value
   actually changes, so no repeated commands are sent for a steady pot.

Events returned by process():
    ("value", mapped_int)   — for the "custom" function (app-defined value)
    ("volume_delta", steps) — for the "volume" function; steps is a signed
                              count of volume key presses to send
    ("scroll_delta", steps) — for the "scroll" function; steps is a signed
                              count of mouse-wheel notches (positive = up)

Python 3.8 compatible.
"""

POT_RAW_MIN = 0
POT_RAW_MAX = 1023


class PotentiometerProcessor(object):
    """Stateful potentiometer filter + mapper."""

    def __init__(self, pot_config):
        self.configure(pot_config)

    def configure(self, pot_config):
        cfg = dict(pot_config or {})
        self.function = cfg.get("function", "volume")
        if self.function not in ("volume", "scroll", "custom"):
            self.function = "volume"
        self.out_min = int(cfg.get("min", 0))
        self.out_max = int(cfg.get("max", 100))
        if self.out_min > self.out_max:
            self.out_min, self.out_max = self.out_max, self.out_min
        sensitivity = int(cfg.get("sensitivity", 1))
        sensitivity = max(1, min(10, sensitivity))
        # alpha: sensitivity 1 -> 0.08 (heavy smoothing), 10 -> 0.9 (raw).
        self.alpha = 0.08 + 0.82 * (sensitivity - 1) / 9.0
        self.dead_zone = max(0, int(cfg.get("dead_zone", 2)))
        self.invert = bool(cfg.get("invert", False))
        step = int(cfg.get("step", 1))
        self.step = max(1, min(20, step))
        self._filtered = None      # float, EMA of raw value
        self._last_raw = None      # last raw sample seen
        self._last_mapped = None   # last emitted mapped value
        self._last_emit_filtered = None  # filtered value at last emission

    def reset(self):
        self._filtered = None
        self._last_raw = None
        self._last_mapped = None
        self._last_emit_filtered = None

    def _map(self, raw):
        """Map a filtered raw value (0..1023) to the output range."""
        if self.invert:
            raw = POT_RAW_MAX - raw
        span = POT_RAW_MAX - POT_RAW_MIN
        out_span = self.out_max - self.out_min
        mapped = self.out_min + (raw - POT_RAW_MIN) * out_span / float(span)
        return int(round(mapped))

    def process(self, raw):
        """Feed one raw ADC sample. Returns a list of events (possibly empty).

        The EMA is updated on every sample, so the reported value always
        converges to the pot's real position even after it stops moving.
        The dead zone is applied to the *smoothed* signal at emission time:
        a mapped change is only reported when the smoothed value has moved
        more than the dead zone since the last emitted event. That kills
        jitter around a resting position without blocking real movement.
        Returns [] when nothing worth reporting happened.
        """
        if raw is None:
            return []
        raw = max(POT_RAW_MIN, min(POT_RAW_MAX, int(raw)))
        self._last_raw = raw

        if self._filtered is None:
            self._filtered = float(raw)
            mapped = max(self.out_min,
                         min(self.out_max, self._map(self._filtered)))
            self._last_mapped = mapped
            self._last_emit_filtered = self._filtered
            return self._initial_event(mapped)

        # Exponential moving average — always updated (convergence).
        self._filtered += self.alpha * (raw - self._filtered)

        mapped = max(self.out_min,
                     min(self.out_max, self._map(self._filtered)))
        if mapped == self._last_mapped:
            return []
        # Dead zone on the smoothed signal: ignore sub-threshold wobble.
        if self._last_emit_filtered is not None and \
                abs(self._filtered - self._last_emit_filtered) \
                <= self.dead_zone:
            return []
        delta = mapped - self._last_mapped
        self._last_mapped = mapped
        self._last_emit_filtered = self._filtered
        return self._delta_event(mapped, delta)

    def _initial_event(self, mapped):
        # First sample only reports the value; it does not move volume/scroll
        # from an unknown starting point.
        if self.function == "custom":
            return [("value", mapped)]
        return []

    def _delta_event(self, mapped, delta):
        if self.function == "volume":
            return [("volume_delta", delta * self.step)]
        if self.function == "scroll":
            return [("scroll_delta", delta * self.step)]
        return [("value", mapped)]

    @property
    def current_value(self):
        """Last emitted mapped value (None before the first sample)."""
        return self._last_mapped

    @property
    def current_raw(self):
        """Last accepted raw value (None before the first sample)."""
        return self._last_raw
