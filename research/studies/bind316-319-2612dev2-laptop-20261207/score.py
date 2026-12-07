#!/usr/bin/env python3
"""score.py STUDY OUTDIR: the verdicts of PREREG-316.md and PREREG-319.md, written before any timed run.

Per unit, figure and metric: B/A and the A/A control Z/A through ab.py (round 0 dropped, throttle and start-temperature pair rules, the
laptop interference log, the median of the per-round ratios with its 95% bootstrap interval). Prints the report (markdown) and writes
OUTDIR/verdict.json, OUTDIR/ab.txt and OUTDIR/noise.jsonl. Exit 3 when a figure is INVALID or WEAK (for the rehearsal: a check failed).
"""
import collections
import glob
import json
import math
import os
import re
import statistics
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
study, outdir = sys.argv[1], os.path.abspath(sys.argv[2])
DRY = os.environ.get("KIT_DRYRUN") == "1"
MIN_PAIRS = int(os.environ["KIT_MIN_PAIRS"])
WIDTH = float(os.environ["KIT_MAX_WIDTH"])
ENGINE = os.environ["KIT_ENGINE_PREFIX"]
ENGINE_A = os.environ["KIT_A_ENGINE_PREFIX"]


def engine_want(unit, arm):
    """The engine prefix an arm must report: the released wheel (arms A and Z of the vertex units) and the other wheel are different builds."""
    return ENGINE_A if unit != "d316" and arm != "B" else ENGINE
AA_BAND = (0.97, 1.03)
UNITS = {"316": ["d316"], "319": ["n100", "n1m", "j1m"]}
UNITS["smoke"] = UNITS["316"] + UNITS["319"]
FIGS = {"d316": ("li",), "n100": ("g1", "e2", "l3d"), "n1m": ("m1",), "j1m": ("m1",)}
GATING = ("wall_s", "cpu_s")
INFO = ("hwm_mib", "anon_mib")
LABEL = {
    "d316/li": "native, insert_arrow, 491,520 rows of 10 columns: date32 (B) against int32 (A)",
    "n100/g1": "native, insert_dataframe, 100,000 vertices of 4 columns",
    "n100/e2": "native, insert_arrow, 100,000 vertices with a 64-dimension vector",
    "n100/l3d": "native, insert_arrow, 100,000 vertices with a 96-dimension vector",
    "n1m/m1": "native, insert_dataframe, 1,000,000 vertices of 4 columns",
    "j1m/m1": "JVM, insert_dataframe, 1,000,000 vertices of 4 columns",
}

records = []
for f in sorted(glob.glob(os.path.join(outdir, "raw", "*.[0-9][0-9].json"))):
    rec = json.load(open(f))
    unit = os.path.basename(f).split(".")[0]
    rec["unit"] = unit
    if os.path.exists(os.path.join(outdir, "raw", f"{unit}.r{rec['round']:02d}.done")) or study == "smoke":
        records.append(rec)


def wrong(rec):
    return [m for f in rec["figs"].values() for m in f.get("digest_bad", [])]


failed = [f"{r['unit']} {r['arm']} round {r['round']}: {r.get('error', '')} {'; '.join(wrong(r)[:3])}".strip() for r in records if not r["ok"] or wrong(r)]
good = [r for r in records if r["ok"] and not wrong(r)]

# the interference samples of the window this study ran in
noise_path = os.path.join(outdir, "noise.jsonl")
samples = []
spans = [(f["t0"], f["t1"]) for r in good for f in r["figs"].values()]
if not DRY and spans:
    lo, hi = min(s[0] for s in spans) - 60, max(s[1] for s in spans) + 60
    with open(os.path.expanduser(os.environ["KIT_NOISE"])) as f:
        for line in f:
            try:
                x = json.loads(line)
            except ValueError:
                continue
            if lo <= x.get("ts", 0) <= hi:
                samples.append(x)
    with open(noise_path, "w") as f:
        f.write("".join(json.dumps(x) + "\n" for x in samples))
os.makedirs(os.path.join(outdir, "fig"), exist_ok=True)
abtext = []


