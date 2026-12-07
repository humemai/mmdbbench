"""mkdata.py DIR768 DIR1536: a tiny made-up input set for a dry run: unit rows, the 768-d file being the renormalised first 768 columns of the 1536-d one."""
import os
import sys

import numpy as np

d768, d1536 = sys.argv[1], sys.argv[2]
os.makedirs(d768, exist_ok=True)
os.makedirs(d1536, exist_ok=True)
rng = np.random.default_rng(1)
w = rng.standard_normal((1200, 1536))
w /= np.linalg.norm(w, axis=1, keepdims=True)
t = w[:, :768] / np.linalg.norm(w[:, :768], axis=1, keepdims=True)
np.save(f"{d1536}/base.npy", w.astype(np.float32))
np.save(f"{d768}/base.npy", t[:600].astype(np.float32))
np.save(f"{d768}/q.npy", t[1000:1040].astype(np.float32))
