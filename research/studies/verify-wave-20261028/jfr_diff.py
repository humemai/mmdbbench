# jfr_diff.py GOOD.json BAD.json [TOP]: sum jdk.ObjectAllocationSample weights (bytes) per allocated class and per allocation site (class + the top
# engine frames), in each `jfr print --json` file, and print the sites whose total grew most from GOOD to BAD. Sampled weights are estimates; a
# per-row difference of tens of bytes over tens of millions of rows is gigabytes, far above the sampling noise.
import collections
import json
import sys


def frames(ev):
    st = ev.get("values", {}).get("stackTrace") or {}
    out = []
    for f in st.get("frames", []):
        m = f.get("method", {})
        t = m.get("type", {}).get("name", "?")
        out.append(f"{t}.{m.get('name', '?')}:{f.get('lineNumber', '?')}")
    return out


def load(path):
    by_class, by_site = collections.Counter(), collections.Counter()
    events = json.load(open(path))["recording"]["events"]
    for ev in events:
        v = ev.get("values", {})
        cls = (v.get("objectClass") or {}).get("name", "?")
        w = int(v.get("weight", 0) or 0)
        fr = [f for f in frames(ev) if f.startswith("com.arcadedb.")][:3] or frames(ev)[:3]
        by_class[cls] += w
        by_site[(cls, " < ".join(fr))] += w
    return by_class, by_site, len(events)


good, bad, top = sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 15
gc, gs, gn = load(good)
bc, bs, bn = load(bad)
print(f"events: good {gn}, bad {bn}; total weight good {sum(gc.values()) / 1e9:.2f} GB, bad {sum(bc.values()) / 1e9:.2f} GB")
print("\nby class, bad minus good (GB):")
for cls in sorted(set(gc) | set(bc), key=lambda c: bc[c] - gc[c], reverse=True)[:top]:
    print(f"  {(bc[cls] - gc[cls]) / 1e9:+8.3f}  good {gc[cls] / 1e9:7.3f}  bad {bc[cls] / 1e9:7.3f}  {cls}")
print("\nby site, bad minus good (GB):")
for k in sorted(set(gs) | set(bs), key=lambda k: bs[k] - gs[k], reverse=True)[:top]:
    print(f"  {(bs[k] - gs[k]) / 1e9:+8.3f}  good {gs[k] / 1e9:7.3f}  bad {bs[k] / 1e9:7.3f}  {k[0]}  @ {k[1]}")