def unit_checks(unit, recs):
    """Why the unit cannot be read at all (an empty list: it can)."""
    bad = []
    if not recs:
        return ["no finished cell"]
    for arm in sorted({r["arm"] for r in recs}):
        engines = sorted({r["identity"]["engine"] for r in recs if r["arm"] == arm})
        if len(engines) != 1 or not engines[0].startswith(engine_want(unit, arm)):
            bad.append(f"arm {arm}: the engine is not one {engine_want(unit, arm)} build in every cell: {engines}")
    if len({tuple(r["identity"]["cpus"]) for r in recs}) != 1:
        bad.append("the cells did not all run on the same cpus")
    if any(not r["identity"]["from_tree"] for r in recs):
        bad.append("a cell did not import its pinned wheel")
    for r in recs:
        who = f"{r['arm']} round {r['round']}"
        for fig, f in r["figs"].items():
            # the route and the log are recorded and reported, never a validity rule (amendment of 2026-12-07 after the first rehearsal)
            if f["throttle_ms"] is None and not DRY:
                bad.append(f"{who} {fig}: the throttle counters cannot be read")
            if unit == "d316":
                want = "date32[day]" if r["arm"] == "B" else "int32"
                if f["route"]["column_type"] != want:
                    bad.append(f"{who}: the column has type {f['route']['column_type']}, arm {r['arm']} wants {want}")
    return sorted(set(bad))[:8]


def ab(name, rows):
    if not rows:
        return None
    path = os.path.join(outdir, "fig", f"{name}.jsonl")
    with open(path, "w") as f:
        f.write("".join(json.dumps(x) + "\n" for x in rows))
    cmd = [sys.executable, "-I", "-B", os.path.join(HERE, "ab.py"), path]
    if not DRY:
        cmd += ["--noise", noise_path]
    out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
    abtext.append(f"== {name}\n{out}")
    found = re.search(r"clean pairs (\d+)", out)
    pairs = int(found.group(1)) if found else 0
    m = re.search(r"median ratio B vs A ([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", out)
    med, low, high = (float(x) for x in m.groups()) if m else (None, None, None)
    reasons = re.search(r"dropped by reason: (.*)", out)
    return {"pairs": pairs, "med": med, "lo": low, "hi": high, "collision": "COLLISION:" in out, "dropped": reasons.group(1) if reasons else ""}


def usable(x):
    return bool(x and x["pairs"] >= MIN_PAIRS and x["med"] is not None)


def narrow(x):
    return usable(x) and x["hi"] - x["lo"] <= WIDTH * max(1.0, x["med"])


def fmt(x):
    if not x:
        return "- | -"
    return f"{x['pairs']} | " + (f"{x['med']:.3f} [{x['lo']:.3f}, {x['hi']:.3f}]" if x["med"] is not None else "-")


def span(values, digits=3):
    return f"{statistics.median(values):.{digits}f} ({min(values):.{digits}f} to {max(values):.{digits}f})" if values else "-"


def mann_whitney(a, b):
    """Two-sided p of the Mann-Whitney U test, normal approximation with the tie correction."""
    if len(a) < 3 or len(b) < 3:
        return None
    pooled = sorted([(v, 0) for v in a] + [(v, 1) for v in b])
    ranks, ties, i = [0.0] * len(pooled), 0.0, 0
    while i < len(pooled):
        j = i
        while j < len(pooled) and pooled[j][0] == pooled[i][0]:
            j += 1
        for k in range(i, j):
            ranks[k] = (i + j + 1) / 2.0
        ties += (j - i) ** 3 - (j - i)
        i = j
    n1, n2, n = len(a), len(b), len(pooled)
    u = sum(r for r, (_, g) in zip(ranks, pooled) if g == 0) - n1 * (n1 + 1) / 2.0
    var = n1 * n2 / 12.0 * ((n + 1) - ties / (n * (n - 1)))
    if var <= 0:
        return 1.0
    z = max(0.0, abs(u - n1 * n2 / 2.0) - 0.5) / math.sqrt(var)
    return math.erfc(z / math.sqrt(2.0))


