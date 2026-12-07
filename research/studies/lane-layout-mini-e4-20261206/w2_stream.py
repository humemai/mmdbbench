"""W2: memory-bandwidth bound. Streaming sum over a large float64 array (far above the L3), one chunk per operation. Unit: bytes (reported as GB/s)."""
import numpy as np

import lcommon

cfg = lcommon.parse_args([("mib", 1024, int), ("chunk_mib", 32, int)])
n = cfg["mib"] * 1024 * 1024 // 8
chunk = cfg["chunk_mib"] * 1024 * 1024 // 8
arr = np.full(n, 1.0, dtype=np.float64)
nchunks = max(1, n // chunk)
state = [0]
sink = [0.0]


def op():
    i = state[0] % nchunks
    state[0] += 1
    sink[0] += float(arr[i * chunk:(i + 1) * chunk].sum())


lcommon.run(cfg, "w2", op, chunk * 8, "bytes", {"mib": cfg["mib"], "chunk_mib": cfg["chunk_mib"]})
