"""Tiny untimed vector-search smoke of an installed NATIVE arcadedb wheel (usage: python -I vector_smoke.py OUT.json [LABEL]).

5000 random float32 vectors (128-d, seed 20261030), a cosine LSM vector index with quantization NONE (exact vectors, graph search), 20 random queries, top-10.
Prints and writes: per query the 10 ids, recall against a numpy brute-force cosine top-10, the provider env in force, the wheel's own labels. NOT a timing: wall
seconds are recorded only to notice a hang. The same script, seed and data run against the reference wheel and the Vector-API-on wheel; 05-verify.sh compares them.
Provider: ARCADEDB_VECTOR_PROVIDER (native | panama | default) is read by the image itself (ArcadeNative.java); unset = jvector chooses.
"""

import json
import os
import sys
import tempfile
import time

import numpy as np

import arcadedb

N, D, Q, K = 5000, 128, 20, 10
out_path = sys.argv[1]
label = sys.argv[2] if len(sys.argv) > 2 else ""
assert arcadedb.__backend__ == "native", arcadedb.__backend__

rng = np.random.default_rng(20261030)
x = rng.standard_normal((N, D)).astype(np.float32)
q = rng.standard_normal((Q, D)).astype(np.float32)


def unit(a):
    return a / np.linalg.norm(a, axis=1, keepdims=True)


truth = np.argsort(-(unit(q) @ unit(x).T), axis=1)[:, :K]

t0 = time.perf_counter()
with tempfile.TemporaryDirectory() as d:
    with arcadedb.create_database(os.path.join(d, "vs")) as db:
        db.command("sql", "CREATE VERTEX TYPE Doc")
        db.command("sql", "CREATE PROPERTY Doc.id INTEGER")
        db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS")
        index = db.create_vector_index(
            "Doc", "embedding", dimensions=D, id_property="id", distance_function="cosine", quantization="NONE"
        )
        with db.transaction():
            for i in range(N):
                db.command("sql", "INSERT INTO Doc SET id = ?, embedding = ?", i, x[i].tolist())
        found = []
        for j in range(Q):
            res = index.find_nearest(q[j].tolist(), k=K)
            found.append([int(rec.get("id")) for rec, _score in res])
wall = time.perf_counter() - t0

hits = [len(set(found[j]) & set(truth[j].tolist())) for j in range(Q)]
assert all(len(f) == K for f in found), [len(f) for f in found]
recall = sum(hits) / (Q * K)
doc = {
    "label": label,
    "wheel": {"version": arcadedb.__version__, "engine": arcadedb.ENGINE_VERSION, "native_image_label": arcadedb.NATIVE_IMAGE},
    "provider_env": os.environ.get("ARCADEDB_VECTOR_PROVIDER", ""),
    "n": N, "dim": D, "queries": Q, "k": K,
    "recall_vs_bruteforce": recall,
    "found": found,
    "truth": truth.tolist(),
    "wall_s_hang_check_only": round(wall, 1),
}
with open(out_path, "w") as f:
    json.dump(doc, f)
print(f"VECTOR-SMOKE {label} provider_env={doc['provider_env']!r} recall={recall:.3f} wall={wall:.1f}s native_image_label={arcadedb.NATIVE_IMAGE!r}")
