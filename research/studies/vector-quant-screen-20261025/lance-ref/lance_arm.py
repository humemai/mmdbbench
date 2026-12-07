#!/usr/bin/env python3
"""lance_arm.py --dir CELLDIR --dataset NAME --sim EUCLIDEAN|COSINE --arm ARM --work WORKDIR

LanceDB REFERENCE arm of the vector quantization screen (information only, untimed). One process per arm, so VmHWM is per arm.
ARM = flat | pq:S | rq:B | sq | hnswsq | hnswpq:S   (S = PQ sub-vectors of 8 bits, B = RaBitQ bits per dimension)
Prints `RESULT {json}` lines (same convention as the screen): phase build / mem / query. Truth = the screen's gt.npy (exact top-10, row ids)."""
import argparse, json, os, shutil, sys, time, warnings
import numpy as np, pyarrow as pa, lancedb
from lancedb.index import IvfFlat, IvfHnswPq, IvfHnswSq, IvfPq, IvfRq, IvfSq

warnings.filterwarnings("ignore")
M, EFC = 32, 100                                  # the screen's graph parameters (Lance's `m` is NOT the same unit as jvector's M; nominal match)
NPROBES = [1, 5, 10, 20, 50, 100]                 # IVF families
EFS = [10, 20, 50, 100, 200, 400]                 # HNSW families (the screen's efSearch grid plus 10 = k)
REFINE = [None, 5, 10]                            # refine_factor None = no re-rank; 5 / 10 = the screen's rerank R


def hwm():
    for l in open("/proc/self/status"):
        if l.startswith("VmHWM:"): return int(l.split()[1]) * 1024


def du(p):
    return sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(p) for f in fs) if os.path.isdir(p) else 0


def emit(d):
    print("RESULT " + json.dumps(d, default=str), flush=True)


ap = argparse.ArgumentParser()
for k in ("dir", "dataset", "sim", "arm", "work"): ap.add_argument("--" + k, required=True)
a = ap.parse_args()
base = np.load(os.path.join(a.dir, "base.npy")).astype(np.float32, copy=False)
Q = np.load(os.path.join(a.dir, "q.npy")).astype(np.float32, copy=False)
gt = np.load(os.path.join(a.dir, "gt.npy"))
Q, gt = Q[:int(os.environ.get("NQ", len(Q)))], gt[:int(os.environ.get("NQ", len(Q)))]   # NQ only for smokes
n, dim = base.shape
metric = "l2" if a.sim == "EUCLIDEAN" else "cosine"
kind, _, par = a.arm.partition(":")
par = int(par) if par else None
if kind == "flat": cfg, nominal, ivf = IvfFlat(distance_type=metric), 4 * dim, True
elif kind == "pq": cfg, nominal, ivf = IvfPq(distance_type=metric, num_sub_vectors=par, num_bits=8), par, True
elif kind == "rq": cfg, nominal, ivf = IvfRq(distance_type=metric, num_bits=par), dim * par / 8, True
elif kind == "sq": cfg, nominal, ivf = IvfSq(distance_type=metric), dim, True
elif kind == "hnswsq": cfg, nominal, ivf = IvfHnswSq(distance_type=metric, num_partitions=1, m=M, ef_construction=EFC), dim, False
elif kind == "hnswpq": cfg, nominal, ivf = IvfHnswPq(distance_type=metric, num_partitions=1, num_sub_vectors=par, num_bits=8, m=M, ef_construction=EFC), par, False
else: sys.exit("unknown arm " + a.arm)
common = dict(engine="lancedb", lancedb=lancedb.__version__, dataset=a.dataset, n=n, dim=dim, arm=a.arm, metric=metric)

shutil.rmtree(a.work, ignore_errors=True); os.makedirs(a.work)
db = lancedb.connect(a.work)
tbl = db.create_table("t", pa.table({"id": pa.array(range(n), type=pa.int64()),
                                     "vector": pa.FixedSizeListArray.from_arrays(pa.array(base.ravel(), type=pa.float32()), dim)}))
hwm_data = hwm()
t0 = time.perf_counter()
try:
    tbl.create_index("vector", config=cfg)
except Exception as e:
    emit(dict(common, phase="fail", error=repr(e)[:500])); sys.exit(0)
build_s = time.perf_counter() - t0
hwm_index = hwm()
ix = [i for i in tbl.list_indices() if "vector" in list(getattr(i, "columns", None) or [])]
stats = repr(tbl.index_stats(ix[0].name)) if ix else None
tdir = os.path.join(a.work, "t.lance")
emit(dict(common, phase="build", build_s=round(build_s, 2), index_bytes=du(os.path.join(tdir, "_indices")), data_bytes=du(os.path.join(tdir, "data")),
          nominal_code_bytes_per_vec=nominal, index_stats=stats, index_details=str(getattr(ix[0], "index_details", None)) if ix else None,
          vmhwm_after_table=hwm_data, vmhwm_after_index=hwm_index))


def search(qv, nprobes, ef, refine):
    b = tbl.search(qv)
    b = b.distance_type(metric) if hasattr(b, "distance_type") else b.metric(metric)
    b = b.nprobes(nprobes) if nprobes else b
    if ef: b = b.ef(ef)
    if refine: b = b.refine_factor(refine)
    return b.select(["id"]).limit(10).to_arrow().column("id").to_pylist()


grid = [(p, None, r) for p in NPROBES for r in REFINE] if ivf else sorted({(1, max(e, 10 * (r or 1)), r) for e in EFS for r in REFINE}, key=lambda t: (t[2] or 0, t[1]))   # Lance: ef >= k = 10 * refine_factor (the screen's rerankK = max(10R, E))
for p, e, r in grid:
    t1 = time.perf_counter(); hit = 0
    for qi in range(len(Q)):
        hit += len(set(search(Q[qi], p, e, r)) & set(int(x) for x in gt[qi][:10]))
    emit(dict(common, phase="query", nprobes=p, ef=e, refine=r or 0, recall10=round(hit / (10 * len(Q)), 4), query_wall_s_info=round(time.perf_counter() - t1, 2)))
emit(dict(common, phase="mem", vmhwm_after_query=hwm(), vmhwm_after_index=hwm_index, vmhwm_after_table=hwm_data))
print("ARMDONE", flush=True)
