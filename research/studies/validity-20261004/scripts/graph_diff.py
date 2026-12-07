#!/usr/bin/env python3
"""Part 2, graph lane: the benchmark's own Cypher through OUR ArcadeDB adapter, data and parameters varied.

Runs INSIDE an ArcadeDB bindings image (refresh-arcadedb:pin or :new) with the
lane's module (l2_graph.py from a `git archive HEAD` copy at /work) on the LDBC
SF1 persons+KNOWS projection (BENCH_GRAPH_SOURCE=ldbc). The adapter is the
published one (ArcadeGraphEmbedded: connect DDL, Java-API build, Graph
Analytical View in post_build, run_read / run_visited / run_write / person_scan);
only its inputs vary:

  VARIANT_AGES=oct   the October loader (every age 0, BUGS F146)
  VARIANT_AGES=fix   the re-pin loader's parse (UTC year of the epoch-ms birthday)
  VARIANT_DIR=out    one KNOWS edge per friendship, as published (src < dst)
  VARIANT_DIR=both   each friendship loaded in both directions

Reads: point, hop1, hop2, the published hop3f at thresholds 30/36/41/44/46,
and the unfiltered 3-hop count, over the published 500 start ids plus extra
ids (the highest out-degree, persons with no outgoing edge, the smallest and
largest ids, and a seeded random sample). Then the five persons+KNOWS analytics
queries (graph_common.OLAP_QUERIES minus LSQB), without the view and again with
the Graph Analytical View the published analytics cell builds, and the reads
again with the view present. Then 50 create/update/delete writes. Every answer
is written as JSON for graph_ref.py to compare against DuckDB.

    VARIANT_AGES=fix VARIANT_DIR=out python /scripts/graph_diff.py /out/graph_diff_<v>_<arm>.json
"""
import datetime
import json
import os
import random
import sys
import time

sys.path.insert(0, "/work")
os.environ.setdefault("BENCH_GRAPH_SOURCE", "ldbc")
os.environ.setdefault("BENCH_GRAPH_DATA", "/data/ldbc")
import graph_common  # noqa: E402
import l2_graph  # noqa: E402
import ldbc_snb  # noqa: E402

OUT = sys.argv[1]
AGES = os.environ.get("VARIANT_AGES", "oct")
DIRN = os.environ.get("VARIANT_DIR", "out")
N_EXTRA = int(os.environ.get("VARIANT_EXTRA_IDS", "300"))
THRESH = [int(x) for x in os.environ.get("VARIANT_THRESH", "30,36,41,44,46").split(",")]
SKIP_TRI = os.environ.get("VARIANT_SKIP_TRIANGLES", "0") == "1"
PASSES = set(os.environ.get("VARIANT_PASSES", "nogav,gav").split(","))  # which read/analytics passes to run
SCALE = "sf1"
T0 = time.time()
res = {"ages": AGES, "dir": DIRN, "thresholds": THRESH, "reads": {}, "olap": {}, "timing": {}}


def log(*a):
    print(f"[{time.time() - T0:7.1f}s]", *a, flush=True)


def flush():
    with open(OUT, "w") as f:
        json.dump(res, f, default=str)


def persons_fixed(_n):
    import csv
    root = ldbc_snb._root(SCALE)
    with open(root / "person_0_0.csv", newline="", encoding="utf-8") as f:
        r = csv.reader(f, delimiter="|")
        h = next(r)
        c = {n: i for i, n in enumerate(h)}
        place = c.get("place", len(h) - 1)
        for row in r:
            y = datetime.datetime.fromtimestamp(int(row[c["birthday"]]) / 1000, datetime.timezone.utc).year
            yield (int(row[c["id"]]), f"{row[c['firstName']]} {row[c['lastName']]}", max(0, 2026 - y),
                   f"city_{row[place]}")


def edges_both(_n):
    for s, d, since in ldbc_snb.gen_edges(SCALE):
        yield s, d, since
        yield d, s, since


# rebind exactly the way l2_graph.main() does for the LDBC source
l2_graph.gen_persons = persons_fixed if AGES == "fix" else (lambda _n: ldbc_snb.gen_persons(SCALE))
l2_graph.gen_edges = edges_both if DIRN == "both" else (lambda _n: ldbc_snb.gen_edges(SCALE))


def first(rows, key):
    if not rows:
        return None
    r = rows[0]
    return r.get(key) if hasattr(r, "get") else r


