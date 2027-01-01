"""Data, parameters and the oracle of the graph lanes (design 3.5: graph OLTP and graph OLAP).

Layout of a data root (`inputs.json` lists every file with its bytes and SHA-256, the generator record and the row count of every table):

    load/person.csv    id, first_name, city           one row per person
    load/knows.csv     src, dst, since                one row per DIRECTION of a friendship (both directions are in the file, so a hop is one join on `src`)
    load/message.csv   id, creator                    one row per message
    load/tag.csv       id                             one row per tag
    load/has_tag.csv   message, tag                   one row per tag of a message
    inputs.json

THE STAND-IN. `make-synth` writes a small social graph of this shape from a seed (persons with a skewed number of friends, messages, tags). It is the
smoke data of the lane, never a result: its record says `kind: standin`. The data of the registered study are the pinned LDBC SNB Interactive v1 and BI files
and the LSQB files of `datasets/manifest.json` (humemai/mmdbbench#340): the loader that reads them into these five tables is `graph_ldbc.py`
(`graph_cli.py make-ldbc`, #330); a row of this kit is a published figure only when its data root says `kind: ldbc` and not a selection. The names of the cells (`graph_cells`) say which suite shape each one stands for.

THE ORACLE. Every expected answer is computed here, in Python, from the files (`Graph`): breadth-first search and counting on dictionaries, never SQL and
never an engine. An engine's answer is right when it equals this one (`equal`). All values are integers, so the comparison is exact.
"""

import csv
import hashlib
import json
import os
import random

LOAD = "load"
TABLES = {  # table -> columns (all integers except person.first_name)
    "person": ("id", "first_name", "city"),
    "knows": ("src", "dst", "since"),
    "message": ("id", "creator"),
    "tag": ("id",),
    "has_tag": ("message", "tag"),
}
GEN_SEED = 20261207
PARAM_SEED = 20261208
FIRST_NAMES = ["Ada", "Bao", "Chen", "Dara", "Eli", "Femi", "Gus", "Hana", "Ivo", "Jun"]
MAX_DEPTH = (
    8  # the path-length cap of the shortest-path cell: every engine searches to this depth, an answer beyond it is -1
)
# K: timed bindings of each point cell (G01 to G05), WARM: untimed warm-up bindings before them, all distinct (the table lanes' point queries: 1,000 timed and 10 percent
# more for the warm-up, `table_core.OPS` and `WARM_SHARE`). `graph_cells.run_query` stops a cell early at its time budget, the same for every engine (PREREG, 2026-12-22).
# The stand-ins keep fewer, but never fewer than the 3 bindings `qualify` checks per cell.
PROFILES = {
    "small": {
        "persons": 2000,
        "avg_friends": 8,
        "messages_per_person": 4,
        "tags": 40,
        "cities": 20,
        "K": 1000,
        "WARM": 100,
    },
    "smoke": {"persons": 300, "avg_friends": 6, "messages_per_person": 3, "tags": 25, "cities": 10, "K": 4, "WARM": 1},
    "micro": {"persons": 60, "avg_friends": 4, "messages_per_person": 2, "tags": 12, "cities": 5, "K": 3, "WARM": 0},
    # about the density of LDBC SF1 (average degree about 36): a slow form of a hop query shows at this density and not at `small`; the check of a query text, never a study input
    "dense": {
        "persons": 4000,
        "avg_friends": 24,
        "messages_per_person": 4,
        "tags": 40,
        "cities": 20,
        "K": 6,
        "WARM": 2,
    },
}
QUALIFY_BINDINGS = 3  # `qualify` checks this many bindings of every cell (fewer only for a cell that has fewer)


# ---------------------------------------------------------------- the stand-in


