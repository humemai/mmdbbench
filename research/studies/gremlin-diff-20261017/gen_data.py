# REMOVE WHEN: the gremlin-diff candidates are filed or dropped.
# gen_data.py OUTDIR [seed]  -> OUTDIR/data.tsv : V<TAB>uid<TAB>label<TAB>k=T:val...   E<TAB>uid<TAB>label<TAB>out<TAB>in<TAB>k=T:val...  (T = i int, d double, s string, b boolean)
import random, sys, os
from pools import NAMES, TAGS, KINDS, BIGS, DATES, TAGLISTS
out = sys.argv[1]; R = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 7)
os.makedirs(out, exist_ok=True)
NV, NE = 200, 1000
def opt(p, k, t, gen):
    return [f"{k}={t}:{gen()}"] if R.random() < p else []
rows = []; label = {}
for u in range(NV):
    l = "person" if u < 120 else "thing"; label[u] = l; person = l == "person"
    pr = []
    pr += opt(.9 if person else .5, "age", "i", lambda: R.randint(0, 30))
    pr += opt(.7, "score", "d", lambda: R.randint(-10, 20) / 2)
    pr += opt(.95 if person else .3, "name", "s", lambda: R.choice(NAMES))
    pr += opt(.7, "flag", "b", lambda: R.choice(["true", "false"]))
    pr += opt(.05 if person else .8, "tag", "s", lambda: R.choice(TAGS))
    pr += opt(.4, "big", "l", lambda: R.choice(BIGS))
    pr += opt(.3, "ratio", "f", lambda: R.randint(-10, 20) / 2)
    pr += opt(.2, "tags", "L", lambda: R.choice(TAGLISTS))
    pr += opt(.5, "born", "D", lambda: R.choice(DATES))
    rows.append("\t".join(["V", str(u), l] + pr))
iso = set(R.sample(range(NV), 10))
live = [u for u in range(NV) if u not in iso]
def ep():
    return live[min(R.randrange(len(live)), R.randrange(len(live)))], R.choice(live)   # skewed degrees
edges = []
for i in range(NE):
    a, b = ep(); lb = "knows" if i % 5 < 3 else "likes"
    if i < 15: b = a                                  # self loops
    elif i < 75 and edges: a, b, lb = R.choice(edges[15:] or edges)[:3]   # parallel duplicates
    edges.append((a, b, lb))
for i, (a, b, lb) in enumerate(edges):
    pr = []
    pr += opt(.8, "w", "i", lambda: R.randint(0, 9))
    pr += opt(.6, "ew", "d", lambda: R.randint(0, 10) / 2)
    pr += opt(.7, "kind", "s", lambda: R.choice(KINDS))
    pr += opt(.5, "ok", "b", lambda: R.choice(["true", "false"]))
    pr += opt(.5, "since", "D", lambda: R.choice(DATES))
    rows.append("\t".join(["E", str(1000 + i), lb, str(a), str(b)] + pr))
open(os.path.join(out, "data.tsv"), "w").write("\n".join(rows) + "\n")
print(len(rows), "rows;", sum(1 for a, b, _ in edges if a == b), "self-loops;", len(edges) - len({e for e in edges}), "duplicate (src,dst,label) edges")
