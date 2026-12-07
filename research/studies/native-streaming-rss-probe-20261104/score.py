"""REMOVE WHEN: the TA-11 verdict is recorded. score.py OUT: read OUT/<backend>-<path>[-tm].<rep>.log of run.sh, print the table and the pre-written drop rule (BACKLOG-bindings.md TA-11, written before any run).
Drop rule: for the gating path `ijb` (iter_json_batches, 1M rows): excess = median(native delta_mib) - median(jvm delta_mib) over the reps. If excess < 1.5 * data_mib the change is DROPPED with the figure
(native does not hold clearly more than the JVM wheel does); otherwise it SURVIVES and goes to the timed A/B. The other paths are reported (info), they do not decide. Prints `VERDICT survive|drop ...`; exit 0 either way, 1 on missing data."""
import glob
import json
import os
import statistics
import sys

out = sys.argv[1]
rows = {}
for f in sorted(glob.glob(os.path.join(out, "*.log"))):
    name = os.path.basename(f)
    if name.startswith(("load-", "SUMMARY")):
        continue
    for line in open(f, errors="replace"):
        if line.startswith("RESULT "):
            r = json.loads(line[7:])
            rows.setdefault((r["backend"], r["path"], r["tm"]), []).append(r)
paths = ["ijb", "ijb1k", "iter_dicts", "to_list", "to_json_list", "to_columns", "to_arrow", "to_polars", "to_dataframe"]


def med(backend, path, key, tm=0):
    v = [r[key] for r in rows.get((backend, path, tm), []) if r.get(key) is not None]
    return statistics.median(v) if v else None


print(f"{'path':<14}{'native delta':>14}{'jvm delta':>12}{'excess':>10}{'native tm':>11}{'jvm tm':>9}{'data MiB':>10}   (MiB; medians over reps; delta = VmHWM peak - RSS before the read)")
for p in paths:
    nd, jd = med("native", p, "delta_mib"), med("jvm", p, "delta_mib")
    nt, jt = med("native", p, "tm_peak_mib", 1), med("jvm", p, "tm_peak_mib", 1)
    dm = med("native", p, "data_mib") or med("jvm", p, "data_mib")
    f = lambda x: "-" if x is None else f"{x:.1f}"  # noqa: E731
    ex = None if nd is None or jd is None else nd - jd
    print(f"{p:<14}{f(nd):>14}{f(jd):>12}{f(ex):>10}{f(nt):>11}{f(jt):>9}{f(dm):>10}")
nd, jd, dm = med("native", "ijb", "delta_mib"), med("jvm", "ijb", "delta_mib"), med("native", "ijb", "data_mib")
if None in (nd, jd, dm):
    print("VERDICT missing data (no ijb RESULT for both wheels)")
    sys.exit(1)
excess = nd - jd
need = 1.5 * dm
print(f"VERDICT {'survive' if excess >= need else 'drop'}: iter_json_batches excess {excess:.1f} MiB (native {nd:.1f} - jvm {jd:.1f}) against 1.5 x data {need:.1f} MiB (data {dm:.1f} MiB)")
