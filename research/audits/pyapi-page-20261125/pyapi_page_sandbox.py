"""Run one Python file in the fitness harness's sandbox with the wheel of a cell (a fresh directory, no network): pyapi_page_sandbox.py CELL FILE"""
import os
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
FIT = os.path.join(os.path.dirname(HERE), "pyapi-fitness-20261125")
sys.path.insert(0, FIT)
import pyapi_sandbox as X  # noqa: E402

if __name__ == "__main__":
    cell, src = sys.argv[1], sys.argv[2]
    os.makedirs(X.WORK, exist_ok=True)
    d = tempfile.mkdtemp(prefix="page-", dir=X.WORK)
    shutil.copy(src, os.path.join(d, "attempt.py"))
    os.sched_setaffinity(0, {12, 13, 14, 15})
    os.nice(19 - os.nice(0))
    r = X.run_sandboxed(cell, d, ["attempt.py"])
    shutil.rmtree(d, ignore_errors=True)
    sys.stdout.write(r["stdout"])
    if r["rc"] != 0:
        sys.stdout.write(r["stderr"][-2000:])
    sys.exit(r["rc"])
