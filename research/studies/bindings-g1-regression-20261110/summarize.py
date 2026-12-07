"""REMOVE WHEN: the g1 regression (README.md here) is fixed. summarize.py RESULTS_DIR...: medians per tree name over the repetitions of the cells of run.sh, and ratios to tree A, computed from the cell files (nothing typed)."""
import glob, os, re, statistics, sys

def cells(d):
    out = {}
    for f in sorted(glob.glob(os.path.join(d, "*-r[0-9]*.txt"))):
        m = re.match(r"(?P<mode>[a-z0-9]+)-(?P<name>[A-Za-z0-9]+?)(?P<rep>\d*)-r(?P<r>\d+)\.txt$", os.path.basename(f))
        text = open(f).read()
        if "rc=0" not in text:
            print(f"SKIP (rc != 0) {f}")
            continue
        name = re.match(r"[a-z0-9]+-([A-Z])", os.path.basename(f)).group(1)
        out.setdefault(name, []).append(text)
    return out

def grab(text, key):
    m = re.search(r"\b" + key + r"=([0-9.]+)", text)
    return float(m.group(1)) if m else None

def table(d, keys):
    c = cells(d)
    print(f"## {d}: " + ", ".join(f"{n} n={len(v)}" for n, v in sorted(c.items())))
    base = {}
    for key in keys:
        print(f"{key:>22s} " + " ".join(f"{n:>26s}" for n in sorted(c)))
        meds = {}
        row = []
        for n in sorted(c):
            vals = [grab(t, key) for t in c[n]]
            vals = [v for v in vals if v is not None]
            if not vals:
                row.append(f"{'-':>26s}"); continue
            meds[n] = statistics.median(vals)
            row.append(f"{meds[n]:10.3f} [{min(vals):.3f},{max(vals):.3f}]".rjust(26))
        print(f"{'median [min,max]':>22s} " + " ".join(row))
        if "A" in meds:
            print(f"{'ratio to A':>22s} " + " ".join(f"{(meds[n] / meds['A'] if n in meds else float('nan')):26.3f}" for n in sorted(c)))

for d in sys.argv[1:]:
    base = os.path.basename(d.rstrip("/"))
    keys = ["g1_per_call_ms", "g1_median_call_ms", "profiled_per_call_ms"] if base.startswith("profile") else (["hwm_mib", "peak_anon_mib", "anon_end_mib", "hwm_above_base_mib", "base_rss_mib", "wall_s"] if base.startswith("mem") else [])
    if keys:
        table(d, keys)
    elif base.startswith("micro"):
        c = cells(d)
        names = sorted({m.group(1) for t in sum(c.values(), []) for m in re.finditer(r"^MICRO (.+?) median_ms=", t, re.M)})
        print(f"## {d}: median over cells of the median ms per call (5,000 rows)")
        for nm in names:
            vals = {n: statistics.median(float(m.group(1)) for t in v for m in [re.search(r"^MICRO " + re.escape(nm) + r" median_ms=([0-9.]+)", t, re.M)] if m) for n, v in sorted(c.items()) if any(re.search(r"^MICRO " + re.escape(nm) + r" median_ms=", t, re.M) for t in v)}
            print(f"{nm:55s} " + " ".join(f"{n}={v:8.3f}" for n, v in vals.items()))
