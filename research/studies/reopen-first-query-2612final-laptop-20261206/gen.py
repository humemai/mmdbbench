"""gen.py: the shapes, seeds and generators of the reopen study, shared by tmpl.py (builds the template databases) and cell.py (checks every
answer against them). The values are those of shapes.py of the study of 2026-10-26, unchanged. No numpy import at module level: cell.py must
not import it. SCALE (1 in a timed run; 50 in the rehearsal; 100 in a dry run) divides every size."""
import os
import random

SCALE = max(1, int(os.environ.get("SCALE", "1")))


def sz(n, lo=1000):
    return max(lo, n // SCALE)


D1_N = sz(100_000)                       # D1: 100k documents D(k UNIQUE, v = 7k, s)
D2_N = sz(1_000_000)
G_MOD = 1000                             # D2: 1M documents, UNIQUE index on k and NOTUNIQUE index on g = k % 1000
D3_NV = sz(100_000)
D3_DEG = 5
D3_NE = D3_NV * D3_DEG                   # D3: 100k vertices V(id UNIQUE), 500k edges E: vertex i -> tgt(i, j) for j in 0..4
D4_N = sz(100_000)
D4_DIM = 768
D4_DOCS = sz(100_000)
D4_K = 10
D4_SEED = 20261026                       # D4: Chunk(id, embedding 768-d unit vectors) + LSM_VECTOR COSINE index (SQL defaults) + D(k UNIQUE, v, s)
NQ = 100
N_PROBE = NQ + 1                         # the first query plus 100 further ones


def tgt(i, j, nv):
    return (i * 17 + j * 7919 + 1 + j * j) % nv


def keys(n, seed):
    rng = random.Random(seed)
    return [rng.randrange(n) for _ in range(N_PROBE)]


def probe_ids(n):
    return random.Random(7).sample(range(n), N_PROBE)


def vec_chunk(c, dim=D4_DIM):
    """Build time only (numpy): the 1000 unit vectors of chunk c; vector i is row i % 1000 of chunk i // 1000."""
    import numpy as np
    m = np.random.default_rng([D4_SEED, c]).standard_normal((1000, dim)).astype(np.float32)
    m /= np.linalg.norm(m, axis=1, keepdims=True)
    return m
