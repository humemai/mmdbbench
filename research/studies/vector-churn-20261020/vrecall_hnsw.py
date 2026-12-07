# REMOVE WHEN: see VecRecall.java. uv run --no-project --with hnswlib --with numpy python vrecall-hnsw.py DATADIR N DIM
import sys, numpy as np, hnswlib
d, N, D = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]); tag = f"{d}/n{N}-d{D}-"
X = np.fromfile(tag + "vec.bin", dtype="<f4").reshape(N, D); Q = np.fromfile(tag + "q.bin", dtype="<f4").reshape(200, D)
T = [set(map(int, l.split())) for l in open(tag + "truth.txt")]
# ground-truth validation: numpy brute force in float64 vs the Java truth
d2 = ((Q[:, None, :].astype(np.float64) - X[None, :, :].astype(np.float64)) ** 2).sum(-1)
bf = np.argsort(d2, axis=1)[:, :10]
print("RESULT truth-check java-vs-numpy overlap@10", np.mean([len(set(map(int, bf[i])) & T[i]) / 10 for i in range(200)]))
for M, efc in [(8, 64), (16, 64), (16, 200), (32, 64), (32, 100)]:
    idx = hnswlib.Index(space="l2", dim=D); idx.init_index(max_elements=N, ef_construction=efc, M=M, random_seed=7); idx.set_num_threads(4); idx.add_items(X, np.arange(N))
    row = []
    for ef in [10, 64, 200, 400]:
        idx.set_ef(ef); lab, _ = idx.knn_query(Q, k=10); row.append("ef %d %.4f" % (ef, np.mean([len(set(map(int, lab[i])) & T[i]) / 10 for i in range(200)])))
    print(f"RESULT hnswlib n {N} dim {D} M {M} efc {efc}:", " | ".join(row))
