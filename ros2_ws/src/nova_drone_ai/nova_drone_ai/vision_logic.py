"""Pure-Python feed selection and frame hand-off (no ROS, unit-testable)."""
import threading

STANDBY, ACTION = 0, 1
FEED_NAMES = {STANDBY: 'standby', ACTION: 'action'}


class FeedSelector:
    """Priority: gate closed -> standby; otherwise the operator's choice.

    Detections never change the feed, so there is no feedback loop. The choice
    returns to standby whenever the gate closes.
    """

    def __init__(self):
        self.gate_open = False
        self.feed = STANDBY

    def set_gate(self, is_open):
        if not is_open:
            self.feed = STANDBY
        self.gate_open = is_open

    def request(self, feed):
        """Return (accepted, reason)."""
        if feed not in FEED_NAMES:
            return False, f'unknown feed {feed}; use 0 (standby) or 1 (action)'
        if not self.gate_open and feed != STANDBY:
            return False, 'AI gate is closed; staying on standby'
        self.feed = feed
        return True, FEED_NAMES[feed]


class LatestFrame:
    """One-slot mailbox: a new frame replaces an unread one."""

    def __init__(self):
        self._lock = threading.Lock()
        self._item = None
        self.dropped = 0

    def put(self, item):
        with self._lock:
            if self._item is not None:
                self.dropped += 1
            self._item = item

    def take(self):
        with self._lock:
            item, self._item = self._item, None
            return item
