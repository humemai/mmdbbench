"""JPype only. No signal, no thread, no timing: a Python callable that a Java method calls
raises an exception that CPython 3.11 holds as a bare type (no instance yet).

Usage: python repro_min.py CASE
  stopiteration  next() on an exhausted iterator, in a proxy
  ctrl_c         signal.raise_signal(SIGINT) in a proxy (what Ctrl-C does there)
  classinit      no proxy: Ctrl-C while JPype builds a class wrapper
  raise_stmt     control: a plain `raise` statement in a proxy
"""

import signal
import sys

import jpype

CASE = sys.argv[1]
jpype.startJVM("-Xmx256m", interrupt=False)
signal.signal(signal.SIGINT, signal.default_int_handler)
print("python", sys.version.split()[0], "jpype", jpype.__version__, flush=True)


def get():
    if CASE == "stopiteration":
        next(iter([]))
    elif CASE == "ctrl_c":
        signal.raise_signal(signal.SIGINT)
    else:
        raise KeyError("plain raise")


try:
    if CASE == "classinit":

        @jpype.JImplementationFor("java.util.zip.CRC32")
        class _CRC32:
            @classmethod
            def __jclass_init__(cls, jcls):
                signal.raise_signal(signal.SIGINT)

        jpype.JClass("java.util.zip.CRC32")
    else:
        supplier = jpype.JProxy("java.util.function.Supplier", dict={"get": get})
        jpype.JClass("java.util.Optional").empty().orElseGet(supplier)
    print("RESULT returned", flush=True)
except BaseException as exc:  # noqa: B036 - which type arrives is the point
    print("RESULT raised", type(exc).__name__, flush=True)