def generate(root, profile="smoke", seed=GEN_SEED):
    """Write the five files and the manifest of a stand-in data root. Deterministic for (profile, seed)."""
    from table_core import make_manifest  # the manifest format of every lane (bytes and SHA-256 per file)

    p = PROFILES[profile]
    rnd = random.Random(seed)
    n = p["persons"]
    os.makedirs(os.path.join(root, LOAD), exist_ok=True)
    persons = [(i, FIRST_NAMES[rnd.randrange(len(FIRST_NAMES))], rnd.randrange(p["cities"])) for i in range(1, n + 1)]
    pairs = set()
    for a in range(1, n + 1):
        # a skewed degree: most persons have a few friends, a few have many (a Pareto draw, capped)
        deg = min(int(rnd.paretovariate(1.5) * p["avg_friends"] / 3), n - 1, 60)
        for _ in range(deg):
            b = rnd.randrange(1, n + 1)
            if b != a:
                pairs.add((min(a, b), max(a, b)))
    since = {pr: rnd.randrange(0, 3650) for pr in sorted(pairs)}
    knows = []
    for (a, b), s in since.items():
        knows += [(a, b, s), (b, a, s)]
    messages = [(i, rnd.randrange(1, n + 1)) for i in range(1, n * p["messages_per_person"] + 1)]
    tags = [(t,) for t in range(1, p["tags"] + 1)]
    has_tag = sorted({(m, rnd.randrange(1, p["tags"] + 1)) for m, _ in messages for _ in range(rnd.randrange(1, 4))})
    rows = {"person": persons, "knows": sorted(knows), "message": messages, "tag": tags, "has_tag": has_tag}
    for t, rs in rows.items():
        with open(os.path.join(root, LOAD, t + ".csv"), "w", newline="") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(TABLES[t])
            w.writerows(rs)
    man = make_manifest(root, [f"{LOAD}/{t}.csv" for t in TABLES])
    man["generator"] = {
        "kind": "standin",
        "name": "graph_data.generate",
        "seed": seed,
        "profile": profile,
        "note": "a social graph of the shape of the lane's tables; not LDBC data and never the data of a published figure",
    }
    man["tables"] = {t: {"rows": len(rs)} for t, rs in rows.items()}
    with open(os.path.join(root, "inputs.json"), "w") as fh:
        json.dump(man, fh, indent=1, sort_keys=True)
    return man


def read_tables(root):
    """The five tables as lists of tuples (integers, and the first name as text)."""
    out = {}
    for t, cols in TABLES.items():
        with open(os.path.join(root, LOAD, t + ".csv"), newline="") as fh:
            rd = csv.reader(fh)
            assert tuple(next(rd)) == cols, f"{t}.csv: header differs from {cols}"
            out[t] = [tuple(v if (t, c) == ("person", "first_name") else int(v) for c, v in zip(cols, r)) for r in rd]
    return out


def files_of(root):
    return [os.path.join(root, LOAD, t + ".csv") for t in TABLES]


# ---------------------------------------------------------------- the oracle


class Graph:
    """The graph of a data root in dictionaries, and the answer of every cell computed from it."""

    def __init__(self, tables):
        self.first = {i: f for i, f, _ in tables["person"]}
        self.city = {i: c for i, _, c in tables["person"]}
        self.adj, self.since = {}, {}
        for a, b, s in tables["knows"]:
            self.adj.setdefault(a, set()).add(b)
            self.since[(a, b)] = s
        self.creator = dict(tables["message"])
        self.msgs = {}
        for m, c in tables["message"]:
            self.msgs[c] = self.msgs.get(c, 0) + 1
        self.tags_of = {}
        for m, t in tables["has_tag"]:
            self.tags_of.setdefault(m, []).append(t)

    def bfs(self, p, depth):
        """{person: shortest distance} for the persons within `depth` hops of p (p itself at 0)."""
        dist, frontier = {p: 0}, [p]
        for d in range(1, depth + 1):
            nxt = []
            for u in frontier:
                for v in self.adj.get(u, ()):
                    if v not in dist:
                        dist[v] = d
                        nxt.append(v)
            frontier = nxt
        return dist

    # graph OLTP
    def friends_of(self, p):
        return [(f, self.since[(p, f)]) for f in sorted(self.adj.get(p, ()), key=lambda f: (-self.since[(p, f)], f))]

    def friends_within_3_named(self, p, name):
        d = self.bfs(p, 3)
        return [(i, k) for k, i in sorted((k, i) for i, k in d.items() if i != p and self.first[i] == name)][:20]

    def shortest_path_length(self, a, b):
        d = self.bfs(a, MAX_DEPTH)
        return [(d.get(b, -1),)]

    def reachable_within_4(self, p):
        return [(len(self.bfs(p, 4)) - 1,)]

    def friend_message_counts(self, p):
        rows = [(f, self.msgs.get(f, 0)) for f in self.adj.get(p, ())]
        rows.sort(key=lambda r: (-r[1], r[0]))
        return rows[:10]

    # graph OLAP
    def triangle_count(self):
        n = 0
        for x, ys in self.adj.items():
            for y in ys:
                if y > x:
                    n += sum(1 for z in self.adj.get(y, ()) if z > y and z in ys)
        return [(n,)]

    def two_hop_paths(self):
        return [(sum(1 for a, bs in self.adj.items() for b in bs for c in self.adj.get(b, ()) if c != a),)]

    def tag_cooccurrence_top(self):
        cnt = {}
        for m, ts in self.tags_of.items():
            ts = sorted(set(ts))
            for i, a in enumerate(ts):
                for b in ts[i + 1 :]:
                    cnt[(a, b)] = cnt.get((a, b), 0) + 1
        return [(a, b, c) for (a, b), c in sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0]))[:10]]

    def messages_per_city(self):
        persons, msgs = {}, {}
        for p, c in self.city.items():
            persons[c] = persons.get(c, 0) + 1
            msgs[c] = msgs.get(c, 0) + self.msgs.get(p, 0)
        return [(c, persons[c], msgs[c]) for c in sorted(persons)]


