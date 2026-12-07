"""UNTIMED probe: what insert_arrow stores for the edge cases of a vector column on the JVM wheel (REMOVE WHEN: the fix is merged).
usage: python -I probe_vec.py TREE > out.json   (run it on the tree BEFORE and AFTER the fix; the two outputs must be equal)
"""

import json
import os
import sys
import tempfile

sys.dont_write_bytecode = True
tree = os.path.abspath(sys.argv[1])
sys.path.insert(0, tree)
import numpy as np  # noqa: E402
import pyarrow as pa  # noqa: E402

import arcadedb as a  # noqa: E402

assert os.path.abspath(a.__file__).startswith(tree + os.sep)
tmp = tempfile.mkdtemp(prefix="probe_vec_", dir=os.path.expanduser("~/build-scratch/wt-vecconv-work"))
db = a.create_database(os.path.join(tmp, "db"))
F32 = np.float32
SPECIAL = np.array([[-0.0, np.finfo(F32).max, np.finfo(F32).tiny, np.finfo(F32).smallest_subnormal, np.nan, np.inf, -np.inf, 16777217.0]], dtype=F32)
res = {}


def bits(v):
    return None if v is None else [int(x) for x in np.array(v, dtype=np.float64).astype(F32).view(np.uint32)]


def kinds(v):
    return None if v is None else type(v).__name__


def run(name, ddl, table, typ="VERTEX", read="embedding", batch_size=10_000):
    t = "T_" + name
    db.command("sql", f"CREATE {typ} TYPE {t}")
    db.command("sql", f"CREATE PROPERTY {t}.k INTEGER")
    for d in ddl:
        db.command("sql", d.replace("@T", t))
    out = {}
    try:
        out["returned"] = db.insert_arrow(t, table, batch_size=batch_size)
    except Exception as exc:  # the text is the point
        out["error"] = f"{type(exc).__name__}: {str(exc)[:300]}"
    rows = db.query("sql", f"SELECT k, {read} AS e FROM {t} ORDER BY k").to_list()
    out["rows"] = [[r["k"], kinds(r["e"]), None if r["e"] is None else [str(x) for x in np.array(r["e"], dtype=np.float64).tolist()], bits(r["e"])] for r in rows]
    res[name] = out


decl = ["CREATE PROPERTY @T.embedding ARRAY_OF_FLOATS"]
k2 = pa.array([0, 1], pa.int32())
run("fsl_special", decl, pa.table({"k": pa.array([0], pa.int32()), "embedding": pa.FixedSizeListArray.from_arrays(pa.array(SPECIAL.reshape(-1), pa.float32()), 8)}))
run("fsl_null_row", decl, pa.table({"k": pa.array([0, 1, 2], pa.int32()), "embedding": pa.array([[1.0, 2.0], None, [3.0, 4.0]], pa.list_(pa.float32(), 2))}))
run("list_null_row", decl, pa.table({"k": pa.array([0, 1, 2], pa.int32()), "embedding": pa.array([[1.0, 2.0], None, [3.0, 4.0]], pa.list_(pa.float32()))}))
run("list_null_elem", decl, pa.table({"k": k2, "embedding": pa.array([[1.0, None, 3.0], [4.0, 5.0, 6.0]], pa.list_(pa.float32()))}))
run("ragged", decl, pa.table({"k": pa.array([0, 1, 2], pa.int32()), "embedding": pa.array([[1.0, 2.0], [1.0, 2.0, 3.0], [4.0]], pa.list_(pa.float32()))}))
run("ragged_indexed", decl + ["CREATE INDEX ON @T (embedding) LSM_VECTOR METADATA {dimensions: 2, similarity: 'COSINE'}"], pa.table({"k": pa.array([0, 1], pa.int32()), "embedding": pa.array([[1.0, 2.0], [1.0, 2.0, 3.0]], pa.list_(pa.float32()))}))
run("f64_list", decl, pa.table({"k": pa.array([0], pa.int32()), "embedding": pa.array([[1e39, 1e-46, 16777217.0, float("nan"), float("inf"), -0.0, 0.1]], pa.list_(pa.float64()))}))
run("f16_list", decl, pa.table({"k": pa.array([0], pa.int32()), "embedding": pa.array([np.array([0.5, 1.5, -2.0], dtype=np.float16)], pa.list_(pa.float16()))}))
run("i64_list", decl, pa.table({"k": pa.array([0], pa.int32()), "embedding": pa.array([[16777217, 2**40, -3]], pa.list_(pa.int64()))}))
run("undeclared", [], pa.table({"k": pa.array([0, 1], pa.int32()), "embedding": pa.array([[1.5, 2.5], [3.5, 4.5]], pa.list_(pa.float32(), 2))}))
run("declared_list", ["CREATE PROPERTY @T.embedding LIST"], pa.table({"k": pa.array([0, 1], pa.int32()), "embedding": pa.array([[1.5, 2.5], [3.5, 4.5]], pa.list_(pa.float32(), 2))}))
run("empty_vectors", decl, pa.table({"k": k2, "embedding": pa.array([[], []], pa.list_(pa.float32()))}))
run("large_list", decl, pa.table({"k": k2, "embedding": pa.array([[1.5, 2.5], [3.5, 4.5]], pa.large_list(pa.float32()))}))
run("document_type", decl, pa.table({"k": k2, "embedding": pa.array([[1.5, 2.5], [3.5, 4.5]], pa.list_(pa.float32(), 2))}), typ="DOCUMENT")
sliced = pa.table({"k": pa.array(range(6), pa.int32()), "embedding": pa.FixedSizeListArray.from_arrays(pa.array(np.arange(12, dtype=F32)), 2)})
run("sliced_batches", decl, sliced.slice(1, 5))
idx2 = "CREATE INDEX ON @T (embedding) LSM_VECTOR METADATA {dimensions: 2, similarity: 'COSINE'}"
run("fsl_dim_mismatch_indexed", decl + [idx2], pa.table({"k": k2, "embedding": pa.FixedSizeListArray.from_arrays(pa.array(np.arange(6, dtype=F32)), 3)}))
run("fsl_dim_match_indexed", decl + [idx2], pa.table({"k": k2, "embedding": pa.FixedSizeListArray.from_arrays(pa.array(np.arange(4, dtype=F32)), 2)}))
run("fsl_batch_size_2", decl, pa.table({"k": pa.array(range(5), pa.int32()), "embedding": pa.FixedSizeListArray.from_arrays(pa.array(np.arange(15, dtype=F32)), 3)}), batch_size=2)
run("fsl_dim1", decl, pa.table({"k": k2, "embedding": pa.FixedSizeListArray.from_arrays(pa.array(np.array([7.0, 8.0], dtype=F32)), 1)}))
two = pa.table({"k": pa.array(range(3), pa.int32()), "embedding": pa.FixedSizeListArray.from_arrays(pa.array(np.arange(6, dtype=F32)), 2)})
two_b = pa.table({"k": pa.array(range(3, 5), pa.int32()), "embedding": pa.FixedSizeListArray.from_arrays(pa.array(np.arange(6, 10, dtype=F32)), 2)})
run("fsl_multichunk", decl, pa.concat_tables([two, two_b]), batch_size=4)
lst = pa.table({"k": pa.array(range(5), pa.int32()), "embedding": pa.array([[float(i), float(i) + 0.5] for i in range(5)], pa.list_(pa.float32()))})
run("list_sliced", decl, lst.slice(2, 3))
print("PROBE_JSON " + json.dumps(res, sort_keys=True), flush=True)
os._exit(0)
