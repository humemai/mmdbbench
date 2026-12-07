#!/usr/bin/env python3
"""Desk audit, graph lane on LDBC SF1: the answers from first principles, and their distribution.

No database. Streams the lane's own LDBC projection (ldbc_snb.gen_persons /
gen_edges / pick_query_ids, the October code on main), builds the KNOWS
adjacency in Python, and answers the lane's reads the way the Cypher text
defines them:

  point  (name, age)                         per start
  hop1   (count(f), avg(f.age))              per start, OUT edges
  hop2   count(DISTINCT fof), two OUT hops   per start
  hop3f  count(DISTINCT x), three OUT hops, x.age > T
  hop3_visited  (pid, count(DISTINCT x)) for the first 20 starts
  graph_insert / update / delete post-states

Digested with the lane's declarations (graph_common.READ_DIGEST, ...) and
compared with October's res_<q>_digest at sf1. Then the DISTRIBUTION of each
answer over the 500 starts, under October's ages (all 0, F146), under the
re-pin's parsed ages (repin-prep ldbc_snb._birth_year: UTC year of the epoch-ms
birthday) at T = 30 and T = 41, and with the friendship read in both
directions, for contrast. Also the analytics queries of the pending graph
analytics table on the persons+KNOWS half (top_degree, same_city_edges,
friend_age_by_city, degree_dist, triangles), since sf1full carries the same
persons and KNOWS.

    BENCH_GRAPH_DATA=~/bench-data/ldbc taskset -c 6-7 python3 graph_expected.py
"""
import collections
import datetime
import json
import os
import statistics
import sys

REPO = os.path.expanduser("~/repos/humemai/arcadedb-embedded-python")
EXP = os.path.join(REPO, "benchmarks/experiments")
sys.path.insert(0, EXP)
os.environ.setdefault("BENCH_GRAPH_DATA", os.path.expanduser("~/bench-data/ldbc"))
import bench_common  # noqa: E402
import graph_common as gc  # noqa: E402
import ldbc_snb  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out", "graph_expected.json")
SCALE = "sf1"


def repin_age(raw):
    ms = int(raw)
    return max(0, 2026 - datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone.utc).year)


def load():
    persons = {}
    for pid, name, age, city in ldbc_snb.gen_persons(SCALE):
        persons[pid] = {"name": name, "age_oct": age, "city": city}
    # re-pin ages from the raw birthday
    import csv
    root = ldbc_snb._root(SCALE)
    with open(root / "person_0_0.csv", newline="", encoding="utf-8") as f:
        r = csv.reader(f, delimiter="|")
        h = next(r)
        i_id, i_bd = h.index("id"), h.index("birthday")
        for row in r:
            persons[int(row[i_id])]["age_fix"] = repin_age(row[i_bd])
    out_adj = collections.defaultdict(list)
    und = collections.defaultdict(set)
    n_e = 0
    for s, d, _since in ldbc_snb.gen_edges(SCALE):
        out_adj[s].append(d)
        und[s].add(d)
        und[d].add(s)
        n_e += 1
    return persons, out_adj, und, n_e


def hop_sets(adj, p, k):
    """Distinct ends of k-edge walks along adj (the graph is a DAG under OUT, so walks = trails)."""
    frontier = [p]
    for _ in range(k):
        nxt = []
        for v in frontier:
            nxt.extend(adj.get(v, ()))
        frontier = nxt
    return set(frontier)


def trail_ends(adj, p, k):
    """Distinct ends of k-edge trails (no repeated undirected edge), for the undirected contrast."""
    ends = set()

    def go(v, depth, used):
        if depth == k:
            ends.add(v)
            return
        for w in adj.get(v, ()):
            e = (min(v, w), max(v, w))
            if e in used:
                continue
            used.add(e)
            go(w, depth + 1, used)
            used.discard(e)
    go(p, 0, set())
    return ends


