#!/usr/bin/env python3
"""report.py OUTDIR LABEL : read the runs of the lane layout study and write OUTDIR/analysis.txt and analysis.json by the rules of PREREG.md.

study.py calls it at the end; it can be run again by hand on a copy of the output folder. Standard library only.
"""

import json
import random
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def cpus(text):
    out = []
    for part in str(text).split(","):
        low, _, high = part.partition("-")
        out.extend(range(int(low), int(high or low) + 1))
    return out


def kernel_list(items):
    items = sorted(items)
    parts, i = [], 0
    while i < len(items):
        j = i
        while j + 1 < len(items) and items[j + 1] == items[j] + 1:
            j += 1
        parts.append(str(items[i]) if i == j else f"{items[i]}-{items[j]}")
        i = j + 1
    return ",".join(parts)


# ---- one run ------------------------------------------------------------------------------------------------------------------------------------------------


def problems(record, cfg):
    """Why a run is not read; empty when it counts. A soak run is read for heat: only a probe that failed or left its cores makes it invalid."""
    why = []
    for proc in record["procs"]:
        out = proc["out"]
        if proc["rc"] != 0 or out is None:
            why.append(f"probe failed on lane {proc['lane']} (exit {proc['rc']}) {proc['err'][-160:].strip()}".strip())
        elif sorted(cpus(out["cpus_allowed"])) != sorted(cpus(proc["lane"])):
            why.append(f"probe of lane {proc['lane']} ran on {out['cpus_allowed']}")
        elif out["partial"]:
            why.append(f"probe of lane {proc['lane']} was stopped early")
    host = record.get("host")
    if not host:
        return why + ["no host readings"]
    if record["case"] == "soak":
        return why
    limit = cfg["foreign_cores_limit"]
    for lane, figures in host["lanes"].items():
        if figures["foreign_cores"] > limit:
            why.append(f"foreign load {figures['foreign_cores']:.2f} cores on lane {lane}")
    if host["unused_watched_busy_cores"] > limit:
        why.append(f"foreign load {host['unused_watched_busy_cores']:.2f} cores on idle measured cores")
    if host["mem_available_min_gb"] < cfg["memory_floor_gb"]:
        why.append(f"available memory fell to {host['mem_available_min_gb']:.1f} GB")
    swapping = host["vm_per_s"].get("pswpin", 0) + host["vm_per_s"].get("pswpout", 0)
    if swapping > cfg["swap_pages_per_s_limit"]:
        why.append(f"swapping, {swapping:.0f} pages per second")
    return why


def lane_figures(record, lane):
    outs = [p["out"] for p in record["procs"] if p["lane"] == lane and p["out"]]
    if not outs:
        return None
    elapsed = sum(o["elapsed_s"] for o in outs)
    return {
        "rate": sum(o["rounds_per_s"] for o in outs),
        "rate_per_proc": statistics.mean(o["rounds_per_s"] for o in outs),
        "ba": statistics.median(o["ba"] for o in outs),
        "aa": statistics.median(o["aa"] for o in outs),
        "aa_spread": statistics.median(o["aa_p90"] - o["aa_p10"] for o in outs),
        "run_delay_share": sum(o["run_delay_ns"] for o in outs) / 1e9 / elapsed if elapsed else None,
        "invol_switches_per_s": sum(o["nivcsw"] for o in outs) / elapsed * len(outs) if elapsed else None,
        "vol_switches_per_s": sum(o["nvcsw"] for o in outs) / elapsed * len(outs) if elapsed else None,
        "minor_faults_per_s": sum(o["minflt"] for o in outs) / elapsed * len(outs) if elapsed else None,
        "major_faults": sum(o["majflt"] for o in outs),
        "rss_mb": sum(o["maxrss_kb"] for o in outs) / 1024,
        "cpu_moves": sum(o["cpu_moves"] for o in outs),
        "cpu_s": sum(o["utime_s"] + o["stime_s"] for o in outs),
        "io_bytes": sum(o["read_bytes"] + o["write_bytes"] for o in outs),
    }


def throttle_share(record, lane):
    figures = record["host"]["lanes"].get(lane)
    if not figures or figures["core_ms"] is None or figures["package_ms"] is None:
        return None
    return max(figures["core_ms"], figures["package_ms"]) / (record["host"]["wall_s"] * 1000)