def main():
    ad = l2_graph.ADAPTERS["arcadedb_graph_embedded"]()
    ad._scale = SCALE
    ad._load_messages = False
    ad.connect()
    import jpype
    res["engine"] = str(jpype.JClass("com.arcadedb.Constants").getVersion())
    log("engine", res["engine"], AGES, DIRN)
    t = time.time()
    ad.build(ldbc_snb.SCALE_PERSONS[SCALE])
    res["timing"]["build_s"] = round(time.time() - t, 1)
    res["n_person"] = first(ad.run_cypher("MATCH (p:Person) RETURN count(p) AS n"), "n")
    res["n_knows"] = first(ad.run_cypher("MATCH ()-[k:KNOWS]->() RETURN count(k) AS n"), "n")
    log("built", res["timing"]["build_s"], res["n_person"], res["n_knows"])

    published = ldbc_snb.pick_query_ids(SCALE, ldbc_snb.SCALE_OLTP_QUERIES[SCALE])
    all_ids = ldbc_snb.person_ids(SCALE)
    deg = ad.run_cypher("MATCH (p:Person)-[:KNOWS]->(:Person) RETURN p.id AS id, count(*) AS d ORDER BY d DESC, id ASC LIMIT 5")
    hubs = [int(r["id"]) for r in deg]
    zero = [int(r["id"]) for r in ad.run_cypher(
        "MATCH (p:Person) WHERE NOT (p)-[:KNOWS]->() RETURN p.id AS id ORDER BY id LIMIT 5")]
    rng = random.Random(20261004)
    extra = hubs + zero + [min(all_ids), max(all_ids)] + rng.sample(all_ids, N_EXTRA)
    ids = list(dict.fromkeys(published + extra))
    if DIRN == "both":
        ids = list(dict.fromkeys(published[:150] + hubs[:2] + zero + [min(all_ids), max(all_ids)] + extra[-50:]))
    res["ids"] = ids
    res["ids_published_n"] = len(set(published))
    base_hop3f = graph_common.OLTP_READS["hop3f"]

    def read_pass(tag):
        out = {"point": {}, "hop1": {}, "hop2": {}, "hop3": {}}
        for t_ in THRESH:
            out[f"hop3f_{t_}"] = {}
        t = time.time()
        for pid in ids:
            out["point"][pid] = ad.run_read("point", pid)
            out["hop1"][pid] = ad.run_read("hop1", pid)
            out["hop2"][pid] = ad.run_read("hop2", pid)
            out["hop3"][pid] = ad.run_visited(pid)
            for t_ in THRESH:
                l2_graph.OLTP_READS["hop3f"] = base_hop3f.replace("x.age > 30", f"x.age > {t_}")
                out[f"hop3f_{t_}"][pid] = ad.run_read("hop3f", pid)
            l2_graph.OLTP_READS["hop3f"] = base_hop3f
        res["timing"][f"reads_{tag}_s"] = round(time.time() - t, 1)
        res["reads"][tag] = out
        log("reads", tag, res["timing"][f"reads_{tag}_s"])
        flush()

    if "nogav" in PASSES:
        read_pass("nogav")

    def olap_pass(tag):
        res["olap"][tag] = {}
        for q in ("top_degree", "same_city_edges", "friend_age_by_city", "degree_dist", "triangles"):
            if q == "triangles" and SKIP_TRI:
                continue
            t = time.time()
            try:
                res["olap"][tag][q] = ad.run_cypher(graph_common.OLAP_QUERIES[q])
            except Exception as e:  # noqa: BLE001
                res["olap"][tag][q] = {"error": f"{type(e).__name__}: {str(e)[:300]}"}
            res["timing"][f"olap_{tag}_{q}_s"] = round(time.time() - t, 2)
            log("olap", tag, q, res["timing"][f"olap_{tag}_{q}_s"])
            flush()

    if "nogav" in PASSES:
        olap_pass("nogav")
    t = time.time()
    ad.post_build("olap")          # CREATE GRAPH ANALYTICAL VIEW ... and wait for READY
    res["timing"]["gav_s"] = round(time.time() - t, 1)
    log("gav ready", res["timing"]["gav_s"])
    olap_pass("gav")
    read_pass("gav")

    # writes through the adapter, then the lane's own read-back
    base = ldbc_snb.write_id_base(SCALE)
    for w in range(50):
        ad.run_write(ids[w % len(ids)], base + w)
    res["after_insert"] = ad.person_scan(base)
    res["after_insert_edges"] = ad.run_cypher(
        f"MATCH (p:Person)-[k:KNOWS]->(q:Person) WHERE q.id >= {base} RETURN p.id AS src, q.id AS dst, k.since AS since")
    for w in range(50):
        ad.run_update(base + w)
    res["after_update"] = ad.person_scan(base)
    for w in range(0, 50, 2):
        ad.run_delete(base + w)
    res["after_delete_half"] = ad.person_scan(base)
    res["after_delete_edges"] = ad.run_cypher(
        f"MATCH (p:Person)-[k:KNOWS]->(q:Person) WHERE q.id >= {base} RETURN count(k) AS n")
    res["write_base"] = base
    log("writes done")
    flush()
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
