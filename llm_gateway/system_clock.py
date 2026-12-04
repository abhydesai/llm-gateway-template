"""The clock the gateway runs on: the machine's two clocks."""

import time
from datetime import UTC, datetime


class SystemClock:
    """Tells how many seconds have passed, and the time of day."""

    def now(self) -> float:
        """Return seconds on the monotonic clock, which never jumps back."""
        return time.monotonic()

    def utc_now(self) -> datetime:
        """Return the time of day in UTC."""
        return datetime.now(UTC)