# ---- statistics and rules (docs/qualification.md of Humem Ops, "How a verdict is made") ----------------------------------------------------------------------


def interval(values, resamples=10000, seed=1):
    """(median, lower, upper): the 95 percent percentile bootstrap interval of the median."""
    rng = random.Random(seed)
    n = len(values)
    medians = sorted(statistics.median(rng.choices(values, k=n)) for _ in range(resamples))
    return statistics.median(values), medians[int(0.025 * resamples)], medians[int(0.975 * resamples) - 1]


def judge(values, planned, bar, cfg):
    """PASS, FAIL or UNDECIDED of a series of per-round ratios against 1 +- bar, with its median and interval."""
    out = {"n": len(values), "planned": planned, "median": None, "lo": None, "hi": None, "outcome": "UNDECIDED"}
    if not values:
        return out
    m, lo, hi = interval(values)
    out.update(median=m, lo=lo, hi=hi)
    if lo > 1 + bar or hi < 1 - bar:
        effect = max(m, 1 / m) if m > 0 else float("inf")
        need = 3 if effect >= 2 else 5 if effect >= 1.3 else 10
        if len(values) >= need:
            out["outcome"] = "FAIL"
    elif (len(values) >= cfg["rounds_to_pass"] and abs(m - 1) <= bar and lo >= 1 - 2 * bar and hi <= 1 + 2 * bar
          and (planned - len(values)) / max(1, planned) <= cfg["invalid_share_limit"]):
        out["outcome"] = "PASS"
    return out


def clean(values, bar):
    """The A/A control rule: at least 3 rounds, the median inside 1 +- bar, the interval inside 1 +- twice the bar."""
    if len(values) < 3:
        return False
    m, lo, hi = interval(values)
    return abs(m - 1) <= bar and lo >= 1 - 2 * bar and hi <= 1 + 2 * bar


class Runs:
    def __init__(self, out, cfg):
        self.cfg, self.index, self.soaks = cfg, {}, {}
        for path in sorted((out / "units").glob("*.json")):
            record = json.loads(path.read_text())
            if record["case"] == "soak":
                self.soaks[record["name"]] = record
            else:
                self.index[(record["round"], record["cell"], record["shape"], record["case"], record["name"])] = record
        self.why = {key: problems(record, cfg) for key, record in self.index.items()}
        self.rounds = sorted({key[0] for key in self.index})

    def get(self, r, cell, shape, case, name, valid=True):
        key = (r, cell, shape, case, name)
        if key not in self.index or (valid and self.why[key]):
            return None
        return self.index[key]

    def effective(self, layout, shape):
        """A layout of one-CPU lanes has no wide runs: a study that wants more threads there gets one core, so its narrow runs stand for both shapes."""
        return shape if any(len(cpus(x)) > 1 for x in self.cfg["layouts"][layout]["lanes"]) else "narrow"

    def ref_shape(self, ref, shape):
        return shape if len(cpus(ref)) > 1 else "narrow"

    def series(self, cell, shape, case, name, ref, figure, lane, ref_lane=None):
        """Per round: figure(case run, lane) / figure(reference alone run, ref); returns (values, rounds in which the case ran)."""
        values, planned = [], 0
        for r in self.rounds:
            if self.get(r, cell, shape, case, name, valid=False) is None:
                continue
            planned += 1
            beside = self.get(r, cell, shape, case, name)
            alone = self.get(r, cell, self.ref_shape(ref, shape), "alone", ref)
            if beside is None or alone is None:
                continue
            a, b = lane_figures(beside, lane), lane_figures(alone, ref_lane or ref)
            values.append(a[figure] / b[figure])
        return values, planned


# ---- the analysis -------------------------------------------------------------------------------------------------------------------------------------------


