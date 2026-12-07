#!/usr/bin/env python3
"""Part 2, cross-model lane: the two read paths through OUR ArcadeDB adapter with hops and k varied.

Runs INSIDE an ArcadeDB bindings image with e2_hybrid.py (git archive HEAD copy
at /work). The catalogue is the lane's own generator (gen_data, SEED) at
E2_PRODUCTS products, loaded by ArcadeE2.build (vertices, RELATED edges, the
pid index, the LSM_VECTOR index). Then, per start product and query vector:

  filtered search, do_filtered (the adapter's engine_neighbourhood traversal and
  _rank_candidates, vector.l2Distance over the candidate set, the PRE-filter the
  re-pin runs) at FILTER_HOPS 1..4 and K 1/10/50, against numpy brute force over
  the harness's own neighbourhood (exact: ranked list and set);
  retrieval, do_retrieval: the one-hop documents against the generated edges.

    E2_PRODUCTS=20000 python /scripts/e2_diff.py /out/e2_diff_<arm>.json
"""
import json
import os
import random
import sys
import time

sys.path.insert(0, "/work")
import e2_hybrid as e  # noqa: E402

OUT = sys.argv[1]
T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:7.1f}s]", *a, flush=True)


def main():
    vecs, edges, queries = e.gen_data()
    b = e.ArcadeE2()
    import jpype
    res = {"engine": str(jpype.JClass("com.arcadedb.Constants").getVersion()), "products": e.PRODUCTS,
           "edges": len(edges), "filtered": {}, "retrieval": {}}
    log("engine", res["engine"])
    b.build(vecs, edges)
    log("built")
    adj = e.build_adjacency(edges, e.PRODUCTS)
    srng = random.Random(e.SEED + 7)
    starts = [srng.randrange(e.PRODUCTS) for _ in range(100)]
    for hops in (1, 2, 3, 4):
        for k in (1, 10, 50):
            e.FILTER_HOPS, e.K = hops, k
            exact = same_set = cand_ok = 0
            bad = []
            for i, sp in enumerate(starts):
                q = queries[i % len(queries)]
                got, cands = e.do_filtered(b, q, sp)
                hood = e.neighbourhood(adj, sp, hops)
                want = e.brute_topk(vecs, q, k, hood)
                cand_ok += sorted(int(x) for x in cands) == hood
                exact += [int(x) for x in got] == want
                same_set += set(int(x) for x in got) == set(want)
                if set(int(x) for x in got) != set(want) and len(bad) < 5:
                    bad.append({"start": sp, "got": got, "want": want, "n_cand": len(hood)})
            res["filtered"][f"h{hops}_k{k}"] = {"n": len(starts), "candset_match": cand_ok, "exact_order": exact,
                                                 "same_set": same_set, "examples": bad}
            log("filtered", hops, k, res["filtered"][f"h{hops}_k{k}"]["candset_match"], exact, same_set)
    e.K = 10
    ok = 0
    bad = []
    for i, sp in enumerate(starts):
        pids, docs = e.do_retrieval(b, queries[i % len(queries)], sp)
        got = sorted((int(d["pid"]), d["views"]) for d in docs)
        want = sorted((p, 0) for p in set(adj[sp]))
        ok += got == want
        if got != want and len(bad) < 5:
            bad.append({"start": sp, "got": got, "want": want})
    res["retrieval"] = {"n": len(starts), "docs_match": ok, "examples": bad}
    log("retrieval", ok)
    with open(OUT, "w") as f:
        json.dump(res, f, indent=1, default=str)
    b.close()
    os._exit(0)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        os._exit(1)
