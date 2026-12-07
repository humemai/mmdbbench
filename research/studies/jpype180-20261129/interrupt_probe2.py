"""As interrupt_probe.py, but Python's default SIGINT handler is registered again after the JVM start, as in the report."""
import signal
import sys

import jpype

mode = sys.argv[1]
kwargs = {} if mode == "default" else {"interrupt": mode == "True"}
jpype.startJVM("-Xmx256m", **kwargs)
signal.signal(signal.SIGINT, signal.default_int_handler)
print("python", sys.version.split()[0], "jpype", jpype.__version__, "interrupt", mode, flush=True)


def get():
    signal.raise_signal(signal.SIGINT)
    for _ in range(100):
        pass
    return "returned"


try:
    supplier = jpype.JProxy("java.util.function.Supplier", dict={"get": get})
    print("RESULT value", jpype.JClass("java.util.Optional").empty().orElseGet(supplier), flush=True)
except BaseException as exc:  # noqa: B036
    print("RESULT raised", type(exc).__name__, flush=True)
