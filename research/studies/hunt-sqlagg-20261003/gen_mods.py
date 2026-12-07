"""gen_mods.py: from data.json write del.txt (ids to delete) and extra.tsv/extra.json (rows to insert) for the txw/cm modes."""
import json
import random
import urllib.parse
from decimal import Decimal

rows = json.load(open("data.json", encoding="utf-8"))
rnd = random.Random(7)
dele = set()


def cp_key(v):
    return [ord(c) for c in v]


for f in ["i", "l", "d", "dec", "s", "big", "g", "m"]:
    vals = [(r[f], r["id"]) for r in rows if r.get(f) is not None]
    key = (lambda x: cp_key(x[0])) if f in ("s", "g") else (lambda x: Decimal(str(x[0])))
    vals.sort(key=key)
    for v in vals[:3] + vals[-3:]:
        dele.add(v[1])
dele |= set(rnd.sample(range(len(rows)), 300))
dele |= {r["id"] for r in rows if r.get("k") == 0 and r.get("g") == "a"}
dele |= {r["id"] for r in rows[:3000] if rnd.random() < 0.05}
open("del.txt", "w").write("\n".join(str(i) for i in sorted(dele)) + "\n")

S = ["\U0001F601\U0001F601", "", "Ａ", "zz", "ΩΩ", "a", "\U0001F600", "ｚｚｚｚｚ"]
extra = []
for j in range(40):
    r = {"id": ("I", 1_000_000 + j)}
    r["k"] = ("I", [99, 99, 3, 7, None, 0, 19, 18][j % 8]) if j % 8 != 4 else None
    r["k2"] = ("I", j % 6) if j % 6 != 5 else None
    r["g"] = ("S", ["zz", "a", "\U0001F600", "", "Ω"][j % 5]) if j % 7 != 0 else None
    r["i"] = ("I", [5000, -5000, 0, 1, -1][j % 5]) if j % 9 != 0 else None
    r["l"] = ("L", [2 * 10**12, -2 * 10**12, 0][j % 3])
    r["big"] = ("L", 4 * 10**18 + j) if j % 4 == 0 else None
    r["d"] = ("D", [5000.5, -5000.5, 0.0, -0.0, 0.25][j % 5]) if j % 6 != 0 else None
    r["dec"] = ("M", ["99.999", "-99.999", "0.5", "7.25", "1.5"][j % 5]) if j % 5 != 4 or j % 2 == 0 else None
    r["m"] = [("I", 11), ("D", 11.0), ("L", 12), ("M", "12.00"), None][j % 5]
    r["s"] = ("S", S[j % len(S)]) if j % 10 != 9 else None
    r["b"] = ("B", j % 2 == 0) if j % 3 != 0 else None
    extra.append(r)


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


with open("extra.tsv", "w", encoding="utf-8") as f:
    for r in extra:
        f.write("\t".join(f"{k}={enc(v)}" for k, v in r.items()) + "\n")
json.dump([{k: (None if v is None else v[1]) for k, v in r.items()} for r in extra], open("extra.json", "w", encoding="utf-8"))
print(len(dele), "deletes,", len(extra), "extra rows")
