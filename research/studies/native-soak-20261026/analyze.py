#!/usr/bin/env python3
"""Verdict for a soak run: python analyze.py <TAG dir, e.g. run> [--warmup-frac 0.1]. Prints PASS/FAIL per metric and variant with the slope intervals.

The rule is written in README.md ("Pass rule") and is applied literally here:
  warm-up      the samples with elapsed_s < 10% of the planned run are dropped (the last line of samples.jsonl, written at shutdown, too)
  slope        ordinary least squares on the per-minute samples of the rest, time in hours, classical 95% interval b +- t(0.975, n-2) * SE(b)
               (a constant series has slope 0 and the interval [0, 0])
  strict       fds, threads, callbacks: FAIL when the interval lies above 0
  RSS          FAIL when the interval lies above 0 AND the fitted rise over the evaluation window exceeds 5% of the warm-up level
  p50 drift    median of the per-minute fixed-query p50 over the last 10% of the evaluation samples against the first 10% (at least 3 samples each): FAIL above +-10%
  errors       FAIL when the run did not end "complete" or logged any error
Every other column (py_objects, db_bytes, ...) is INFO: same fit, no verdict.
Exit status 0 when every variant passes, 1 otherwise.
"""
import argparse
import json
import os
import sys

import numpy as np
from scipy import stats

STRICT = ["fds", "threads", "callbacks"]
INFO = ["py_objects", "rss_anon_kb", "rss_file_kb", "db_bytes", "db_files", "db_wal_bytes", "log_heap_used_mb", "q_p99_ms", "round_p50_s", "vsz_kb"]


def fit(t_h, y):
    """slope per hour with the 95% interval, fitted change over the window."""
    t = np.asarray(t_h, float)
    y = np.asarray(y, float)
    n = len(t)
    if n < 3 or np.ptp(t) == 0:
        return None
    if np.ptp(y) == 0:  # a constant series: slope exactly 0 (no float noise from the fit)
        return {"slope": 0.0, "lo": 0.0, "hi": 0.0, "n": n, "rise": 0.0}
    b, a = np.polyfit(t, y, 1)
    resid = y - (a + b * t)
    if np.allclose(resid, 0, atol=1e-12):
        return {"slope": float(b), "lo": float(b), "hi": float(b), "n": n, "rise": float(b * np.ptp(t))}
    se = np.sqrt(resid @ resid / (n - 2) / ((t - t.mean()) ** 2).sum())
    q = stats.t.ppf(0.975, n - 2)
    return {"slope": float(b), "lo": float(b - q * se), "hi": float(b + q * se), "n": n, "rise": float(b * np.ptp(t))}


def load(path):
    rows = [json.loads(l) for l in open(path) if l.strip()]
    return rows


