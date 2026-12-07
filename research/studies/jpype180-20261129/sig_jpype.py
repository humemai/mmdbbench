"""JPype only (no other library): a Java loop calls a Python proxy.

Usage: python -X faulthandler sig_jpype.py MODE
  sigint   SIGINT arrives while Java calls the proxy
  raise    no signal: the proxy raises KeyboardInterrupt by itself
  error    no signal: the proxy raises ValueError
  quiet    no signal, no exception
  outside  SIGINT while no Java call runs
"""

import os
import signal
import sys
import threading
import time

import jpype

MODE = sys.argv[1]
INTERRUPT = os.environ.get("JVM_INTERRUPT", "0") == "1"

jpype.startJVM("-Xmx256m", interrupt=INTERRUPT)
# Python's own handler, so that SIGINT raises KeyboardInterrupt in the main thread
signal.signal(signal.SIGINT, signal.default_int_handler)

IntStream = jpype.JClass("java.util.stream.IntStream")


def plus_one(x):
    if MODE == "raise" and x == 1000:
        raise KeyboardInterrupt
    if MODE == "error" and x == 1000:
        raise ValueError("boom")
    return x + 1


op = jpype.JProxy("java.util.function.IntUnaryOperator", dict={"applyAsInt": plus_one})

seen = {}
for delay in (0.05, 0.09, 0.13, 0.17, 0.21, 0.25, 0.29, 0.33):
    timer = None
    if MODE in ("sigint", "outside"):
        timer = threading.Timer(delay, os.kill, (os.getpid(), signal.SIGINT))
    what = "returned"
    try:
        try:
            if timer:
                timer.start()
            if MODE == "outside":
                end = time.monotonic() + 0.5
                while time.monotonic() < end:
                    sum(range(1000))
            else:
                IntStream.range(0, 1_000_000).map(op).sum()
        finally:
            if timer:
                timer.cancel()
                timer.join()
        time.sleep(0.05)
    except BaseException as exc:  # noqa: B036 - the point is to see which type arrives
        what = type(exc).__name__
        if what not in seen and what != "KeyboardInterrupt":
            detail = exc.stacktrace() if isinstance(exc, jpype.JException) else exc
            print(f"first {what}: {str(detail)[:900]}", flush=True)
    seen[what] = seen.get(what, 0) + 1

print(
    f"DONE mode={MODE} python={sys.version.split()[0]} jpype={jpype.__version__} "
    f"interrupt={INTERRUPT} outcomes={seen}",
    flush=True,
)