# ---------------------------------------------------------------- bindings and answers


def draw_params(tables, profile):
    """(params, golden): the bindings of every parameterised cell and the expected answer of each. A point cell (G01 to G05) gets `WARM` + `K` distinct bindings (as many as the data
    has, when fewer), the first `params["warm"]` of them the untimed warm-up; a whole-graph cell has one empty binding."""
    from graph_cells import QUERIES, BY_ID

    import graph_writes as writes

    g = Graph(tables)
    rnd = random.Random(PARAM_SEED)
    k = PROFILES[profile]["K"] + PROFILES[profile].get("WARM", 0)
    with_friends = sorted(p for p in g.first if g.adj.get(p))
    names = sorted({g.first[p] for p in with_friends})
    params, golden = {}, {}
    for q in QUERIES:
        kind = BY_ID[q]["params"]
        if kind == "none":
            binds = [[]]
        elif kind == "person":
            binds = [[p] for p in rnd.sample(with_friends, min(k, len(with_friends)))]
        elif kind == "person_name":
            binds = [[p, rnd.choice(names)] for p in rnd.sample(with_friends, min(k, len(with_friends)))]
        elif kind == "pair":
            binds, seen = [], set()
            for _ in range(20 * k):  # distinct pairs; a graph too small for k of them gives fewer
                pair = (rnd.choice(with_friends), rnd.choice(with_friends))
                if pair not in seen:
                    seen.add(pair)
                    binds.append(list(pair))
                if len(binds) == k:
                    break
        else:
            raise ValueError(kind)
        params[q] = binds
        golden[q] = [getattr(g, BY_ID[q]["oracle"])(*b) for b in binds]
    params["warm"] = {
        q: (min(PROFILES[profile].get("WARM", 0), len(params[q]) - 1) if BY_ID[q]["params"] != "none" else 0)
        for q in QUERIES
    }
    # the write cells: as many operations as a point cell has bindings, the same warm-up share; `golden` holds the expected state after each operation
    ops, expected = writes.draw(tables, k)
    for q in writes.IDS:
        params[q], golden[q] = ops[q], expected[q]
        params["warm"][q] = min(PROFILES[profile].get("WARM", 0), len(ops[q]) - 1)
    params["client_deletes"], golden["client_deletes"] = writes.draw_deletes(tables, ops)
    params["counts_before"] = {t: len(rows) for t, rows in tables.items()}
    return params, golden


def answers_sha256(golden):
    return hashlib.sha256(json.dumps(golden, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def equal(got, want):
    """Rows as sequences of integers: the same rows in the same order (every cell states a total order)."""
    g, w = [tuple(int(v) for v in r) for r in got], [tuple(int(v) for v in r) for r in want]
    return g == w
