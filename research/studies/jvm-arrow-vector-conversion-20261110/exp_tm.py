"""exp_tm.py TREE MODE: one 10,000 x 96 insert_arrow of a vector column into a vertex type, with or without tracemalloc (REMOVE WHEN: the py311 crash is closed).
MODE plain: no tracemalloc. MODE tm: tracemalloc.start() around the measured call, as the heap test did.
Env EXP_OLD_ROUTE=1: the matrix route off (dataframe._float32_matrix returns None: the old to_pylist route) in a tree that has it.
Env EXP_REPEAT=N: N measured batches (default 3). Prints one line EXP ok ... or dies where the interpreter dies (run with -X faulthandler).
"""

import os
import sys
import tempfile

sys.dont_write_bytecode = True
tree, mode = os.path.abspath(sys.argv[1]), sys.argv[2]
sys.path.insert(0, tree)
import numpy as np  # noqa: E402
import pyarrow as pa  # noqa: E402

import arcadedb as a  # noqa: E402
from arcadedb import dataframe  # noqa: E402

assert os.path.abspath(a.__file__).startswith(tree + os.sep)
if os.environ.get("EXP_OLD_ROUTE") == "1":
    dataframe._float32_matrix = lambda pa, chunk: None
n, dim = 10_000, 96
r = np.arange(n, dtype=np.int64)
mat = (((r[:, None] * 257 + np.arange(dim)[None, :] * 17) % 1000).astype(np.float32)) / np.float32(1000.0)
table = pa.table({"vid": pa.array(r, pa.int32()), "embedding": pa.FixedSizeListArray.from_arrays(pa.array(mat.reshape(-1), pa.float32()), dim)})
db = a.create_database(os.path.join(tempfile.mkdtemp(prefix="exp_tm_", dir=os.path.expanduser("~/build-scratch/wt-vecconv-work")), "db"))
for t in ("Vec", "Twin"):
    db.command("sql", f"CREATE VERTEX TYPE {t}")
    db.command("sql", f"CREATE PROPERTY {t}.vid INTEGER")
    db.command("sql", f"CREATE PROPERTY {t}.embedding ARRAY_OF_FLOATS")
assert db.insert_arrow("Twin", table.slice(0, 500)) == 500
peaks = []
for k in range(int(os.environ.get("EXP_REPEAT", "3"))):
    t = f"Vec{k}"
    db.command("sql", f"CREATE VERTEX TYPE {t}")
    db.command("sql", f"CREATE PROPERTY {t}.vid INTEGER")
    db.command("sql", f"CREATE PROPERTY {t}.embedding ARRAY_OF_FLOATS")
    if mode == "tm":
        import tracemalloc

        tracemalloc.start()
        tracemalloc.reset_peak()
        base = tracemalloc.get_traced_memory()[0]
    assert db.insert_arrow(t, table, batch_size=n) == n
    if mode == "tm":
        peaks.append(round((tracemalloc.get_traced_memory()[1] - base) / 1048576, 2))
        if os.environ.get("EXP_NOSTOP") != "1":  # EXP_NOSTOP=1: tracemalloc stays on to the end of the process
            tracemalloc.stop()
print("EXP ok", "python", sys.version.split()[0], "mode", mode, "old_route", os.environ.get("EXP_OLD_ROUTE") == "1", "version", a.__version__, "peaks_mib", peaks, flush=True)
os._exit(0)