def analyse(out, cfg, set_name):
    runs = Runs(out, cfg)
    bar, today = cfg["bar"], cfg["today"]
    layouts = cfg["sets"][set_name]
    cells = [(c, s) for c, spec in cfg["cells"].items() for s in spec["shapes"]]
    result = {"set": set_name, "bar": bar, "controls": {}, "cells": [], "throttle": {}, "gain": [], "verdicts": [], "interchangeable": []}
    control_clean = {}
    lane = cfg["aa_lane"]
    for cell, shape in cells:
        row = {}
        for figure in ("rate", "ba"):
            values, planned = runs.series(cell, shape, "aa", lane, lane, figure, lane)
            row[figure] = judge(values, planned, bar, cfg)
            row[figure]["clean"] = clean(values, bar)
        control_clean[(cell, shape)] = row["rate"]["clean"] and row["ba"]["clean"]
        result["controls"][f"{cell}/{shape}"] = row
    for name in layouts:
        spec = cfg["layouts"][name]
        # throttle: every run of the layout with all its lanes busy, and the sustained run
        shares = []
        for key, record in runs.index.items():
            if key[3] == "layout" and key[4] == name and record.get("host"):
                shares.append([throttle_share(record, x) for x in spec["lanes"]])
        bad = sum(any(s is None or s > cfg["throttle_share_limit"] for s in row) for row in shares)
        soak = runs.soaks.get(name)
        soak_shares = {x: throttle_share(soak, x) for x in spec["lanes"]} if soak and soak.get("host") and not problems(soak, cfg) else None
        outcome = "UNDECIDED"
        if (shares and bad / len(shares) > cfg["throttled_runs_limit"]) or (soak_shares and any(s is not None and s > cfg["throttle_share_limit"] for s in soak_shares.values())):
            outcome = "FAIL"
        elif shares and soak_shares and all(s is not None for s in soak_shares.values()):
            outcome = "PASS"
        result["throttle"][name] = {
            "runs": len(shares), "throttled_runs": bad, "soak_share": soak_shares, "outcome": outcome,
            "max_share_in_runs": max((s for row in shares for s in row if s is not None), default=None),
            "pkg_c_max_runs": max((r["host"]["pkg_c_max"] for k, r in runs.index.items() if k[3] == "layout" and k[4] == name and r.get("host") and r["host"]["pkg_c_max"]), default=None),
            "pkg_c_max_soak": soak["host"]["pkg_c_max"] if soak and soak.get("host") else None,
        }
        paired_only = spec.get("paired_only_lanes", [])
        for cell, shape in cells:
            run_shape = runs.effective(name, shape)
            for judged, ref in spec["judged"].items():
                for figure, label in (("rate", "slowdown"), ("ba", "answer")):
                    if label == "slowdown" and judged in paired_only:
                        continue
                    values, planned = runs.series(cell, run_shape, "layout", name, ref, figure, judged)
                    verdict = judge(values, planned, bar, cfg)
                    if not control_clean[(cell, run_shape)]:  # the control of the runs that are really read
                        verdict["outcome"], verdict["note"] = "UNDECIDED", "the A/A control is not clean"
                    result["cells"].append({"layout": name, "cell": cell, "shape": shape, "lane": judged, "ref": ref, "figure": label, **verdict})
            for each in spec["lanes"]:
                values, planned = [], 0
                for r in runs.rounds:
                    if runs.get(r, cell, run_shape, "layout", name, valid=False) is None:
                        continue
                    planned += 1
                    record = runs.get(r, cell, run_shape, "layout", name)
                    if record is not None:
                        values.append(lane_figures(record, each)["aa"])
                result["cells"].append({"layout": name, "cell": cell, "shape": shape, "lane": each, "ref": "", "figure": "noise", **judge(values, planned, bar, cfg)})
            # gain: the work all lanes of the layout finish per second over today's layout in the same round
            values, planned = [], 0
            for r in runs.rounds:
                if runs.get(r, cell, run_shape, "layout", name, valid=False) is None:
                    continue
                planned += 1
                new = runs.get(r, cell, run_shape, "layout", name)
                old = runs.get(r, cell, shape, "layout", today)
                if new is not None and old is not None:
                    values.append(sum(lane_figures(new, x)["rate"] for x in spec["lanes"]) / sum(lane_figures(old, x)["rate"] for x in cfg["layouts"][today]["lanes"]))
            gain = {"layout": name, "cell": cell, "shape": shape, "n": len(values), "median": None, "lo": None, "hi": None}
            if values:
                gain.update(zip(("median", "lo", "hi"), interval(values)))
            result["gain"].append(gain)
            for judged, ref in spec["judged"].items():
                if judged in paired_only:  # would a paired answer on these cores be the answer of today's cores?
                    p_ref = cfg["aa_lane"]
                    values = []
                    for r in runs.rounds:
                        e = runs.get(r, cell, runs.ref_shape(ref, shape), "alone", ref)
                        p = runs.get(r, cell, runs.ref_shape(p_ref, shape), "alone", p_ref)
                        if e is not None and p is not None:
                            values.append(lane_figures(e, ref)["ba"] / lane_figures(p, p_ref)["ba"])
                    result["interchangeable"].append({"lane": judged, "against": p_ref, "cell": cell, "shape": shape, **judge(values, len(values), bar, cfg)})
    for name in layouts:
        for klass in sorted({spec["class"] for spec in cfg["cells"].values()}):
            if klass not in cfg["layouts"][name].get("classes", [spec["class"] for spec in cfg["cells"].values()]):
                continue
            keys = [(c, s) for c, s in cells if cfg["cells"][c]["class"] == klass]
            outcomes = [row["outcome"] for row in result["cells"] if row["layout"] == name and (row["cell"], row["shape"]) in keys]
            outcomes.append(result["throttle"][name]["outcome"])
            quality = "FAIL" if "FAIL" in outcomes else "PASS" if all(o == "PASS" for o in outcomes) else "UNDECIDED"
            gains = {f"{g['cell']}/{g['shape']}": g for g in result["gain"] if g["layout"] == name and (g["cell"], g["shape"]) in keys}
            deciding = all(cfg["cells"][c].get("deciding", True) for c, _ in keys)
            if name == today:
                verdict = "today's layout"
            elif quality == "FAIL":
                verdict = "NOT WORTH IT"
            elif any(g["median"] is None for g in gains.values()):
                verdict = "UNDECIDED"
            elif all(g["hi"] < cfg["gain_min"] for g in gains.values()) or any(g["hi"] < 1 - bar for g in gains.values()):
                verdict = "NOT WORTH IT"
            elif quality == "PASS" and max(g["lo"] for g in gains.values()) >= cfg["gain_min"] and min(g["lo"] for g in gains.values()) >= 1 - bar:
                verdict = "WORTH IT"
            else:
                verdict = "UNDECIDED"
            if not deciding and name != today:
                verdict = f"information: {verdict.lower()}"
            result["verdicts"].append({"layout": name, "class": klass, "deciding": deciding, "quality": quality, "verdict": verdict,
                                       "gain": {k: [g["median"], g["lo"], g["hi"]] for k, g in gains.items()}})
    failed_today = {v["class"] for v in result["verdicts"] if v["layout"] == today and v["quality"] == "FAIL"}
    for v in result["verdicts"]:
        v["today_fails_too"] = v["layout"] != today and v["class"] in failed_today
    return runs, result