def evaluate(vdir, frac):
    meta = json.load(open(os.path.join(vdir, "meta.json")))
    done_p = os.path.join(vdir, "DONE")
    done = json.load(open(done_p)) if os.path.exists(done_p) else None
    rows = load(os.path.join(vdir, "samples.jsonl"))
    if done:
        rows = rows[:-1]  # the shutdown sample
    planned = meta["planned_s"]
    warm = [r for r in rows if r["elapsed_s"] < frac * planned]
    ev = [r for r in rows if r["elapsed_s"] >= frac * planned]
    out = {"variant": meta["variant"], "planned_s": planned, "samples": len(rows), "warmup_samples": len(warm), "eval_samples": len(ev), "verdicts": {}, "detail": {}}
    if len(ev) < 5:
        out["verdicts"]["run length"] = "FAIL (fewer than 5 evaluation samples)"
        return out
    t = [r["elapsed_s"] / 3600 for r in ev]
    col = lambda k, rs=ev: [r[k] for r in rs if r.get(k) is not None]

    for k in STRICT:
        f = fit(t, col(k))
        out["detail"][k] = f
        out["verdicts"][k] = "PASS" if f is None or f["lo"] <= 1e-9 else "FAIL"

    f = fit(t, col("rss_kb"))
    base_rows = warm[len(warm) // 2 :] or ev[:3]
    level = float(np.median(col("rss_kb", base_rows)))
    out["detail"]["rss_kb"] = {**(f or {}), "warmup_level_kb": level, "rise_pct_of_level": (100 * f["rise"] / level) if f else None,
                               "end_vs_level_pct": 100 * (float(np.median(col("rss_kb", ev[-max(3, len(ev) // 10):]))) / level - 1)}
    out["verdicts"]["rss_kb"] = "PASS" if f is None or f["lo"] <= 1e-9 or f["rise"] <= 0.05 * level else "FAIL"

    k10 = max(3, len(ev) // 10)
    early = float(np.median(col("q_p50_ms", ev[:k10])))
    late = float(np.median(col("q_p50_ms", ev[-k10:])))
    drift = 100 * (late / early - 1)
    out["detail"]["q_p50_ms"] = {"early_median_ms": early, "late_median_ms": late, "drift_pct": drift}
    out["verdicts"]["q_p50_ms drift"] = "PASS" if abs(drift) <= 10 else "FAIL"

    errs = (done or {}).get("errors", rows[-1]["errors"] if rows else 0)
    status = (done or {}).get("status", "no DONE marker")
    complete = done is not None and rows[-1]["elapsed_s"] >= 0.98 * planned - meta["sample_s"]
    out["detail"]["errors"] = {"errors": errs, "status": status, "complete": complete}
    out["verdicts"]["errors"] = "PASS" if errs == 0 and status == "complete" else "FAIL"
    out["verdicts"]["run length"] = "PASS" if complete else "FAIL (run not complete)"

    for k in INFO:
        out["detail"][k] = fit(t, col(k)) if col(k) else None
    last = rows[-1]
    out["detail"]["vec_self_hit_rate"] = last["vec_self_hits"] / max(1, last["vec_queries"])
    out["detail"]["rounds"] = last["rounds"]
    return out


def show(o):
    print(f"\n=== variant {o['variant']}: {o['samples']} samples ({o['warmup_samples']} warm-up, {o['eval_samples']} evaluated), planned {o['planned_s']/3600:.2f} h, rounds {o['detail'].get('rounds')}")
    for name, v in o["verdicts"].items():
        d = o["detail"].get(name.split()[0], {}) or {}
        if name in STRICT or name == "rss_kb":
            extra = f"slope {d['slope']:+.4g}/h  95% [{d['lo']:+.4g}, {d['hi']:+.4g}]  fitted rise {d['rise']:+.4g}" if d.get("slope") is not None else "no fit"
            if name == "rss_kb":
                extra += f"  warm-up level {d['warmup_level_kb']/1024:.1f} MiB  rise {d['rise_pct_of_level']:+.2f}% of level  end vs level {d['end_vs_level_pct']:+.2f}%"
        elif name.startswith("q_p50"):
            extra = f"early {d['early_median_ms']:.4f} ms  late {d['late_median_ms']:.4f} ms  drift {d['drift_pct']:+.1f}%"
        elif name == "errors":
            extra = f"errors {d['errors']}  status {d['status']}"
        else:
            extra = ""
        print(f"  {v:<6} {name:<16} {extra}")
    for k in INFO:
        d = o["detail"].get(k)
        if d:
            print(f"  INFO   {k:<16} slope {d['slope']:+.4g}/h  95% [{d['lo']:+.4g}, {d['hi']:+.4g}]  fitted rise {d['rise']:+.4g}")
    print(f"  INFO   vec_self_hit_rate {o['detail'].get('vec_self_hit_rate'):.4f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tagdir")
    ap.add_argument("--warmup-frac", type=float, default=0.1)
    a = ap.parse_args()
    ok = True
    results = []
    for v in ("A", "B"):
        vdir = os.path.join(a.tagdir, v)
        if not os.path.exists(os.path.join(vdir, "samples.jsonl")):
            print(f"variant {v}: no samples yet")
            ok = False
            continue
        o = evaluate(vdir, a.warmup_frac)
        show(o)
        results.append(o)
        ok &= all(x.startswith("PASS") for x in o["verdicts"].values())
    with open(os.path.join(a.tagdir, "verdict.json"), "w") as f:
        json.dump(results, f, indent=1)
    print("\nOVERALL", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
