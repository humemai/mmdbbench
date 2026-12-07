"""JPype only, no proxy: the same bare exception inside an ordinary Python-to-Java call."""
import signal
import sys

import jpype

CASE = sys.argv[1]
jpype.startJVM("-Xmx256m", interrupt=False)
signal.signal(signal.SIGINT, signal.default_int_handler)


class Number:
    def __index__(self):
        if CASE == "ctrl_c":
            signal.raise_signal(signal.SIGINT)
        else:
            next(iter([]))
        return 1

    __int__ = __index__


try:
    jpype.JClass("java.lang.Math").abs(jpype.JInt(Number()))
    print("RESULT returned", flush=True)
except BaseException as exc:  # noqa: B036
    print("RESULT raised", type(exc).__name__, flush=True)