# ---- the text -----------------------------------------------------------------------------------------------------------------------------------------------


def num(value, digits=3):
    return "-" if value is None else f"{value:.{digits}f}"


def ratio(row):
    return "-" if row.get("median") is None else f"{row['median']:.3f} [{row['lo']:.3f}, {row['hi']:.3f}] n={row['n']}"


def table(head, rows):
    widths = [max(len(str(r[i])) for r in [head, *rows]) for i in range(len(head))]
    return ["  ".join(str(c).ljust(w) for c, w in zip(r, widths)).rstrip() for r in [head, *rows]]


def explanation(runs, cfg, set_name):
    """Per cell and shape, every explanatory reading side by side: each layout next to its reference lanes alone. Medians over the valid rounds; none of these decides."""
    lines = []
    host_keys = [
        ("package temperature, max C", "pkg_c_max", 1), ("core temperature, max C", "core_c_max", 1), ("disk read MB/s", "disk_read_mb_s", 2), ("disk write MB/s", "disk_write_mb_s", 2),
        ("disk busy share", "disk_busy_share", 3), ("iowait, measured cores", "iowait_share_watched", 4), ("context switches/s, host", "ctxt_per_s", 0),
        ("runnable tasks, mean", "procs_running_mean", 1), ("available memory, min GB", "mem_available_min_gb", 1), ("swap used, max MB", "swap_used_mb_max", 0),
    ]
    lane_keys = [
        ("clock of the lane, mean MHz", "freq_mhz_mean", 0), ("clock of the lane, min MHz", "freq_mhz_min", 0), ("busy cores of the lane", "busy_cores", 2),
        ("foreign cores on the lane", "foreign_cores", 3), ("core throttle ms", "core_ms", 1), ("package throttle ms", "package_ms", 1), ("core throttle events", "core_count", 1),
        ("package throttle events", "package_count", 1),
    ]
    perf_keys = [
        ("instructions per cycle", "ipc", 2), ("L3 references per 1000 instr.", "llc_ref_per_kinstr", 3), ("L3 misses per 1000 instr.", "llc_miss_per_kinstr", 3),
        ("context switches/s, lane", "ctx_switches_per_s", 0), ("CPU migrations/s, lane", "migrations_per_s", 1), ("page faults/s, lane", "page_faults_per_s", 0),
    ]
    proc_keys = [
        ("rounds/s per process", "rate_per_proc", 2), ("B/A", "ba", 4), ("A/A", "aa", 4), ("A/A spread in a run (p90-p10)", "aa_spread", 4), ("run queue wait share", "run_delay_share", 4),
        ("involuntary switches/s", "invol_switches_per_s", 1), ("voluntary switches/s", "vol_switches_per_s", 1), ("minor faults/s", "minor_faults_per_s", 1),
        ("major faults", "major_faults", 0), ("resident MB, lane", "rss_mb", 0), ("core changes seen", "cpu_moves", 0),
    ]
    middle = lambda values: statistics.median(values) if values else None  # noqa: E731
    for cell, spec in cfg["cells"].items():
        for shape in spec["shapes"]:
            columns = []  # (title, [(record, lane)])
            for name in cfg["sets"][set_name]:
                layout = cfg["layouts"][name]
                alone = [(runs.get(r, cell, runs.ref_shape(ref, shape), "alone", ref), ref) for ref in sorted(set(layout["judged"].values())) for r in runs.rounds]
                beside = [(runs.get(r, cell, runs.effective(name, shape), "layout", name), judged) for judged in layout["judged"] for r in runs.rounds]
                columns.append((f"{name} alone", [(a, b) for a, b in alone if a is not None]))
                columns.append((f"{name} beside", [(a, b) for a, b in beside if a is not None]))
            if not any(picked for _, picked in columns):
                continue
            rows = []
            for label, key, digits in proc_keys:
                rows.append([label] + [num(middle([v for v in (lane_figures(r, x)[key] for r, x in picked) if v is not None]), digits) for _, picked in columns])
            for label, key, digits in lane_keys:
                rows.append([label] + [num(middle([v for v in (r["host"]["lanes"][x][key] for r, x in picked) if v is not None]), digits) for _, picked in columns])
            for label, key, digits in perf_keys:
                rows.append([label] + [num(middle([v for v in ((r.get("perf") or {}).get("lanes", {}).get(x, {}).get(key) for r, x in picked) if v is not None]), digits) for _, picked in columns])
            rows.append(["memory traffic, host GB/s"] + [num(middle([v for v in ((r.get("perf") or {}).get("mem_gb_s") for r, _ in picked) if v is not None]), 2) for _, picked in columns])
            rows.append(["package power W"] + [num(middle([v for v in ((r.get("perf") or {}).get("pkg_w") for r, _ in picked) if v is not None]), 1) for _, picked in columns])
            for label, key, digits in host_keys:
                rows.append([label] + [num(middle([v for v in (r["host"].get(key) for r, _ in picked) if v is not None]), digits) for _, picked in columns])
            for which in ("cpu", "memory", "io"):
                rows.append([f"pressure stall {which}, share"] + [num(middle([v for v in (r["host"]["psi_share"].get(which) for r, _ in picked) if v is not None]), 4) for _, picked in columns])
            rows.append(["other measured cores busy"] + [num(middle([r["host"]["unused_watched_busy_cores"] for r, _ in picked]), 3) for _, picked in columns])
            owner = cpus(cfg["owner_cpus"]) if cfg.get("owner_cpus") else []
            if owner:
                rows.append(["owner cores busy"] + [num(middle([sum(r["host"]["cpu_busy"].get(str(c), r["host"]["cpu_busy"].get(c, 0)) for c in owner) for r, _ in picked]), 2) for _, picked in columns])
            rows.append(["start temperature C"] + [num(middle([r["start_pkg_c"] for r, _ in picked if r.get("start_pkg_c") is not None]), 1) for _, picked in columns])
            rows.append(["gate wait s"] + [num(middle([r["gate_wait_s"] for r, _ in picked]), 1) for _, picked in columns])
            lines += [f"-- cell {cell}, shape {shape}"] + table(["reading (explanation only)"] + [t for t, _ in columns], rows) + [""]
    return lines


