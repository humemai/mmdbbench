#!/usr/bin/env python3
"""prep_check.py KIT SCRATCH: runs prep.py on a tiny made-up L2 set and checks the written files against a plain full sort."""
import subprocess
import sys
from pathlib import Path

import numpy as np

kit, root = Path(sys.argv[1]), Path(sys.argv[2])
src, out = root / "l2", root / "out"
src.mkdir(parents=True)
rng = np.random.default_rng(7)
rng.integers(1, 200, (3000, 8)).astype("<f4").tofile(src / "vectors.f32")
rng.integers(1, 200, (20, 8)).astype("<f4").tofile(src / "queries.f32")
(src / "meta.properties").write_text("format=1\ndim=8\ncount=3000\nqueries=20\ntruth-k=10\nmetric=l2\n")
subprocess.run([sys.executable, "-B", str(kit / "prep.py"), str(src), str(out), "1000", "3000"], check=True)
for name, count in (("sift128cos-1k", 1000), ("sift128cos-3k", 3000)):
    v = np.fromfile(out / name / "vectors.f32", dtype="<f4").reshape(count, 8)
    q = np.fromfile(out / name / "queries.f32", dtype="<f4").reshape(20, 8)
    t = np.fromfile(out / name / "truth.i32", dtype="<i4").reshape(20, 10)
    assert np.allclose(np.linalg.norm(v, axis=1), 1, atol=1e-5) and np.allclose(np.linalg.norm(q, axis=1), 1, atol=1e-5)
    s = q.astype(np.float64) @ v.astype(np.float64).T
    want = np.argsort(-s, axis=1, kind="stable")[:, :10]
    assert np.array_equal(t, want), name
    assert f"count={count}\n" in (out / name / "meta.properties").read_text()
print("prep.py: unit length and exact top 10 agree with a full sort")
