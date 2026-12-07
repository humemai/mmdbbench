"""W3: mixed. Brute-force top-k dot-product search over rows x dim float32 vectors with numpy (one BLAS thread). One query per operation. Unit: queries."""
import numpy as np

import lcommon

cfg = lcommon.parse_args([("rows", 200000, int), ("dim", 768, int), ("topk", 10, int), ("seed", 20261204, int)])
rng = np.random.default_rng(cfg["seed"])
mat = rng.standard_normal((cfg["rows"], cfg["dim"]), dtype=np.float32)
qs = rng.standard_normal((64, cfg["dim"]), dtype=np.float32)
k = cfg["topk"]
state = [0]
sink = [0]


def op():
    q = qs[state[0] & 63]
    state[0] += 1
    s = mat @ q
    idx = np.argpartition(s, -k)[-k:]
    top = idx[np.argsort(s[idx])[::-1]]
    sink[0] ^= int(top[0])


lcommon.run(cfg, "w3", op, 1, "queries", {"rows": cfg["rows"], "dim": cfg["dim"], "topk": k})