def write(out, cfg, set_name, rounds, soaks, stopped=""):
    runs, result = analyse(out, cfg, set_name)
    planned = [u["id"] for r in rounds for u in r] + [u["id"] for u in soaks]
    have = {p.stem for p in (out / "units").glob("*.json")}
    missing = [i for i in planned if i not in have]
    head = "COMPLETE" if not missing else f"INCOMPLETE: {len(missing)} of {len(planned)} planned runs are missing ({stopped or 'see night.log'})"
    env = (out / "env.json").read_text() if (out / "env.json").is_file() else ""
    counters = "counters on" if '"counters": "counters on"' in env else "NO PERF COUNTERS in at least one launch (env.json says why)"
    lines = [head, f"lane layout study {cfg['study']}, set {set_name}, host {cfg['host']}", f"{counters}. Rounds with runs: {len(runs.rounds)} of {cfg['rounds']}. Bar: {cfg['bar']}. Gain needed: {cfg['gain_min']}.", ""]
    lines += ["== 1. Verdicts (quality = slowdown, paired answer, noise, and throttle; gain = finished work per second over today's layout, median [95% interval])", ""]
    rows = []
    for v in result["verdicts"]:
        gains = "  ".join(f"{k.split('/')[1]} {k.split('/')[0]} {num(g[0], 2)} [{num(g[1], 2)}, {num(g[2], 2)}]" for k, g in v["gain"].items())
        note = "" if v["deciding"] else "information only"
        note += " (today's layout fails this class too)" if v["today_fails_too"] else ""
        rows.append([v["layout"], v["class"], v["quality"], v["verdict"], result["throttle"][v["layout"]]["outcome"], gains, note.strip()])
    lines += table(["layout", "class", "quality 1-3", "verdict", "throttle", "gain", "note"], rows) + [""]
    for name in cfg["sets"][set_name]:
        lines.append(f"{name}: {cfg['layouts'][name]['what']} (lanes {' | '.join(cfg['layouts'][name]['lanes'])})")
    lines += ["", "== 2. A/A control (the control lane alone, second run over first): every ratio of a cell and shape is UNDECIDED unless both are clean", ""]
    lines += table(["cell/shape", "work rate", "clean", "B/A answer", "clean"], [[k, ratio(v["rate"]), v["rate"]["clean"], ratio(v["ba"]), v["ba"]["clean"]] for k, v in result["controls"].items()]) + [""]
    lines += ["== 3. Deciding figures, judged lanes: beside over alone (slowdown = work rate, answer = B/A)", ""]
    lines += table(["layout", "cell", "shape", "lane", "alone ref", "figure", "ratio", "outcome", "note"],
                   [[c["layout"], c["cell"], c["shape"], c["lane"], c["ref"], c["figure"], ratio(c), c["outcome"], c.get("note", "")] for c in result["cells"] if c["figure"] != "noise"]) + [""]
    lines += ["== 4. Deciding figures, A/A noise inside every run, every lane (worst lane per layout, cell, and shape; all lanes are in analysis.json)", ""]
    worst = {}
    order = {"FAIL": 0, "UNDECIDED": 1, "PASS": 2}
    for c in result["cells"]:
        if c["figure"] != "noise":
            continue
        key = (c["layout"], c["cell"], c["shape"])
        rank = (order[c["outcome"]], -abs((c["median"] or 1) - 1))
        if key not in worst or rank < worst[key][0]:
            worst[key] = (rank, c)
    lines += table(["layout", "cell", "shape", "worst lane", "A/A", "outcome"], [[*key, c["lane"], ratio(c), c["outcome"]] for key, (_, c) in worst.items()]) + [""]
    lines += ["== 5. Deciding figures, heat: throttled time over run time, with every lane of the layout busy", ""]
    lines += table(["layout", "runs", "runs above the limit", "largest share in a run", "largest share in the sustained run", "pkg max C (runs)", "pkg max C (sustained)", "outcome"],
                   [[n, t["runs"], t["throttled_runs"], num(t["max_share_in_runs"], 4),
                     num(max((s for s in (t["soak_share"] or {}).values() if s is not None), default=None), 4), num(t["pkg_c_max_runs"], 1), num(t["pkg_c_max_soak"], 1), t["outcome"]]
                    for n, t in result["throttle"].items()]) + [""]
    if result["interchangeable"]:
        lines += ["== 5b. Would a paired answer on the extra cores be the answer on today's cores (both alone)? PASS means interchangeable", ""]
        lines += table(["lane", "against", "cell", "shape", "B/A ratio", "outcome"], [[c["lane"], c["against"], c["cell"], c["shape"], ratio(c), c["outcome"]] for c in result["interchangeable"]]) + [""]
    lines += ["== 6. The sustained runs, lane by lane (explanation)", ""]
    rows = []
    for name, record in runs.soaks.items():
        if name not in cfg["sets"][set_name] or not record.get("host"):
            continue
        for lane, f in record["host"]["lanes"].items():
            figures = lane_figures(record, lane)
            perf = ((record.get("perf") or {}).get("lanes") or {}).get(lane, {})
            rows.append([name, lane, num(figures and figures["rate"], 1), num(f["freq_mhz_mean"], 0), num(f["freq_mhz_min"], 0), num(f["core_ms"], 0), num(f["package_ms"], 0),
                         num(f["foreign_cores"], 2), num(perf.get("ipc"), 2), num((record.get("perf") or {}).get("pkg_w"), 1), num(record["host"]["pkg_c_mean"], 1), num(record["host"]["pkg_c_max"], 1)])
    lines += table(["layout", "lane", "rounds/s", "MHz mean", "MHz min", "core ms", "package ms", "foreign", "IPC", "package W", "pkg C mean", "pkg C max"], rows) + [""]
    lines += ["== 7. Explanation, side by side per layout (judged lanes; medians over valid rounds)", ""]
    lines += explanation(runs, cfg, set_name)
    invalid = [(runs.index[k]["id"], "; ".join(w)) for k, w in runs.why.items() if w]
    lines += [f"== 8. Runs not read: {len(invalid)}", ""] + [f"{i}: {w}" for i, w in sorted(invalid)]
    if missing:
        lines += ["", f"== 9. Runs missing: {len(missing)} (first 40)", ""] + missing[:40]
    (out / "analysis.json").write_text(json.dumps({"status": head, **result}, indent=1) + "\n")
    (out / "analysis.txt").write_text("\n".join(lines) + "\n")


