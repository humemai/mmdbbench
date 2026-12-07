"""JPype only: the Ctrl-C case of the report, with the interrupt option given on the command line (True, False, default)."""
import os
import signal
import sys

import jpype

mode = sys.argv[1]
kwargs = {} if mode == "default" else {"interrupt": mode == "True"}
jpype.startJVM("-Xmx256m", **kwargs)
print("python", sys.version.split()[0], "jpype", jpype.__version__, "interrupt", mode,
      "handler", getattr(signal.getsignal(signal.SIGINT), "__name__", signal.getsignal(signal.SIGINT)), flush=True)


def get():
    signal.raise_signal(signal.SIGINT)
    for _ in range(100):  # let a pending Python handler run inside the callback
        pass
    return "returned"


try:
    supplier = jpype.JProxy("java.util.function.Supplier", dict={"get": get})
    print("RESULT value", jpype.JClass("java.util.Optional").empty().orElseGet(supplier), flush=True)
except BaseException as exc:  # noqa: B036
    print("RESULT raised", type(exc).__name__, flush=True)
