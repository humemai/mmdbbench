"""Generate data.tsv (typed rows for the Java loader) and data.json (same rows for DuckDB)."""
import json
import random
import sys
import urllib.parse
from decimal import Decimal

N = int(sys.argv[1]) if len(sys.argv) > 1 else 60000
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 20261003
OUT = sys.argv[3] if len(sys.argv) > 3 else "data"
rnd = random.Random(SEED)

G = ["a", "A", "b", "B", "é", "e", "É", "ä", "z", "Z", "日本", "\U0001F600", "ｚ", "", "a b", "Ω"]
SCH = ["a", "b", "A", "B", "é", "É", "z", "Z", "日", "\U0001F600", "ｚ", "0", "9", " ", "ﬁ", "\U00010348"]


def nul(p_null, p_missing=0.0):
    x = rnd.random()
    if x < p_missing:
        return "MISSING"
    if x < p_missing + p_null:
        return None
    return "VALUE"


rows = []
for rid in range(N):
    r = {"id": ("I", rid)}
    st = nul(0.04, 0.03)
    k = rnd.choice(range(20)) if st == "VALUE" else None
    if st != "MISSING":
        r["k"] = ("I", k) if k is not None else None
    r["k2"] = ("I", rnd.randrange(5)) if rnd.random() > 0.05 else None
    st = nul(0.05, 0.02)
    if st != "MISSING":
        r["g"] = ("S", rnd.choice(G)) if st == "VALUE" else None
    # i: all null in group k == 17
    r["i"] = ("I", rnd.randint(-1000, 1000)) if (rnd.random() > 0.10 and k != 17) else None
    r["l"] = ("L", rnd.randint(-10**12, 10**12)) if rnd.random() > 0.10 else None
    r["big"] = ("L", rnd.randint(3 * 10**18, 4 * 10**18)) if rnd.random() > 0.10 else None
    # d: all null in group k == 18, a few signed zeros
    x = rnd.random()
    if k == 18 or x < 0.10:
        r["d"] = None
    elif x < 0.11:
        r["d"] = ("D", -0.0)
    elif x < 0.12:
        r["d"] = ("D", 0.0)
    else:
        r["d"] = ("D", round(rnd.uniform(-1000, 1000), 2))
    if rnd.random() < 0.10:
        r["dec"] = None
    else:
        v = rnd.randint(-2000, 2000)
        minscale = 0 if v % 100 == 0 else (1 if v % 10 == 0 else 2)
        sc = rnd.randint(minscale, 3)
        r["dec"] = ("M", str(Decimal(v).scaleb(-2).quantize(Decimal(1).scaleb(-sc))))
    # m: undeclared, mixed numeric representation of 0..9
    if rnd.random() < 0.05:
        r["m"] = None
    else:
        v = rnd.randrange(10)
        kind = rnd.choice("ILDM")
        r["m"] = {"I": ("I", v), "L": ("L", v), "D": ("D", float(v)), "M": ("M", str(Decimal(v).quantize(Decimal("0.01"))) if rnd.random() < 0.5 else str(v))}[kind]
    if rnd.random() < 0.03:
        r["s"] = None
    else:
        r["s"] = ("S", "".join(rnd.choice(SCH) for _ in range(rnd.randint(0, 4))))
    r["b"] = ("B", rnd.random() < 0.5) if rnd.random() > 0.10 else None
    rows.append(r)


def enc(v):
    if v is None:
        return "N"
    t, x = v
    if t == "S":
        return "S:" + urllib.parse.quote(x, safe="")
    if t == "B":
        return "B:" + ("true" if x else "false")
    if t == "D":
        return "D:" + repr(float(x))
    return t + ":" + str(x)


with open(OUT + ".tsv", "w", encoding="utf-8") as f:
    for r in rows:
        f.write("\t".join(f"{k}={enc(v)}" for k, v in r.items()) + "\n")

with open(OUT + ".json", "w", encoding="utf-8") as f:
    json.dump([{k: (None if v is None else (v[1] if v[0] != "M" else v[1])) for k, v in r.items()} for r in rows], f)
print("wrote", len(rows), "rows")
