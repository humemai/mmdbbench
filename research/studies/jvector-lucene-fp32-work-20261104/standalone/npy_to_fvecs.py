"""npy_to_fvecs.py IN.npy OUT.fvecs [N]: write the first N rows (default all) of a 2-D float32 .npy as .fvecs (per vector: int32 dim, then dim float32, little endian).
Run: uv run --no-project --with numpy python npy_to_fvecs.py base.npy base.fvecs"""
import sys

import numpy as np

src, dst = sys.argv[1], sys.argv[2]
a = np.load(src, mmap_mode="r")
if a.ndim != 2 or a.dtype != np.float32:
    sys.exit("expected a 2-D float32 array, got %s %s" % (a.dtype, a.shape))
n = int(sys.argv[3]) if len(sys.argv) > 3 else a.shape[0]
n = min(n, a.shape[0])
d = a.shape[1]
with open(dst, "wb") as f:
    for i in range(0, n, 4096):
        c = np.ascontiguousarray(a[i:min(i + 4096, n)])
        out = np.empty((c.shape[0], d + 1), dtype="<i4")
        out[:, 0] = d
        out[:, 1:] = c.view("<i4")
        out.tofile(f)
print("wrote %d vectors of %d dimensions to %s" % (n, d, dst))
