#!/usr/bin/env python3
"""Seeded random property graph, written as typed JSON so both loaders build the same values.

Typed values: {"I": n} integer, {"F": x} float, plain JSON string, true/false, lists of typed values,
null only inside a property map (to check that a null property is not stored).

usage: gen.py SEED N M OUT.json [--nan]
"""
import json
import random
import sys

seed, n, m, out = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
with_nan = "--nan" in sys.argv
rnd = random.Random(seed)


def I(v):
    return {"I": v}


def F(v):
    return {"F": v}


LABELS = [["A"]] * 4 + [["B"]] * 3 + [["C"]] * 2 + [["A", "B"], ["A", "C"], []]
NAMES = ["ann", "Ann", "anna", "bob", "bo", "b%b", "", "ab c", "zed", "a.b", "AnN"]
FLOATS = [0.5, 2.0, 3.0, -1.5, 2.5, 1e10, 0.1]


def node_props(i):
    p = {"id": I(i)}
    r = rnd.random()
    if r < 0.55:
        p["x"] = I(rnd.randint(-2, 8))
    elif r < 0.67:
        p["x"] = F(rnd.choice(FLOATS))
    elif r < 0.75:
        p["x"] = rnd.choice(["3", "a", "10", "", "2.0"])
    if rnd.random() < 0.75:
        p["y"] = I(rnd.randint(0, 4))
    if rnd.random() < 0.7:
        p["name"] = rnd.choice(NAMES)
    if rnd.random() < 0.4:
        p["tags"] = [rnd.choice(["a", "b", "c"]) for _ in range(rnd.randint(0, 3))]
    r = rnd.random()
    if r < 0.3:
        p["nums"] = [I(rnd.randint(-1, 3)) for _ in range(rnd.randint(0, 3))]
    elif r < 0.4:
        p["nums"] = [F(rnd.choice([0.5, 1.0, 2.0])) for _ in range(rnd.randint(1, 3))]
    if rnd.random() < 0.6:
        p["flag"] = rnd.random() < 0.5
    if rnd.random() < 0.5:
        p["f"] = F(rnd.choice([0.0, 1.5, -2.25, 1e10, 3.0, 1.0]))
    if with_nan and rnd.random() < 0.1:
        p["f"] = F("NaN")
    r = rnd.random()
    if r < 0.2:
        p["v"] = I(rnd.randint(0, 3))
    elif r < 0.35:
        p["v"] = F(rnd.choice([1.0, 2.5]))
    elif r < 0.5:
        p["v"] = rnd.choice(["1", "x", "true"])
    elif r < 0.6:
        p["v"] = rnd.random() < 0.5
    elif r < 0.7:
        p["v"] = [I(rnd.randint(0, 2)) for _ in range(rnd.randint(1, 2))]
    elif r < 0.8:
        p["v"] = [rnd.choice(["1", "x"])]
    if rnd.random() < 0.1:
        p["z"] = None
    return p


nodes = []
for i in range(n):
    nodes.append({"id": i, "labels": rnd.choice(LABELS), "props": node_props(i)})

edges = []
eid = 0


def add_edge(t, s, d):
    global eid
    p = {"eid": I(eid)}
    r = rnd.random()
    if r < 0.6:
        p["w"] = I(rnd.randint(0, 5))
    elif r < 0.75:
        p["w"] = F(rnd.choice([0.5, 2.0, 1.5]))
    if rnd.random() < 0.5:
        p["k"] = rnd.choice(["p", "q", ""])
    if rnd.random() < 0.05:
        p["z"] = None
    edges.append({"eid": eid, "type": t, "src": s, "dst": d, "props": p})
    eid += 1


for _ in range(m):
    t = rnd.choice(["R", "R", "S", "T"])
    s = rnd.randrange(n)
    d = s if rnd.random() < 0.08 else rnd.randrange(n)
    add_edge(t, s, d)
    if rnd.random() < 0.08:
        add_edge(t, s, d)  # parallel edge

with open(out, "w") as fh:
    json.dump({"seed": seed, "nodes": nodes, "edges": edges}, fh)
print(f"{out}: {len(nodes)} nodes, {len(edges)} edges")