def verdict_of(unit, x):
    if unit == "d316":
        return "WITHIN" if x["hi"] <= 1.10 else "COSTS-MORE" if x["lo"] > 1.10 else "GRAY"
    if x["hi"] < 0.90:
        return "FASTER"
    if x["lo"] >= AA_BAND[0] and x["hi"] <= AA_BAND[1]:
        return "NO-CHANGE"
    return "SLOWER" if x["lo"] > AA_BAND[1] else "GRAY"


def row(r, fig, arm, metric):
    f = r["figs"][fig]
    return {"round": r["round"], "arm": arm, "value": f[metric], "t0": f["t0"], "t1": f["t1"], "pkg_c": r["meta"]["pkg_c"],
            "throttle_ms": f["throttle_ms"] or 0, "ncores": f["ncores"]}


try:
    not_run = json.load(open(os.path.join(outdir, "not-run.json")))
except OSError:
    not_run = []
try:
    stopped = json.load(open(os.path.join(outdir, "stopped.json")))
except OSError:
    stopped = {}

title = {"316": "A date column against a numeric column (arcadedb-python 316)", "319": "Vertex loads with the write-ahead log on in both arms (arcadedb-python 319)",
         "smoke": "Rehearsal (never a result)"}[study]
print(f"# {title}\n")
print("Ratios are arm / A; below 1.00 the arm needs less time, CPU or memory. Round 0 is dropped by ab.py.\n")
if study != "316":
    print(f"Vertex units: arms A and Z run the released wheels {os.environ['KIT_A_VERSION']} (engine {ENGINE_A}), arm B the wheels {os.environ['KIT_VERSION']} (engine {ENGINE}): B / A holds every change between the two, not #335 alone.\n")
result = {"figures": {}, "weak_units": [], "invalid_units": {}, "failed_cells": failed, "checks_ok": {}, "not_run": not_run, "stopped": stopped}
for unit in UNITS[study]:
    if unit in not_run:
        print(f"## {unit}\n\nNot run: its rehearsal did not pass.\n")
        continue
    recs = [r for r in good if r["unit"] == unit]
    checks = unit_checks(unit, recs)
    if study == "smoke":
        uncovered = [r for r in recs for f in r["figs"].values() if not DRY and not any(f["t0"] - 5 <= s["ts"] <= f["t1"] + 5 for s in samples)]
        if uncovered:
            checks.append(f"{len(uncovered)} figures have no interference sample")
        if len(recs) != 6 or any(f.startswith(unit + " ") for f in failed):
            checks.append(f"{len(recs)} good cells of 6")
        result["checks_ok"][unit] = not checks
    if checks:
        result["invalid_units"][unit] = checks
    for fig in FIGS[unit]:
        key = f"{unit}/{fig}"
        have = [r for r in recs if fig in r["figs"]]
        print(f"## {key}: {LABEL[key]}\n\n| pair | metric | role | clean pairs | median ratio [95% CI] | dropped pairs |\n|---|---|---|---|---|---|")
        table = {}
        for num in "ZB":
            for metric in GATING + INFO:
                rows = [row(r, fig, "A" if r["arm"] == "A" else "B", metric) for r in sorted(have, key=lambda r: (r["round"], r["arm"])) if r["arm"] in (num, "A")]
                x = table[(num, metric)] = ab(f"{unit}-{fig}-{num}vA-{metric}", rows)
                role = "A/A" if num == "Z" else "gating" if metric in GATING else "info"
                print(f"| {num} / A | {metric} | {role} | {fmt(x)} | {x['dropped'] if x else ''} |")
        print("\nLevels, median (min to max) of every finished round:\n\n| level | A | B | Z |\n|---|---|---|---|")
        by_arm = {arm: [r["figs"][fig] for r in have if r["arm"] == arm] for arm in "ABZ"}
        levels = (("rows per second", lambda f: f["rows"] / f["wall_s"], 0), ("CPU microseconds per row", lambda f: 1e6 * f["cpu_s"] / f["rows"], 2),
                  ("seconds", lambda f: f["wall_s"], 3), ("CPU seconds", lambda f: f["cpu_s"], 3), ("peak RSS MiB", lambda f: f["hwm_mib"], 1),
                  ("RssAnon MiB", lambda f: f["anon_mib"], 1))
        for name, fn, digits in levels:
            print(f"| {name} | " + " | ".join(span([fn(f) for f in by_arm[a] if f["wall_s"] > 0], digits) for a in "ABZ") + " |")
        for metric in GATING:
            values = {a: [r["figs"][fig][metric] for r in have if r["arm"] == a and r["round"] > 0] for a in "ABZ"}
            p = mann_whitney(values["A"], values["B"])
            print(f"\nMann-Whitney U, B against A, {metric}, rounds after 0, n = {len(values['A'])} and {len(values['B'])}: p = {'-' if p is None else format(p, '.3g')}")
        if have:
            routes = {a: collections.Counter(r["figs"][fig]["route"]["label"] for r in have if r["arm"] == a) for a in "ABZ"}
            print("\nRoute of the load, number of cells per route (recorded by an untimed probe, not a validity rule): " +
                  "; ".join(f"{a}: " + (", ".join(f"{k} {n}" for k, n in sorted(c.items())) or "-") for a, c in routes.items()))
            if unit == "d316":
                print(f"\nRoute of the date column: arm B (date32) took {dict(routes['B'])}, arm A (int32) took {dict(routes['A'])}; the ratios below are the cost of the route each takes on this wheel.")
            else:
                wal = {a: [r["figs"][fig]["wal"]["bytes"] for r in have if r["arm"] == a] for a in "ABZ"}
                print("\nBytes appended to the *.wal files by the 500-row probe, median of the cells: " + ", ".join(f"{a} {statistics.median(v):.0f}" for a, v in wal.items() if v))
        print("\n| metric | verdict |\n|---|---|")
        for metric in GATING:
            aa, ba = table[("Z", metric)], table[("B", metric)]
            clean_aa = not usable(aa) or aa["lo"] <= 1.0 <= aa["hi"] or (AA_BAND[0] <= aa["lo"] and aa["hi"] <= AA_BAND[1])
            if study == "smoke":
                v = "not read (rehearsal)"
            elif checks:
                v = "INVALID (the unit's checks)"
            elif any(t and t["collision"] for t in (aa, ba)):
                v = "INVALID (another timed job overlapped)"
            elif not clean_aa:
                v = "INVALID (A/A not clean)"
            elif not (narrow(aa) and narrow(ba)):
                v = "WEAK"
                result["weak_units"].append(unit)
            else:
                v = verdict_of(unit, ba)
            result["figures"][f"{key}/{metric}"] = {"verdict": v, "BA": ba, "ZA": aa}
            print(f"| {metric} | {v} |")
        print()

