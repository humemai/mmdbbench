#!/usr/bin/env python3
"""analyze.py FOLDER RUNS OUT: the registered verdicts. FOLDER has cells.json (the solo figures, frozen with the kit), RUNS the pulled claim folders
(each with records.jsonl, samples.jsonl, runs/ and the Worker's lane-evidence.json), OUT receives verdicts.json and report.md.
    uv run --no-project --with numpy --with scipy python -I analyze.py FOLDER RUNS OUT
analyze.py --bounds FOLDER writes FOLDER/bounds.txt, the bound of every cell, from the solo runs alone (before any parallel run).

Figure. For one run of a cell, the index y is the mean over the cell's decision metrics of ln(value), the sign turned for a throughput, so that a
larger y is a slower run. d = mean(y of the 5 counted parallel runs) - mean(y of the solo runs); the ratio exp(d) reads "parallel over solo".
Interval: Welch's t. Bound of a cell: B = max(3 %, exp(K s) - 1), s the larger of the cell's own solo standard deviation of y and the median of that
over the cells of the same lane and workload; the same for each metric alone. Verdicts, in this order:
  NOT-DECIDABLE  B is above 10 %
  FAIL           two or more data runs ended at their cap; or the 95 % interval of d lies wholly outside -ln(1+B)..ln(1+B); or that of one metric
                 lies wholly outside the metric's own bound
  UNDECIDED      fewer than 4 counted parallel runs, or fewer than 3 solo runs, or one run at its cap
  PASS           the 90 % interval of d lies inside the bound
  UNDECIDED      anything else
A class passes when no cell of it fails and at least 80 % of its decidable cells pass; it fails when at least 20 % of them fail; else undecided."""
import collections
import glob
import json
import math
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common     # noqa: E402
import inventory  # noqa: E402

K = 3.2               # odds.py: the smallest multiple of the solo deviation at which a cell with no shift passes in at least 80 % of its decidable draws
BOUND_MIN, BOUND_MAX = 0.03, 0.10
MIN_PAR, MIN_SOLO = 4, 3
CLASS_PASS_SHARE, CLASS_FAIL_SHARE = 0.8, 0.2


def sign(metric):
    return -1.0 if inventory.HIGHER_IS_BETTER.search(metric) else 1.0


def solo_values(cell):
    """{metric: [signed ln value per solo round]} and the index per round."""
    per = {m: [sign(m) * math.log(v["solo"][r]) for r in sorted(v["solo"])] for m, v in cell["metrics"].items()}
    idx = [statistics.mean(x) for x in zip(*per.values())]
    return per, idx


def sd(values):
    return statistics.stdev(values) if len(values) > 1 else None


def family(cell):
    lane, _, _, workload = cell["id"].split("/", 3)
    return lane, workload


def bounds(cells):
    """{cell: {"index": B, "metrics": {m: B}, "s": s}}; None where fewer than two solo runs exist."""
    own, own_m = {}, {}
    for c in cells:
        per, idx = solo_values(c)
        own[c["id"]] = sd(idx)
        own_m[c["id"]] = {m: sd(v) for m, v in per.items()}
    fam, fam_m = collections.defaultdict(list), collections.defaultdict(list)
    for c in cells:
        if own[c["id"]] is not None:
            fam[family(c)].append(own[c["id"]])
            for m, s in own_m[c["id"]].items():
                fam_m[family(c) + (m,)].append(s)
    out = {}
    for c in cells:
        if own[c["id"]] is None:
            out[c["id"]] = None
            continue
        s = max(own[c["id"]], statistics.median(fam[family(c)]))
        mets = {m: max(BOUND_MIN, math.exp(K * max(v, statistics.median(fam_m[family(c) + (m,)]))) - 1) for m, v in own_m[c["id"]].items()}
        out[c["id"]] = {"s": s, "index": max(BOUND_MIN, math.exp(K * s) - 1), "metrics": mets}
    return out


def welch(par, solo, level):
    from scipy.stats import t as student
    d = statistics.mean(par) - statistics.mean(solo)
    vp, vs = statistics.variance(par) / len(par), statistics.variance(solo) / len(solo)
    se = math.sqrt(vp + vs)
    if se == 0:
        return d, d, d
    df = (vp + vs) ** 2 / (vp ** 2 / (len(par) - 1) + vs ** 2 / (len(solo) - 1))
    h = float(student.ppf(0.5 + level / 2, df)) * se
    return d, d - h, d + h


