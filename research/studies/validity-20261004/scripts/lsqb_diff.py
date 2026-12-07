#!/usr/bin/env python3
"""Part 2, graph analytics: LSQB's nine published Cypher texts through OUR ArcadeDB adapter on a capped SF1 slice.

Runs INSIDE an ArcadeDB bindings image. The corpus is the lane's own full-network
loader (ldbc_snb.MessageCorpus) under its smoke caps, BENCH_GRAPH_PERSON_LIMIT
and BENCH_GRAPH_MSG_LIMIT (the mechanism the laptop skeleton used), loaded by the
published adapter: ArcadeGraphEmbedded.build (persons + KNOWS), build_messages
(the message half, Message as the supertype of Post and Comment), then the nine
graph_common.LSQB_QUERIES texts, once without and once with the Graph
Analytical View post_build creates. lsqb_ref.py answers the same nine in DuckDB
on the same slice.

    BENCH_GRAPH_PERSON_LIMIT=1500 BENCH_GRAPH_MSG_LIMIT=20000 python /scripts/lsqb_diff.py /out/lsqb_<cfg>_<arm>.json
"""
import json
import os
import sys
import time

sys.path.insert(0, "/work")
os.environ.setdefault("BENCH_GRAPH_SOURCE", "ldbc")
os.environ.setdefault("BENCH_GRAPH_DATA", "/data/ldbc")
import graph_common  # noqa: E402
import l2_graph  # noqa: E402
import ldbc_snb  # noqa: E402

OUT = sys.argv[1]
SCALE = "sf1full"
T0 = time.time()
res = {"person_limit": ldbc_snb.PERSON_LIMIT, "msg_limit": ldbc_snb.MSG_LIMIT, "lsqb": {}, "timing": {}}
SKIP = set(os.environ.get("LSQB_SKIP", "").split(",")) - {""}


def log(*a):
    print(f"[{time.time() - T0:7.1f}s]", *a, flush=True)


def flush():
    with open(OUT, "w") as f:
        json.dump(res, f, default=str)


l2_graph.gen_persons = lambda _n: ldbc_snb.gen_persons(SCALE)
l2_graph.gen_edges = lambda _n: ldbc_snb.gen_edges(SCALE)


def main():
    ad = l2_graph.ADAPTERS["arcadedb_graph_embedded"]()
    ad._scale = SCALE
    ad._load_messages = True
    ad.connect()
    import jpype
    res["engine"] = str(jpype.JClass("com.arcadedb.Constants").getVersion())
    log("engine", res["engine"], res["person_limit"], res["msg_limit"])
    t = time.time()
    ad.build(ldbc_snb.SCALE_PERSONS[SCALE])
    ad.build_messages()
    res["timing"]["build_s"] = round(time.time() - t, 1)
    res["msg_counts"] = getattr(ad, "msg_counts", None)
    counts = {}
    for lbl in ("Person", "Message", "Post", "Comment", "Forum", "Tag", "TagClass", "City", "Country"):
        counts[lbl] = ad.run_cypher(f"MATCH (n:{lbl}) RETURN count(n) AS n")[0]["n"]
    for rel in ("KNOWS",) + ad.MSG_EDGE_TYPES:
        counts[rel] = ad.run_cypher(f"MATCH ()-[r:{rel}]->() RETURN count(r) AS n")[0]["n"]
    res["counts"] = counts
    log("built", res["timing"]["build_s"], counts)
    flush()

    def run(tag):
        res["lsqb"][tag] = {}
        for q, text in graph_common.LSQB_QUERIES.items():
            if q in SKIP:
                continue
            t = time.time()
            try:
                res["lsqb"][tag][q] = ad.run_cypher(text)
            except Exception as e:  # noqa: BLE001
                res["lsqb"][tag][q] = {"error": f"{type(e).__name__}: {str(e)[:300]}"}
            res["timing"][f"{tag}_{q}_s"] = round(time.time() - t, 2)
            log(tag, q, res["lsqb"][tag][q], res["timing"][f"{tag}_{q}_s"])
            flush()

    run("nogav")
    ad.post_build("olap")
    run("gav")
    ad.close()
    os._exit(0)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        flush()
        os._exit(1)