result["weak_units"] = sorted(set(result["weak_units"]))
unread = [k for k, v in result["figures"].items() if v["verdict"] == "WEAK" or v["verdict"].startswith("INVALID")]
if study == "smoke":
    ok = bool(result["checks_ok"]) and all(result["checks_ok"].values())
    result["decision"] = "READ" if ok else "NOT-READ-FULLY"
else:
    result["decision"] = "READ" if result["figures"] and not unread and not failed and not not_run else "NOT-READ-FULLY"
result["rerun_allowed"] = study != "smoke" and result["decision"] != "READ"
print("## Checks\n")
for unit, why in result["invalid_units"].items():
    print("\n".join(f"- {unit}: {x}" for x in why))
if not result["invalid_units"]:
    print("No unit check failed.")
if study == "smoke":
    print("\n" + ", ".join(f"{u} {'PASS' if good_ else 'FAIL'}" for u, good_ in result["checks_ok"].items()))
for unit, why in stopped.items():
    print(f"- {unit} stopped early: {why}")
if failed:
    print("\nFailed cells:\n\n" + "\n".join("- " + x for x in failed))
if good:
    print("\nIdentity, first finished cell of each unit and arm:\n")
    seen = set()
    for r in good:
        if (r["unit"], r["arm"]) not in seen:
            seen.add((r["unit"], r["arm"]))
            print(f"- {r['unit']} {r['arm']}: {json.dumps(r['identity'], sort_keys=True)}")
print(f"\nDecision: {result['decision']}")
with open(os.path.join(outdir, "verdict.json"), "w") as f:
    json.dump(result, f, indent=1)
with open(os.path.join(outdir, "ab.txt"), "w") as f:
    f.write("\n".join(abtext))
sys.exit(0 if result["decision"] == "READ" else 3)