def verdict(par, solo, b, caps, per_metric):
    """par, solo: the index per run; per_metric: {m: (par, solo, bound)}. Returns (verdict, d, interval90, why)."""
    if b is None or len(solo) < 2:
        return "UNDECIDED", None, None, "no bound: fewer than two solo runs"
    if b > BOUND_MAX:
        d = statistics.mean(par) - statistics.mean(solo) if par else None
        return "NOT-DECIDABLE", d, None, f"the solo spread gives a bound of {b:.1%}, above {BOUND_MAX:.0%}"
    if caps >= 2:
        return "FAIL", None, None, f"{caps} data runs ended at their cap"
    if len(par) < 2:
        return "UNDECIDED", None, None, f"{len(par)} counted parallel runs"
    d, lo90, hi90 = welch(par, solo, 0.90)
    lim = math.log1p(b)
    if len(par) >= MIN_PAR and len(solo) >= MIN_SOLO:
        _, lo, hi = welch(par, solo, 0.95)
        if lo > lim or hi < -lim:
            return "FAIL", d, (lo90, hi90), "the index is outside the bound"
        for m, (p, s, bm) in sorted(per_metric.items()):
            _, lo, hi = welch(p, s, 0.95)
            if lo > math.log1p(bm) or hi < -math.log1p(bm):
                return "FAIL", d, (lo90, hi90), f"metric {m} is outside its bound"
    if len(par) < MIN_PAR or len(solo) < MIN_SOLO or caps:
        return "UNDECIDED", d, (lo90, hi90), f"{len(par)} counted parallel runs, {len(solo)} solo runs, {caps} at the cap"
    if -lim <= lo90 and hi90 <= lim:
        return "PASS", d, (lo90, hi90), ""
    return "UNDECIDED", d, (lo90, hi90), "the interval reaches over the bound"


def run_metrics(cell, rec):
    """{metric: signed ln value} of one parallel run, from its copied rows; None when a decision metric is missing."""
    keep = os.path.join(rec["claim_dir"], "runs", rec["run"])
    overlay = cell["id"].endswith(" multipass")
    if overlay:
        got = []
        for f in glob.glob(os.path.join(keep, "driver_out", "*.json")):
            got += [p["p50"] for p in json.load(open(f, encoding="utf-8"))]
        values = {"p50": statistics.median(got)} if got else {}
    else:
        rows = []
        for f in glob.glob(os.path.join(keep, "*.jsonl")):
            rows += common.read_jsonl(f)
        values = rows[-1] if rows else {}
    out = {}
    for m in cell["metrics"]:
        v = values.get(m)
        if not isinstance(v, (int, float)) or v <= 0:
            return None
        out[m] = sign(m) * math.log(v)
    return out


def neighbour_model(obs):
    """Least squares per target class: y - solo mean = cell effect + neighbour class (idle = the anchors) + slot B + throttled share + temperature.
    Descriptive: no verdict reads it."""
    import numpy as np
    from scipy.stats import t as student
    out = {}
    for cls in inventory.CLASSES:
        got = [o for o in obs if o["class"] == cls]
        cells = sorted({o["cell"] for o in got})
        levels = [k for k in inventory.CLASSES if any(o["neighbour"] == k for o in got)]
        names = [f"neighbour {k}" for k in levels] + ["slot B", "throttled share", "temperature C"]
        if len(got) <= len(cells) + len(names):
            continue
        X = np.array([[1.0 * (o["cell"] == c) for c in cells] + [1.0 * (o["neighbour"] == k) for k in levels]
                      + [1.0 * (o["slot"] == "B"), o["throttled"], o["temp"]] for o in got])
        y = np.array([o["rel"] for o in got])
        beta, _, rank, _ = np.linalg.lstsq(X, y, rcond=None)
        df = len(y) - rank
        resid = y - X @ beta
        cov = np.linalg.pinv(X.T @ X) * float(resid @ resid) / df
        h = float(student.ppf(0.975, df))
        out[cls] = {n: [float(beta[len(cells) + i]), float(h * math.sqrt(max(cov[len(cells) + i, len(cells) + i], 0)))] for i, n in enumerate(names)}
        out[cls]["runs"] = len(y)
    return out