def dist(vals):
    vals = [v for v in vals if v is not None]
    if not vals:
        return {"n": 0}
    s = sorted(vals)
    q = lambda f: s[min(len(s) - 1, int(f * (len(s) - 1)))]
    return {"n": len(s), "zeros": sum(1 for v in s if v == 0), "distinct": len(set(s)),
            "min": s[0], "p25": q(0.25), "p50": q(0.5), "p75": q(0.75), "max": s[-1],
            "mean": round(statistics.fmean(s), 4)}


def main():
    persons, out_adj, und, n_e = load()
    ids = ldbc_snb.pick_query_ids(SCALE, ldbc_snb.SCALE_OLTP_QUERIES[SCALE])
    res = {"n_persons": len(persons), "n_knows": n_e, "n_starts": len(ids), "distinct_starts": len(set(ids))}
    # orientation of the loaded edges
    res["edges_src_lt_dst"] = sum(1 for s, ds in out_adj.items() for d in ds if s < d)
    ages_fix = [p["age_fix"] for p in persons.values()]
    res["age_oct"] = dist([p["age_oct"] for p in persons.values()])
    res["age_fix"] = dist(ages_fix)
    for t in (30, 41):
        res[f"age_fix_gt_{t}_share"] = round(sum(1 for a in ages_fix if a > t) / len(ages_fix), 4)

    def answers(agekey, t, adj):
        point, h1, h2, h3f = [], [], [], []
        for p in ids:
            pr = persons[p]
            point.append((pr["name"], pr[agekey]))
            fr = adj.get(p, [])
            if fr:
                h1.append((len(fr), sum(persons[f][agekey] for f in fr) / len(fr)))
            else:
                h1.append((0, None))
            h2.append((len(hop_sets(adj, p, 2)),))
            h3f.append((sum(1 for x in hop_sets(adj, p, 3) if persons[x][agekey] > t),))
        return point, h1, h2, h3f

    point, h1, h2, h3f = answers("age_oct", 30, out_adj)
    exp = {
        "point": bench_common.result_digest(point, **gc.READ_DIGEST["point"]),
        "hop1": bench_common.result_digest(h1, **gc.READ_DIGEST["hop1"]),
        "hop2": bench_common.result_digest(h2, **gc.READ_DIGEST["hop2"]),
        "hop3f": bench_common.result_digest(h3f, **gc.READ_DIGEST["hop3f"]),
    }
    visited = [(p, len(hop_sets(out_adj, p, 3))) for p in ids[:gc.VISITED_SAMPLE]]
    exp["hop3_visited"] = bench_common.result_digest(visited, **gc.VISITED_DIGEST)
    base = ldbc_snb.write_id_base(SCALE)
    ins = [(base + w, f"w{base + w}", 33, "city_0") for w in range(1000)]
    upd = [(base + w, f"w{base + w}", gc.UPDATE_AGE, "city_0") for w in range(1000)]
    exp["graph_insert"] = bench_common.result_digest(ins, **gc.PERSON_STATE_DIGEST)
    exp["graph_update"] = bench_common.result_digest(upd, **gc.PERSON_STATE_DIGEST)
    exp["graph_delete"] = bench_common.result_digest([], **gc.PERSON_STATE_DIGEST)

    oct_ = collections.defaultdict(lambda: collections.Counter())
    for line in open(os.path.join(EXP, "results/runs.jsonl")):
        r = json.loads(line)
        if r.get("instrument") != "2026-10" or r.get("lane") != "l2" or r.get("workload") != "oltp" or r.get("scale") != SCALE:
            continue
        for q in exp:
            if r.get(f"res_{q}_digest"):
                oct_[q][r[f"res_{q}_digest"]] += 1
    res["digest_check"] = {q: {"expected": v["digest"], "sample": v["sample"], "october": dict(oct_[q]),
                               "majority_match": bool(oct_[q]) and oct_[q].most_common(1)[0][0] == v["digest"]}
                           for q, v in exp.items()}

    # distributions
    D = {}
    D["oct_point_age"] = dist([a for _n, a in point])
    D["oct_hop1_n"] = dist([n for n, _a in h1])
    D["oct_hop1_avg"] = dist([a for _n, a in h1])
    D["oct_hop2"] = dist([x[0] for x in h2])
    D["oct_hop3f_T30"] = dist([x[0] for x in h3f])
    D["hop3_visited_first20"] = dist([n for _p, n in visited])
    D["hop3_reach_all500"] = dist([len(hop_sets(out_adj, p, 3)) for p in ids])
    for t in (30, 41):
        _p, _h1, _h2, _h3 = answers("age_fix", t, out_adj)
        D[f"fix_hop3f_T{t}"] = dist([x[0] for x in _h3])
        D[f"fix_hop3f_T{t}_share_of_reach"] = round(sum(x[0] for x in _h3) / max(1, sum(len(hop_sets(out_adj, p, 3)) for p in ids)), 4)
    D["fix_hop1_avg"] = dist([a for _n, a in answers("age_fix", 41, out_adj)[1]])
    # friendship as LDBC defines it (undirected), for contrast with the OUT reads
    D["und_hop1_n"] = dist([len(und.get(p, ())) for p in ids])
    D["out_share_of_friends_at_start"] = round(sum(len(out_adj.get(p, ())) for p in ids) / max(1, sum(len(und.get(p, ())) for p in ids)), 4)
    D["zero_out_but_has_friends"] = sum(1 for p in ids if not out_adj.get(p) and und.get(p))
    D["und_hop2_distinct_excl_start"] = dist([len(hop_sets({k: list(v) for k, v in und.items()}, p, 2) - {p}) for p in ids[:100]])
    res["distributions"] = D

    # analytics on the persons+KNOWS half (graph_common.OLAP_QUERIES), October ages
    deg = {p: len(ds) for p, ds in out_adj.items() if ds}
    top = sorted(deg.items(), key=lambda kv: (-kv[1], kv[0]))[:10]
    sc = collections.Counter()
    fa = collections.defaultdict(list)
    for s, ds in out_adj.items():
        for d in ds:
            if persons[s]["city"] == persons[d]["city"]:
                sc[persons[s]["city"]] += 1
            fa[persons[s]["city"]].append(persons[d]["age_oct"])
    same_city = sorted(sc.items(), key=lambda kv: (-kv[1], kv[0]))[:10]
    fabc = sorted(((c, statistics.fmean(v), len(v)) for c, v in fa.items()), key=lambda r: (-r[2], r[0]))[:10]
    dd = sorted(collections.Counter(deg.values()).items())
    # triangles exactly as the Cypher text asks: a->b->c->a with a < b, a < c
    tri_directed = 0
    for a, bs in out_adj.items():
        for b in bs:
            for c in out_adj.get(b, ()):
                if a in out_adj.get(c, ()) and a < b and a < c:
                    tri_directed += 1
    # undirected triangles, for contrast
    tri_und = 0
    for a, ns in und.items():
        for b in ns:
            if b <= a:
                continue
            for c in ns & und[b]:
                if c > b:
                    tri_und += 1
    res["olap_persons_knows"] = {
        "top_degree": bench_common.result_digest(top, **gc.OLAP_DIGEST["top_degree"]),
        "same_city_edges": bench_common.result_digest(same_city, **gc.OLAP_DIGEST["same_city_edges"]),
        "friend_age_by_city": bench_common.result_digest(fabc, **gc.OLAP_DIGEST["friend_age_by_city"]),
        "degree_dist": bench_common.result_digest(dd, **gc.OLAP_DIGEST["degree_dist"]),
        "triangles": bench_common.result_digest([(tri_directed,)], **gc.OLAP_DIGEST["triangles"]),
        "triangles_directed_value": tri_directed,
        "triangles_undirected_value": tri_und,
        "persons_with_out_edges": len(deg),
        "max_out_degree": max(deg.values()),
        "max_und_degree": max(len(v) for v in und.values()),
    }
    with open(OUT, "w") as f:
        json.dump(res, f, indent=1, default=str)
    print(json.dumps({k: v for k, v in res.items() if k != "distributions"}, indent=1, default=str)[:6000])
    print(json.dumps(res["distributions"], indent=1, default=str))


if __name__ == "__main__":
    main()
