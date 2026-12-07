"""exp_jp.py TREE MODE SRC: JPype and numpy and tracemalloc alone, no insert_arrow (REMOVE WHEN: the py311 crash is closed).
MODE plain | tm (tracemalloc.start() before the conversions, stop() after). SRC np (a fresh float32 array) | arrow (a float32 view of an Arrow buffer, as _float32_matrix returns).
Does what core._column_to_java does for a 2-D float32 column: jpype.JArray(jpype.JFloat)(flat array), then FloatVectors$Matrix(array, dim) and Matrix.row(i); then one SQL command.
"""

import os
import sys
import tempfile

sys.dont_write_bytecode = True
tree, mode, src = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3]
sys.path.insert(0, tree)
import numpy as np  # noqa: E402
import pyarrow as pa  # noqa: E402

import arcadedb as a  # noqa: E402

n, dim = 10_000, 96
flat = (np.arange(n * dim, dtype=np.int64) % 1000).astype(np.float32) / np.float32(1000.0)
if src == "arrow":
    arr = pa.FixedSizeListArray.from_arrays(pa.array(flat, pa.float32()), dim).flatten().to_numpy(zero_copy_only=False).reshape(n, dim)
else:
    arr = flat.reshape(n, dim)
db = a.create_database(os.path.join(tempfile.mkdtemp(prefix="exp_jp_", dir=os.path.expanduser("~/build-scratch/wt-vecconv-work")), "db"))
import jpype  # noqa: E402

Matrix = jpype.JClass("com.arcadedb.python.FloatVectors$Matrix")
db.command("sql", "CREATE VERTEX TYPE Warm")
if mode == "tm":
    import tracemalloc

    tracemalloc.start()
for k in range(20):
    jarr = jpype.JArray(jpype.JFloat)(np.ascontiguousarray(arr).reshape(-1))
    m = Matrix(jarr, dim)
    assert len(m.row(7)) == dim
    del jarr, m
if mode == "tm":
    tracemalloc.stop()
db.command("sql", "CREATE VERTEX TYPE Post")
print("EXPJP ok python", sys.version.split()[0], "mode", mode, "src", src, flush=True)
os._exit(0)
