"""REMOVE WHEN: the bulk-update-delete-ab-laptop study is finished. bulk_gen.py: the closed-form generator of the template rows, shared by tpl_build.py (builds the template) and bulk_ab.py (expected state).
Row i of type T (0 <= i < N): id = i (INTEGER, UNIQUE index), g = group 0..99 (INTEGER, NOTUNIQUE index; g[i] = permutation[i] % 100 of numpy default_rng(5), so every group holds N/100 rows, scattered over the ids), and six payload properties:
v INTEGER = (i*7) % 1000003 (the property the update arms change), w DOUBLE = ((i*37) % 10007)/7, s1 STRING = 'name-<i>', s2 STRING = 'payload-<i>-' + 'x' * (i % 40), n1 INTEGER = i % 1000, n2 INTEGER = (i*13) % 100003."""
import numpy as np
PROPS = [("id", "INTEGER"), ("g", "INTEGER"), ("v", "INTEGER"), ("w", "DOUBLE"), ("s1", "STRING"), ("s2", "STRING"), ("n1", "INTEGER"), ("n2", "INTEGER")]
def groups(n): return (np.random.default_rng(5).permutation(n) % 100).astype(np.int64)
def v0(n): return (np.arange(n, dtype=np.int64) * 7) % 1000003
def row(i, g):  # one full record as a dict (i python int, g the group array)
    return {"id": i, "g": int(g[i]), "v": (i * 7) % 1000003, "w": ((i * 37) % 10007) / 7.0, "s1": "name-%d" % i, "s2": "payload-%d-%s" % (i, "x" * (i % 40)), "n1": i % 1000, "n2": (i * 13) % 100003}
def slice_rows(lo, hi, g):
    ids = np.arange(lo, hi, dtype=np.int64); idl = ids.tolist()
    cols = {"id": idl, "g": g[lo:hi].tolist(), "v": ((ids * 7) % 1000003).tolist(), "w": (((ids * 37) % 10007) / 7.0).tolist(), "s1": ["name-%d" % k for k in idl],
            "s2": ["payload-%d-%s" % (k, "x" * (k % 40)) for k in idl], "n1": (ids % 1000).tolist(), "n2": ((ids * 13) % 100003).tolist()}
    names = list(cols)
    return [dict(zip(names, r)) for r in zip(*(cols[n] for n in names))]
