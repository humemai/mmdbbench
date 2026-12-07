# REMOVE WHEN: the protocol-diff candidates of 2026-10-17 are filed or dropped.
# show.py OUTDIR PHASE QID[,QID...] [ROWS(comma ids as row indexes)] [COLS(comma)] : prints every route's cells for a query.
import json, glob, os, sys
out, ph, qids = sys.argv[1], sys.argv[2], sys.argv[3].split(",")
rows = [int(x) for x in sys.argv[4].split(",")] if len(sys.argv) > 4 and sys.argv[4] != "-" else None
cols = sys.argv[5].split(",") if len(sys.argv) > 5 else None
def cell(c):
    v = c.get("v"); v = json.dumps(v, ensure_ascii=True) if isinstance(v, (dict, list)) else str(v)
    return f"{c['t']}{':' + str(c['oid']) if 'oid' in c else ''}{'(' + c['j'] + ')' if 'j' in c else ''}={v[:60]}"
for qid in qids:
    print("##", qid)
    for f in sorted(glob.glob(f"{out}/{ph}-*.json")):
        d = json.load(open(f)).get(qid)
        if not d: continue
        rt = os.path.basename(f)[len(ph) + 1:-5]
        if not d["ok"]: print(f"  {rt}: ERR {d['err'][:120]}"); continue
        idx = [d["cols"].index(c) for c in (cols or d["cols"]) if c in d["cols"]]
        print(f"  {rt}: cols={[d['cols'][i] for i in idx]} nrows={len(d['rows'])}")
        for n, r in enumerate(d["rows"]):
            if rows is None or n in rows: print("     ", n, " | ".join(cell(r[i]) for i in idx).encode("ascii", "backslashreplace").decode())