def analyse(folder, runs_root):
    cells = {c["id"]: c for c in json.load(open(os.path.join(folder, "cells.json"), encoding="utf-8"))["cells"]}
    bnd = bounds(list(cells.values()))
    recs = common.records(runs_root)
    samples = common.samples_by_claim(recs)
    ok = common.counted(recs, samples)
    invalid = [{"run": r["run"], "cell": r["cell"], "why": common.invalid_reasons(r, recs, samples)} for r in recs
               if r["role"] != "filler" and not r["claim"].startswith("m")]
    invalid = [x for x in invalid if x["why"]]
    report, obs, checks = {}, [], []
    for cid, cell in cells.items():
        per_solo, solo = solo_values(cell)
        b = bnd[cid]
        par, par_m, caps, anchor, covs = [], collections.defaultdict(list), 0, [], []
        for (c, role, rnd), rec in sorted(ok.items()):
            if c != cid:
                continue
            if rec["verdict"] == "TIMEOUT":
                caps += role == "data"
                continue
            m = run_metrics(cell, rec)
            if m is None:
                invalid.append({"run": rec["run"], "cell": cid, "why": ["a decision metric is missing from its rows"]})
                continue
            y = statistics.mean(m.values())
            cov = common.covariates(rec, samples[rec["claim_dir"]])
            if role == "solocheck":
                ratio = math.exp(y - statistics.mean(solo))
                checks.append({"cell": cid, "round": rnd, "ratio": ratio, "outside": bool(b and abs(math.log(ratio)) > math.log1p(b["index"]))})
                continue
            nb = "idle"
            if role == "data":
                par.append(y)
                covs.append(cov)
                for k, v in m.items():
                    par_m[k].append(v)
                other = next((x for x in recs if x["claim_dir"] == rec["claim_dir"] and x["unit"] == rec["unit"] and x["slot"] != rec["slot"]), None)
                nb = cells[other["cell"]]["class"] if other else "idle"
            else:
                anchor.append(y)
            obs.append({"cell": cid, "class": cell["class"], "neighbour": nb, "slot": rec["slot"], "rel": y - statistics.mean(solo),
                        "throttled": cov["throttled_share"] or 0.0, "temp": cov["temp_mean_c"] or 0.0})
        pm = {m: (par_m[m], per_solo[m], b["metrics"][m]) for m in cell["metrics"] if b and len(par_m[m]) > 1}
        v, d, iv, why = verdict(par, solo, b["index"] if b else None, caps, pm)
        e = {"class": cell["class"], "verdict": v, "why": why, "n_parallel": len(par), "n_solo": len(solo), "at_cap": caps,
             "bound": b["index"] if b else None, "ratio": None if d is None else math.exp(d), "ratio90": None if iv is None else [math.exp(x) for x in iv],
             "metric_ratio": {m: math.exp(statistics.mean(p) - statistics.mean(s)) ** sign(m) for m, (p, s, _) in pm.items()}}
        if anchor:
            e["alone_at_6_over_solo"] = math.exp(statistics.mean(anchor) - statistics.mean(solo))
            if par:
                e["beside_neighbour_over_alone_at_6"] = math.exp(statistics.mean(par) - statistics.mean(anchor))
        if covs:
            e["covariates"] = {k: round(statistics.median(x[k] for x in covs if x[k] is not None), 4) for k in covs[0]
                               if any(x[k] is not None for x in covs)}
        report[cid] = e
    classes = {}
    for cls in inventory.CLASSES:
        got = collections.Counter(e["verdict"] for e in report.values() if e["class"] == cls)
        dec = got["PASS"] + got["FAIL"] + got["UNDECIDED"]
        v = "UNDECIDED"
        if dec and got["FAIL"] >= CLASS_FAIL_SHARE * dec:
            v = "FAIL"
        elif dec and not got["FAIL"] and got["PASS"] >= CLASS_PASS_SHARE * dec:
            v = "PASS"
        classes[cls] = {"verdict": v, "cells": dict(got),
                        "median_ratio": statistics.median([e["ratio"] for e in report.values() if e["class"] == cls and e["ratio"]] or [float("nan")])}
    n, hot = common.throttle_state(recs, samples)
    return {"cells": report, "classes": classes, "solo_checks": checks, "neighbour_model": neighbour_model(obs), "invalid_runs": invalid,
            "throttle": {"data_runs": n, "throttled": hot, "stop_rule": common.stop_rule_tripped(recs, samples)}}