def write_smoke(out, cfg, expected, counters):
    """The setup check: every distinct run ran, on its cores, with its readings. It prints no figure."""
    failures, warnings = [], []
    for unit in expected:
        path = out / "units" / f"{unit['id']}.json"
        if not path.is_file():
            failures.append(f"{unit['id']}: did not run")
            continue
        record = json.loads(path.read_text())
        for why in problems(record, cfg):
            (warnings if why.startswith(("foreign load", "swapping", "available memory")) else failures).append(f"{unit['id']}: {why}")
        host = record.get("host") or {}
        if not host or host.get("pkg_c_max") is None or not host.get("psi_share") or any(f["freq_mhz_mean"] is None or f["core_ms"] is None for f in host["lanes"].values()):
            failures.append(f"{unit['id']}: a host reading is missing (temperature, pressure, clock, or throttle)")
        if counters:
            perf = record.get("perf")
            if not perf or perf.get("mem_gb_s") is None or perf.get("pkg_w") is None or any(v.get("ipc") is None for v in perf["lanes"].values()):
                failures.append(f"{unit['id']}: a perf counter is missing")
    head = "SMOKE PASSED" if not failures else "SMOKE FAILED"
    lines = [head, f"{cfg['study']}: {len(expected)} distinct runs, perf counters {'on' if counters else 'OFF (see env.json)'}. This is a setup check: it holds no result.", ""]
    lines += [f"failure: {f}" for f in failures] + [f"warning: {w}" for w in warnings]
    # the whole analysis runs on the smoke runs too, into nothing, so that a fault in it shows before the study
    try:
        for set_name in cfg["sets"]:
            runs, _ = analyse(out, cfg, set_name)
            explanation(runs, cfg, set_name)
    except Exception as exc:  # noqa: BLE001
        head = lines[0] = "SMOKE FAILED"
        lines.append(f"failure: the analysis raised {type(exc).__name__}: {exc}")
    (out / "analysis.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:2]), flush=True)
    return head == "SMOKE PASSED"


if __name__ == "__main__":
    folder, label = Path(sys.argv[1]), sys.argv[2]
    config = json.loads((HERE / "config.json").read_text())
    sys.path.insert(0, str(HERE))
    import study

    name = label.removesuffix("-r2")
    write(folder, config, name, study.schedule(config, name), study.soak_units(config, name), stopped="analysed by hand")
