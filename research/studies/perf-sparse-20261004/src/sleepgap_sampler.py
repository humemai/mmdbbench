"""Every 20 s, log UTC time and CLOCK_BOOTTIME minus CLOCK_MONOTONIC (cumulative suspend since boot). A run whose time
window contains an increase of more than 1 s slept and is void. Stops after 8 hours (a waiter needs a deadline)."""
import sys
import time
from datetime import datetime, timezone

end = time.monotonic() + 8 * 3600
with open(sys.argv[1], "a", buffering=1) as f:
    prev = None
    while time.monotonic() < end:
        g = time.clock_gettime(time.CLOCK_BOOTTIME) - time.monotonic()
        flag = " SLEPT" if prev is not None and g - prev > 1.0 else ""
        f.write(f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ} {g:.3f}{flag}\n")
        prev = g
        time.sleep(20)
