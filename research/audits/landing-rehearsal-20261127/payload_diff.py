"""land29_payload_diff.py OLD NEW [--values] [--text]: what differs between two page payloads. Read only."""
import json
import sys

def load(path):
    doc = json.load(open(path))
    return doc["dataset"] if "dataset" in doc else doc    # a page model (src/data/dbbench/<run>.json) carries the payload as its "dataset"


old = load(sys.argv[1])
new = load(sys.argv[2])
show_values = "--values" in sys.argv
show_text = "--text" in sys.argv


def key(e):
    return (e.get("backend"), str(e.get("scale")), str(e.get("workload", "")), str(e.get("gav", "")), str(e.get("durability_class", e.get("durability", ""))), str(e.get("deployment", "")))


def short(v, n=150):
    s = json.dumps(v, sort_keys=True)
    return s if len(s) <= n else s[:n] + "..."


for k in sorted(set(old) | set(new)):
    if k == "tables":
        continue
    if old.get(k) != new.get(k):
        print(f"page level {k}: {'added' if k not in old else 'removed' if k not in new else 'changed'}")
        if show_text:
            print("   old", short(old.get(k), 400))
            print("   new", short(new.get(k), 400))
ot = {t["id"]: t for t in old.get("tables", [])}
nt = {t["id"]: t for t in new.get("tables", [])}
print("tables only old", sorted(set(ot) - set(nt)), "only new", sorted(set(nt) - set(ot)))
for tid in [t for t in nt if t in ot]:
    a, b = ot[tid], nt[tid]
    if a == b:
        continue
    ea, eb = {}, {}
    for e in a.get("entries", []):
        ea.setdefault(key(e), []).append(e)
    for e in b.get("entries", []):
        eb.setdefault(key(e), []).append(e)
    gone, added = sorted(set(ea) - set(eb), key=str), sorted(set(eb) - set(ea), key=str)
    dup = [k for k, v in eb.items() if len(v) > 1]
    cells, other = [], set()
    cols_old, cols_new = set(), set()
    for k in set(ea) & set(eb):
        x, y = ea[k][0], eb[k][0]
        mx, my = x.get("metrics", {}), y.get("metrics", {})
        cols_old |= set(mx)
        cols_new |= set(my)
        for m in sorted(set(mx) | set(my)):
            if mx.get(m) != my.get(m):
                cells.append((k[0], k[1], m, mx.get(m), my.get(m)))
        for f in set(x) | set(y):
            if f != "metrics" and x.get(f) != y.get(f):
                other.add(f)
    fields = sorted(f for f in set(a) | set(b) if f != "entries" and a.get(f) != b.get(f))
    print(f"== {tid}: entries {len(a.get('entries', []))} -> {len(b.get('entries', []))}; table fields changed {fields}; entry fields changed {sorted(other)}; metric cells changed {len(cells)}")
    if gone:
        print("   entries gone", gone[:20])
    if added:
        print("   entries added", added[:20])
    if dup:
        print("   duplicate keys", dup[:5])
    for c in sorted(cells, key=str)[: (400 if show_values else 6)]:
        v0, v1 = c[3], c[4]
        if isinstance(v0, dict) or isinstance(v1, dict):
            v0 = v0.get("v", v0.get("value", v0)) if isinstance(v0, dict) else v0
            v1 = v1.get("v", v1.get("value", v1)) if isinstance(v1, dict) else v1
        print(f"   {c[0]} {c[1]} [{c[2]}] {short(v0, 70)} -> {short(v1, 70)}")
    if show_text:
        for f in fields:
            va, vb = a.get(f), b.get(f)
            if isinstance(va, list) and isinstance(vb, list):
                rm = [x for x in va if x not in vb]
                ad = [x for x in vb if x not in va]
                for x in rm[:12]:
                    print(f"   - {f}: {short(x, 300)}")
                for x in ad[:12]:
                    print(f"   + {f}: {short(x, 300)}")
            else:
                print(f"   ~ {f}: {short(va, 250)}\n       -> {short(vb, 250)}")
