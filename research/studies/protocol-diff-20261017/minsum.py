# REMOVE WHEN: the protocol-diff candidates of 2026-10-17 are filed or dropped.
# minsum.py OUTDIR... : one line per (query, route): the cells of every row, compactly.
import json, glob, os, sys, re
def cell(c):
    v = c.get("v")
    if c["t"] in ("null", "missing"): return "NULL"
    if isinstance(v, (list, dict)): v = json.dumps(v)
    return f"{c['t']}{'/' + str(c['oid']) if 'oid' in c else ''}:{str(v)[:40]}"
for out in sys.argv[1:]:
    print("=====", os.path.basename(out))
    res = {}
    for f in sorted(glob.glob(f"{out}/read-*.json")):
        rt = os.path.basename(f)[5:-5]
        for q, d in json.load(open(f)).items(): res.setdefault(q, {})[rt] = d
    for q in sorted(res, key=lambda s: (s[2:].split("_")[1], s)):
        line = []
        for rt, d in sorted(res[q].items()):
            line.append(f"{rt}=" + ("ERR " + d["err"][:60] if not d["ok"] else "[" + "; ".join(",".join(cell(c) for c in r) for r in d["rows"]) + "]"))
        print(q, "|", " | ".join(line))
