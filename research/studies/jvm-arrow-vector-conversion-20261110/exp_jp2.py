"""exp_jp2.py TREE MODE: JPype and numpy and tracemalloc alone, no insert_arrow (REMOVE WHEN: the py311 crash is closed).
MODE tm: 3 cycles of tracemalloc.start(), 20 x (JArray(JFloat) of a 10,000 x 96 float32 array, FloatVectors$Matrix, Matrix.row), tracemalloc.stop(), one SQL command.
MODE tmnostop: the same, but tracemalloc is started once and never stopped. MODE plain: no tracemalloc at all.
"""

import os
import sys
import tempfile

sys.dont_write_bytecode = True
tree, mode = os.path.abspath(sys.argv[1]), sys.argv[2]
sys.path.insert(0, tree)
import numpy as np  # noqa: E402

import arcadedb as a  # noqa: E402

n, dim = 10_000, 96
arr = ((np.arange(n * dim, dtype=np.int64) % 1000).astype(np.float32) / np.float32(1000.0)).reshape(n, dim)
db = a.create_database(os.path.join(tempfile.mkdtemp(prefix="exp_jp2_", dir=os.path.expanduser("~/build-scratch/wt-vecconv-work")), "db"))
import jpype  # noqa: E402

Matrix = jpype.JClass("com.arcadedb.python.FloatVectors$Matrix")
db.command("sql", "CREATE VERTEX TYPE Warm")
import tracemalloc  # noqa: E402

for k in range(3):
    if mode != "plain":
        tracemalloc.start()
    for _ in range(20):
        jarr = jpype.JArray(jpype.JFloat)(np.ascontiguousarray(arr).reshape(-1))
        m = Matrix(jarr, dim)
        assert len(m.row(7)) == dim
        del jarr, m
    if mode == "tm":
        tracemalloc.stop()
    db.command("sql", f"CREATE VERTEX TYPE Post{k}")
print("EXPJP2 ok python", sys.version.split()[0], "mode", mode, flush=True)
os._exit(0)