def pct(x):
    return "-" if x is None else f"{x:.4f}"


def markdown(r):
    out = ["# Parallel pass against solo (humemai/mmdbbench#195)", "", "Ratios are parallel over solo; above 1 is slower in parallel.", "", "## Classes", "",
           "| class | verdict | PASS | FAIL | UNDECIDED | NOT-DECIDABLE | median ratio |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for k, v in r["classes"].items():
        c = v["cells"]
        out.append(f"| {k} | {v['verdict']} | {c.get('PASS', 0)} | {c.get('FAIL', 0)} | {c.get('UNDECIDED', 0)} | {c.get('NOT-DECIDABLE', 0)} | {v['median_ratio']:.4f} |")
    out += ["", "## Cells", "", "| cell | class | verdict | ratio | 90 % interval | bound | alone at 6 / solo | beside / alone at 6 | n | why |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for k, e in sorted(r["cells"].items()):
        iv = "-" if not e["ratio90"] else f"{e['ratio90'][0]:.4f} to {e['ratio90'][1]:.4f}"
        bound = "-" if e["bound"] is None else f"{e['bound']:.1%}"
        out.append(f"| `{k}` | {e['class']} | {e['verdict']} | {pct(e['ratio'])} | {iv} | {bound} | {pct(e.get('alone_at_6_over_solo'))} | "
                   f"{pct(e.get('beside_neighbour_over_alone_at_6'))} | {e['n_parallel']} | {e['why']} |")
    t = r["throttle"]
    out += ["", f"Throttle: {t['throttled']} of {t['data_runs']} data runs; stop rule tripped: {t['stop_rule']}.",
            f"Solo checks outside their bound: {sum(c['outside'] for c in r['solo_checks'])} of {len(r['solo_checks'])}.",
            f"Invalid runs: {len(r['invalid_runs'])}.", "", "## Neighbour model (descriptive; effect on the log index, with the 95 % half-width)", ""]
    for cls, m in r["neighbour_model"].items():
        out.append(f"- {cls} ({m['runs']} runs): " + ", ".join(f"{k} {v[0]:+.4f} ({v[1]:.4f})" for k, v in m.items() if k != "runs"))
    return "\n".join(out) + "\n"


def main(argv):
    if argv[0] == "--bounds":
        cells = json.load(open(os.path.join(argv[1], "cells.json"), encoding="utf-8"))["cells"]
        b = bounds(cells)
        lines = [f"bound of every cell, from the solo runs alone: max(3 %, exp({K} s) - 1); above 10 % the cell is NOT-DECIDABLE", ""]
        for c in cells:
            x = b[c["id"]]
            lines.append(f"{c['id']}\t" + ("no bound (fewer than two solo runs)" if x is None else
                         f"s {x['s']:.4f}\tbound {x['index']:.2%}\t{'NOT-DECIDABLE' if x['index'] > BOUND_MAX else 'decidable'}\tmetrics {len(x['metrics'])}"))
        got = [x for x in b.values() if x]
        lines += ["", f"cells {len(cells)}: at 3 % {sum(x['index'] <= 0.0300001 for x in got)}, above 3 to 10 % "
                      f"{sum(0.0300001 < x['index'] <= BOUND_MAX for x in got)}, not decidable {sum(x['index'] > BOUND_MAX for x in got)}, "
                      f"no bound yet {len(cells) - len(got)}"]
        with open(os.path.join(argv[1], "bounds.txt"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        print(lines[-1])
        return 0
    folder, runs_root, out = argv
    r = analyse(folder, runs_root)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "verdicts.json"), "w", encoding="utf-8") as fh:
        json.dump(r, fh, indent=1, sort_keys=True)
    with open(os.path.join(out, "report.md"), "w", encoding="utf-8") as fh:
        fh.write(markdown(r))
    print(json.dumps({k: v["verdict"] for k, v in r["classes"].items()}), f"cells {collections.Counter(e['verdict'] for e in r['cells'].values())}",
          f"invalid runs {len(r['invalid_runs'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
