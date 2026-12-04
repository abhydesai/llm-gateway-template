"""The clock the gateway runs on: the machine's monotonic clock."""

import time


class MonotonicClock:
    """Tells the seconds passed since a fixed moment. It is not the time of day."""

    def now(self) -> float:
        return time.monotonic()
