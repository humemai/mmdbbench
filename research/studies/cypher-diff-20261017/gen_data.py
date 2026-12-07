#!/usr/bin/env python3
"""Build the identical dataset for all three engines (JSONL). usage: gen_data.py OUTDIR
LDBC SF1 Person/KNOWS (id, firstName, lastName, gender, age, city, browser; since) + synthetic graph N/R/R2."""
import csv, json, os, random, sys
OUT = sys.argv[1]
LDBC = os.path.expanduser("~/bench-data/ldbc-sf1-full/social_network-sf1-CsvCompositeMergeForeign-LongDateFormatter/dynamic")
os.makedirs(OUT, exist_ok=True)
persons = {}
with open(f"{LDBC}/person_0_0.csv", newline="") as f:
    r = csv.reader(f, delimiter="|"); next(r)
    with open(f"{OUT}/ldbc_person.jsonl", "w") as o:
        for c in r:
            pid = int(c[0]); year = 1970 + int(c[4]) // 31556952000
            p = {"id": pid, "firstName": c[1], "lastName": c[2], "gender": c[3], "age": 2026 - year, "city": int(c[8]), "browser": c[7]}
            persons[pid] = p; o.write(json.dumps(p, ensure_ascii=False) + "\n")
ne = 0
with open(f"{LDBC}/person_knows_person_0_0.csv", newline="") as f:
    r = csv.reader(f, delimiter="|"); next(r)
    with open(f"{OUT}/ldbc_knows.jsonl", "w") as o:
        for c in r:
            s, d = int(c[0]), int(c[1])
            if s in persons and d in persons:
                since = 2010 + (int(c[2]) // 31556952000) % 3 if False else 1970 + int(c[2]) // 31556952000
                o.write(json.dumps({"src": s, "dst": d, "since": since}) + "\n"); ne += 1
print("ldbc persons", len(persons), "knows", ne)

# ---- synthetic graph (seeded)
rnd = random.Random(20261017)
N = 300
STR = ["", "a", "abc", "Abc", "ABC", "b", "ab", "abcabc", "z", " pad ", "a b", "ünïcödé", "日本語", "naïve", "ß", "Ünï", "x_y", "0", "10", "9"]
nodes = []
for i in range(N):
    n = {"id": i, "g": rnd.randrange(5)}
    if rnd.random() > 0.2: n["i"] = rnd.choice([-3, -2, -1, 0, 0, 1, 1, 2, 2, 3, 4, 5, 7, 10, 100, 2**40])
    if rnd.random() > 0.2: n["f"] = rnd.choice([-1.5, 0.0, 0.5, 1.0, 1.5, 2.0, 2.0, 2.5, 3.0, 3.25, 7.0, 10.0, 0.1, 1e-3, 1e12, 2.0**40])
    if rnd.random() > 0.2: n["s"] = rnd.choice(STR)
    if rnd.random() > 0.2: n["b"] = rnd.random() < 0.5
    if rnd.random() > 0.25: n["li"] = [rnd.choice([-1, 0, 1, 2, 3, 5]) for _ in range(rnd.randrange(0, 5))]
    if rnd.random() > 0.25: n["ls"] = [rnd.choice(["a", "b", "", "ü", "abc"]) for _ in range(rnd.randrange(0, 4))]
    nodes.append(n)
isolated = set(range(N - 20, N))          # nodes with no edges
edges = []
def mk(t, s, d):
    e = {"type": t, "src": s, "dst": d}
    if t == "R":
        if rnd.random() > 0.25: e["w"] = rnd.choice([-1, 0, 1, 2, 3, 5, 8])
        if rnd.random() > 0.3: e["t"] = rnd.choice(["x", "y", "", "xy", "é"])
    return e
live = [i for i in range(N) if i not in isolated]
for _ in range(700):
    edges.append(mk("R", rnd.choice(live), rnd.choice(live)))
for _ in range(10):                        # self loops
    v = rnd.choice(live); edges.append(mk("R", v, v))
for _ in range(40):                        # parallel edges
    e = rnd.choice(edges[:700]); edges.append(mk("R", e["src"], e["dst"]))
for _ in range(150):
    edges.append(mk("R2", rnd.choice(live), rnd.choice(live)))
for _ in range(3):
    v = rnd.choice(live); edges.append(mk("R2", v, v))
with open(f"{OUT}/syn_nodes.jsonl", "w") as o:
    for n in nodes: o.write(json.dumps(n, ensure_ascii=False) + "\n")
with open(f"{OUT}/syn_edges.jsonl", "w") as o:
    for e in edges: o.write(json.dumps(e, ensure_ascii=False) + "\n")
print("syn nodes", len(nodes), "edges", len(edges))
