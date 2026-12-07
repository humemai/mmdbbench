import sys, math
import numpy as np
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *
from arcadedb_embedded import to_java_float_array
jvm()
def tolist(a): return [float(x) for x in a]
base = np.arange(12, dtype=np.float64) / 7
cases = {
 "f64": base, "f32": base.astype(np.float32), "f16": base.astype(np.float16), "i64": np.arange(12), "i8": np.arange(12, dtype=np.int8),
 "u64 big": np.array([2**63 + 5, 1], dtype=np.uint64), "bool": np.array([True, False, True]), "strided f64": base[::2], "strided f32": base.astype(np.float32)[::3],
 "reversed": base[::-1], "f64 big-endian": base.astype(">f8"), "f32 big-endian": base.astype(">f4"), "fortran 2d col": np.asfortranarray(base.reshape(3, 4))[:, 1],
 "slice 2d row": base.reshape(3, 4)[1], "slice 2d col": base.reshape(3, 4)[:, 1], "nan/inf": np.array([np.nan, np.inf, -np.inf, 0.0, -0.0]),
 "f64 overflow float": np.array([1e300, -1e300, 1e-300]), "empty": np.array([]), "0-d": np.array(1.5), "2d": base.reshape(3, 4),
 "list": list(base), "tuple": tuple(base), "range": range(5), "generator": (x for x in range(3)), "list of np.float32": [np.float32(0.5), np.float32(1.5)],
 "memoryview": memoryview(base), "bytes-ish array('f')": __import__("array").array("f", [0.5, 1.5]),
}
for name, v in cases.items():
    try:
        got = list(to_java_float_array(v)) if not hasattr(v, "__next__") else list(to_java_float_array(v))
        got = [float(x) for x in got]
    except Exception as e:
        got = f"{type(e).__name__}: {str(e)[:70]}"
    try:
        src = list(v) if not isinstance(v, np.ndarray) else v.tolist()
        if isinstance(src, float): src = [src]
        want = [float(np.float32(x)) for x in np.ravel(src)] if not isinstance(src, str) else None
    except Exception as e:
        want = f"{type(e).__name__}"
    ok = got == want or (isinstance(got, list) and isinstance(want, list) and len(got) == len(want) and all((math.isnan(a) and math.isnan(b)) or a == b for a, b in zip(got, want)))
    print(f"{'ok  ' if ok else 'DIFF'} {name:22s} got={str(got)[:70]} want={str(want)[:70] if not ok else ''}")
