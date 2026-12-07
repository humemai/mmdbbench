"""Ctrl-C (SIGINT) against arcadedb-jvm. Reduced from tests/test_python_function_interrupt.py.

Usage: python -X faulthandler sig_adb.py MODE
  udf        SIGINT while a query calls a Python function (the failing test)
  udf_nosig  the same query, no signal
  udf_raise  no signal: the Python function raises KeyboardInterrupt by itself
  udf_error  no signal: the Python function raises ValueError
  plain      SIGINT while a query without Python callbacks runs
  outside    SIGINT outside any query, database open
"""

import os
import signal
import sys
import tempfile
import threading
import time

import jpype
import numpy as np

import arcadedb

MODE = sys.argv[1]
DELAYS = (0.05, 0.09, 0.13, 0.17, 0.21, 0.25, 0.29, 0.33)


def main():
    with tempfile.TemporaryDirectory() as directory:
        db = arcadedb.create_database(os.path.join(directory, "db"))
        db.command("sql", "CREATE DOCUMENT TYPE T")
        db.insert_columns("T", {"n": np.arange(300_000, dtype=np.int64)})

        def plus_one(x):
            if MODE == "udf_raise" and x == 1000:
                raise KeyboardInterrupt
            if MODE == "udf_error" and x == 1000:
                raise ValueError("boom")
            return x + 1

        db.register_function("plus_one", plus_one)
        signal.signal(signal.SIGINT, signal.default_int_handler)
        interrupted = 0
        errors = 0
        for delay in DELAYS:
            timer = None
            if MODE in ("udf", "plain", "outside"):
                timer = threading.Timer(delay, os.kill, (os.getpid(), signal.SIGINT))
            try:
                try:
                    if timer:
                        timer.start()
                    if MODE.startswith("udf"):
                        db.query("sql", "SELECT sum(plus_one(n)) AS s FROM T").first()
                    elif MODE == "plain":
                        end = time.monotonic() + 0.5
                        while time.monotonic() < end:
                            db.query("sql", "SELECT sum(n + 1) AS s FROM T").first()
                    else:
                        end = time.monotonic() + 0.5
                        while time.monotonic() < end:
                            sum(range(1000))
                finally:
                    if timer:
                        timer.cancel()
                        timer.join()
                time.sleep(0.05)
            except KeyboardInterrupt:
                interrupted += 1
            except arcadedb.ArcadeDBError as exc:
                errors += 1
                if errors == 1:
                    print("first ArcadeDBError:", str(exc)[:200], flush=True)
            assert db.count_type("T") == 300_000
        db.close()
        print(
            f"DONE mode={MODE} python={sys.version.split()[0]} jpype={jpype.__version__} "
            f"interrupted={interrupted} errors={errors}",
            flush=True,
        )


main()
