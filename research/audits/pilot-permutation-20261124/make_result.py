#!/usr/bin/env python3
"""make_result.py: write the texts of the result of the pilot of mmdbbench#164 from the rows files, the analysis files, analyze.py, and the registration as posted.

Run (stdlib only):
  uv run --no-project python -I -B make_result.py --prereg prereg_posted.md --results DIR --out-dir DIR
`prereg_posted.md` is the body of the registration comment on #164 (gh api repos/humemai/mmdbbench/issues/comments/7131678713 --jq .body).
It runs analyze.py --interim for L1 to L4 into DIR/<leg>-interim-posthoc (new folders; the registered analysis outputs are only read).
Writes RESULT-pilot164.md (private), POST-pilot164-result.md (public, #164), and POST-humemops480-heat.md (humem-ops#480). Every check is an assert: no text is written if one fails.
"""
import argparse
import datetime as dt
import glob
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LEGS = ("L1", "L2", "L3", "L4")
ALL = ("L0",) + LEGS + ("H",)


def load(name):
    spec = importlib.util.spec_from_file_location("pilot_" + name, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def utc(t, fmt="%H:%M"):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime(fmt)


def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def pct(v, p=2):
    return f"{v * 100:.{p}f}"


def iv(f, lo, hi):
    return f"{f:.4f} [{lo:.4f}, {hi:.4f}]"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prereg", required=True)
    ap.add_argument("--results", required=True)
    ap.add_argument("--out-dir", required=True)
    a = ap.parse_args()
    an = load("analyze")
    plan = an.plan
    prereg = read(a.prereg)
    band = an.BAND * 100

    # ---- hashes against the lock block of the posted registration ------------------------------------------------------------------------------------------
    locked_orders = dict(re.findall(r"sha256 of `orders/(order-\w+\.json)` \| `([0-9a-f]{64})`", prereg))
    locked_files = {n: h for h, n in re.findall(r"^([0-9a-f]{64})  (\S+)$", prereg, re.M)}
    for n in ("analyze.py", "plan.py"):
        assert sha(os.path.join(HERE, n)) == locked_files[n], n
    rows, units, analysis = {}, {}, {}
    for leg in ALL:
        base = os.path.join(a.results, "pilot164-" + leg.lower())
        assert sha(os.path.join(base, "order.json")) == locked_orders[f"order-{leg}.json"], leg
        for n in ("pilot_run.py", "probes.py", "run_ab.sh"):
            assert sha(os.path.join(base, n)) == locked_files["study/" + n], (leg, n)
        order = json.loads(read(os.path.join(base, "order.json")))
        units[leg] = order
        loaded, bad, dup, files = an.load_rows([base])
        assert loaded and not bad and not dup, (leg, bad, dup)
        rows[leg] = loaded
        assert not glob.glob(os.path.join(base, "order-t*.json")), "a top-up exists: this script does not read it"
        analysis[leg] = json.loads(read(os.path.join(a.results, f"pilot164-{leg.lower()}-analysis", "analysis.json")))

    # ---- validity facts from the rows and the end records ----------------------------------------------------------------------------------------------------
    facts = {}
    for leg in ALL:
        rs = list(rows[leg].values())
        assert all(r["status"] in ("ok", "partial") for r in rs), leg
        assert all(r["status"] == "ok" for r in rs if r["role"] != "busy"), leg
        assert all(r["cpus_allowed"] == r["cpus_expected"] is not None for r in rs), leg
        assert all(r["gate_ok"] is True and r["throttle_ms"] is not None and not r["test_hooks"] for r in rs), leg
        starts = {}
        for r in rs:
            if r["lane"] != "solo":
                starts.setdefault(r["unit"], []).append(r["t_start"])
        cover = []
        for u in units[leg]["units"]:
            if u["kind"] != "perm":
                continue
            t = rows[leg][(u["id"], u["position"])]
            for lane, role in plan.lane_roles(u).items():
                if role in ("target", "none"):
                    continue
                n = rows[leg][(u["id"], lane)]
                cover.append((min(t["t_end"], n["t_end"]) - max(t["t_start"], n["t_start"])) / (t["t_end"] - t["t_start"]))
        facts[leg] = {"rows": len(rs), "units": len(units[leg]["units"]), "throttled": sum(1 for r in rs if r["throttle_ms"] > 0), "pkg_max": max(r["pkg_c_max"] for r in rs),
                      "gate_wait": max(r["gate_wait_s"] for r in rs), "first": min(r["t_start"] for r in rs), "last": max(r["t_end"] for r in rs),
                      "sync": max((max(v) - min(v) for v in starts.values()), default=0.0), "cover": min(cover) if cover else None}
        if leg != "H":
            assert facts[leg]["throttled"] == 0, leg
            assert {u["id"] for u in units[leg]["units"]} == {k[0] for k in rows[leg]}, leg
    evidence, requeued = {}, []
    for leg in ALL:
        for ev in sorted(glob.glob(os.path.join(a.results, "pilot164-" + leg.lower(), "*", "lane-evidence.json"))):
            d = os.path.dirname(ev)
            e = json.loads(read(ev))
            evidence[(leg, os.path.basename(d))] = e
            assert e["halted_by"] is None, ev
            assert all(c["job"].startswith(f"pilot164-{leg.lower()}@") for c in e.get("host_co_runners", [])), ev
            if re.search(r"-r\d+$", os.path.basename(d)):
                requeued.append((leg, os.path.basename(d)))
    assert requeued == [("L1", "s4-c1-r2"), ("L1", "s4-c2-r2"), ("L1", "s4-c3-r2")], requeued
    norows = [k for k in evidence if not os.path.exists(os.path.join(a.results, "pilot164-" + k[0].lower(), k[1], "rows.jsonl"))]
    assert norows == [("L1", "s4-c1")], norows
    log = read(os.path.join(a.results, "pilot164-l1", "night.log")).splitlines()
    fail_i = next(i for i, x in enumerate(log) if "rendezvous failed" in x)
    assert "exit 4" in log[fail_i] and "s4-c1" in log[fail_i - 1]
    t_claim, t_fail = log[fail_i - 1].split()[0][:5], log[fail_i].split()[0][:5]
    wait_min = evidence[("L1", "s4-c1")]["sampled_s"] / 60
    rate = int(re.search(r"limit of (\d+) write calls per hour", prereg).group(1))
    gate_c = int(re.search(r"package is at most (\d+) C", prereg).group(1))

    # ---- interim read, computed now ----------------------------------------------------------------------------------------------------------------------------
    interim = {}
    for leg in LEGS:
        out = os.path.join(a.results, f"pilot164-{leg.lower()}-interim-posthoc")
        subprocess.run([sys.executable, "-I", "-B", os.path.join(HERE, "analyze.py"), "--order", os.path.join(HERE, "orders", f"order-{leg}.json"), "--rows",
                        os.path.join(a.results, "pilot164-" + leg.lower()), "--out-dir", out, "--interim"], check=True, capture_output=True)
        interim[leg] = [r["verdict"] for r in json.loads(read(os.path.join(out, "analysis.json")))["results"]]
        assert interim[leg] == ["NO-EARLY-FAIL"], (leg, interim[leg])

    # ---- the verdicts --------------------------------------------------------------------------------------------------------------------------------------------
    res = {}
    for leg in LEGS:
        assert len(analysis[leg]["results"]) == 1 and not analysis[leg]["invalid_units"], leg
        r = analysis[leg]["results"][0]
        assert r["n_invalid"] == 0 and r["n_valid"] == r["n_planned"] and not r["invalid"] and not r["design_problems"], leg
        res[leg] = r
    got = {leg: (res[leg]["verdict"], list(analysis[leg]["classes"].values())[0]) for leg in LEGS}
    assert got == {"L1": ("UNDECIDED", "UNDECIDED"), "L2": ("PASS", "PROBE-PASS"), "L3": ("UNDECIDED", "UNDECIDED"), "L4": ("UNDECIDED", "UNDECIDED")}, got
    heat = analysis["H"]
    assert heat["verdict"] == "HEAT-FAIL"

    def meaning(prefix, col):
        line = next(x for x in prereg.splitlines() if x.startswith("| " + prefix))
        return [c.strip() for c in line.strip().strip("|").split("|")][col]

    m_l1 = meaning("L1 compute", 2)
    m_l2 = meaning("L2 bandwidth", 1)
    m_l34 = meaning("L3 and L4", 1)
    m_h = meaning("H heat", 2)
    assert m_l1.startswith("the calibration is not reproduced") and m_l2.startswith("PROBE-PASS:") and m_l34.startswith("no verdict of their own") and m_h.startswith("HEAT-FAIL:")
    s6 = f"A PROBE-PASS says that this method recovered the absolute figure of that probe within {band:g} percent. It does not say that a real cell of the class would pass."
    assert s6 in prereg
    for leg, level in (("L3", "membw"), ("L4", "io")):
        lo, hi = analysis[leg]["results"][0]["interference"][level]["interval"]
        assert lo < 1 - an.BAND and hi > 1, (leg, level)

    def spreads(leg, kind="solo"):
        return res[leg]["reference"][kind]["spread"]

    def endstart(leg, kind="solo"):
        k = res[leg]["reference"][kind]
        return abs(k["median_end"] / k["median_start"] - 1)

    def why_ref(leg):
        bad = [f"{s} {pct(spreads(leg)[s])}" for s in ("start", "end") if spreads(leg)[s] > an.BAND]
        text = ("solo set spread over the limit of " + f"{band:g} percent: " + " and ".join(bad) + " percent") if bad else ""
        if endstart(leg) > an.BAND:
            text += f"; start and end solo medians differ by {pct(endstart(leg))} percent"
        return text

    r2 = res["L2"]
    shares = [x["share"] for x in heat["lanes"]]
    hmax = sorted({x["pkg_c_max"] for x in heat["lanes"]})
    hwall = round(min(x["wall_s"] for x in heat["lanes"]))
    probe = {"L1": "`cpu`", "L2": "`membw`", "L3": "`cpu`", "L4": "`cpu`"}
    verdicts = table(["Leg", "Target", "Verdict", "Why"], [
        ["L1", "`cpu`", "UNDECIDED", why_ref("L1")],
        ["L2", "`membw`", "PROBE-PASS", f"{r2['ratio_full']:.4f} of solo, half-width {pct(r2['half_width'])} percent (both limits {band:g} percent)"],
        ["L3", "`cpu`", "UNDECIDED", why_ref("L3") + f"; half-width {pct(res['L3']['half_width'])} percent, also over {band:g}"],
        ["L4", "`cpu`", "UNDECIDED", why_ref("L4")],
        ["H", "heat", "HEAT-FAIL", f"each lane throttled {pct(min(shares))} to {pct(max(shares))} percent of {hwall} s (limit {an.THROTTLE_SHARE * 100:g}), package {'/'.join(f'{v:g}' for v in hmax)} C (limit {an.HEAT_MAX_C:g})"]])
    assert res["L3"]["half_width"] > an.BAND and why_ref("L3")

    figures = table(["Leg", "Idle neighbour over full-width solo", "Half-width, percent", "Over two-CPU alone", "Two-CPU alone over full width"],
                    [[f"{leg} {probe[leg]}", iv(res[leg]["ratio_full"], *res[leg]["ratio_full_interval"]), pct(res[leg]["half_width"]), f"{res[leg]['ratio_two_cpus']:.4f}", f"{res[leg]['width_ratio']:.4f}"] for leg in LEGS])
    eff_rows, widest = [], None
    for leg in LEGS:
        for level, v in res[leg]["interference"].items():
            lo, hi = v["interval"]
            assert lo < 1 < hi, (leg, level)
            if widest is None or hi - lo > widest[1] - widest[0]:
                widest = (lo, hi)
            eff_rows.append([f"{leg} {probe[leg]}", f"`{level}`", "x" + iv(v["factor"], lo, hi)])
    effects = table(["Leg and target", "Neighbour", "Factor [95 percent interval]"], eff_rows)
    positions = table(["Leg", "`compare1`", "`compare2`", "`compare3`"],
                      [[leg] + [f"x{res[leg]['position_effects'][p]:.4f}" for p in plan.LANES] for leg in ("L1", "L3", "L4")])
    assert "position_effects" not in res["L2"]
    assert r2["ratio_full_interval"][0] < 1 - an.BAND

    ref_rows = []
    for leg in LEGS:
        k, k2 = res[leg]["reference"]["solo"], res[leg]["reference"]["alone2"]

        def mark(v):
            return pct(v) + (" (over)" if v > an.BAND else "")
        ref_rows.append([f"{leg} {probe[leg]}", mark(k["spread"]["start"]), mark(k["spread"]["end"]), mark(endstart(leg)), f"{pct(k2['spread']['start'])} / {pct(k2['spread']['end'])}"])
    reftab = table(["Leg", "Solo start set", "Solo end set", "Start vs end median", "Two-CPU alone start / end (not in the rule)"], ref_rows)
    cpu_legs = ("L1", "L3", "L4")
    n_sets = sum(1 for leg in cpu_legs for s in ("start", "end"))
    n_trip = sum(1 for leg in cpu_legs for s in ("start", "end") if spreads(leg)[s] > an.BAND)
    n_trip_bw = sum(1 for s in ("start", "end") if spreads("L2")[s] > an.BAND)
    assert n_trip_bw == 0
    solo_rows = []
    for leg in cpu_legs + ("L2",):
        for u in units[leg]["units"]:
            if u["kind"] == "solo":
                solo_rows.append((leg, u["set"], u["id"], rows[leg][(u["id"], "solo")]))
    cpu_runs = [r["figure"] for leg, _, _, r in solo_rows if leg in cpu_legs]
    runs_per_set = {len(res[leg]["reference"]["solo"]["sets"][s]) for leg in LEGS for s in ("start", "end")}
    assert len(runs_per_set) == 1
    runs_per_set = runs_per_set.pop()

    day = []
    for leg in cpu_legs:
        for s in ("start", "mid", "end"):
            sel = [r for lg, st, _, r in solo_rows if lg == leg and st == s]
            day.append((min(r["t_start"] for r in sel), leg, s, len(sel), an.median([r["figure"] for r in sel])))
    day.sort()
    first = day[0][4]
    daytab = table(["Start, UTC", "Leg and set", "Runs", "Median over the first set"], [[utc(t), f"{leg} {s}", n, f"{m / first:.4f}"] for t, leg, s, n, m in day])
    meds = [d[4] / first for d in day]

    def driftline(leg):
        lo, hi = res[leg]["fit"]["interval"][-1]
        assert res[leg]["fit"]["names"][-1] == "drift"
        import math
        return iv(res[leg]["drift_over_pilot"], math.exp(lo), math.exp(hi))

    def mid(leg, kind):
        k = res[leg]["reference"][kind]
        return k["mid"] / k["median"]
    drifttab = table(["Leg", "Model drift term over the leg [interval]", "Middle solo over reference", "Middle two-CPU over reference"],
                     [[f"{leg} {probe[leg]}", "x" + driftline(leg), f"{mid(leg, 'solo'):.4f}", f"{mid(leg, 'alone2'):.4f}"] for leg in LEGS])

    hunit = units["H"]["units"][0]
    heat_rows = []
    for x in heat["lanes"]:
        heat_rows.append([f"`{x['lane']}`", f"`{hunit['streams'][x['lane']].split(':')[-1]}`", f"{x['throttle_ms'] / 1000:.1f}", pct(x["share"]), f"{x['pkg_c_start']:g} / {x['pkg_c_max']:g}"])
    heattab = table(["Lane", "Probe", "Throttled, s", "Share, percent", "Package at start / max, C"], heat_rows)
    ns = [str(res[leg]["n_valid"]) for leg in LEGS]
    permn = ", ".join(ns[:-1]) + ", and " + ns[-1]
    for (leg, d), e in evidence.items():
        if leg in LEGS + ("H",) and (leg, d) not in norows:
            assert e["foreign_trees"] == 0, (leg, d)
    two_busy_max = max(facts[leg]["pkg_max"] for leg in LEGS)
    gate_max = max(facts[leg]["gate_wait"] for leg in LEGS)
    sync_max = max(facts[leg]["sync"] for leg in ALL if leg != "H")
    cover_min = min(facts[leg]["cover"] for leg in LEGS)
    cover_text = f"{int(cover_min * 10000) / 100:.2f}"
    sync_text = f"{(int(sync_max * 100) + 1) / 100:.2f}"
    assert sync_max < 1.0 and cover_min >= an.COVER_MIN
    t0, t1 = min(f["first"] for f in facts.values()), max(f["last"] for f in facts.values())
    box = {u["box_s"] for leg in LEGS for u in units[leg]["units"]}
    assert len(box) == 1
    box = box.pop()

    # ---- the public text ---------------------------------------------------------------------------------------------------------------------------------------
    p = []
    p.append("# Result of the pilot of permuted neighbours (#164): legs L0 to L4 and the heat run H")
    p.append(f"I ran the registered legs on the mini from {utc(t0, '%Y-%m-%d %H:%M')} to {utc(t1, '%Y-%m-%d %H:%M')} UTC. L2, the `membw` stand-in on `compare1`, is a PROBE-PASS. L1 is UNDECIDED, and so is the `cpu` target of L3 and of L4. The heat run is HEAT-FAIL. L5 and L6, the legs with real cells, have not run. Every verdict is read by the registered rules, from the output of the registered `analyze.py`.")
    p.append("## Verdicts")
    p.append(verdicts)
    p.append("## What each outcome means (section 5 of the registration)")
    p.append(f"- **L1, UNDECIDED:** \"{m_l1}\".\n- **L2, PROBE-PASS:** \"{m_l2.split(': ', 1)[1]}\". Section 6 limits it: \"{s6}\" The pass rule is on the estimate and the half-width. The lower end of this interval, {r2['ratio_full_interval'][0]:.4f}, is below {1 - an.BAND:g}.\n- **L3 and L4:** \"{m_l34}\". The effects are in the table below. The intervals of the `membw` and `io` effects include 1 and reach below {1 - an.BAND:g}, so they neither show a move nor rule one out. The `cpu` target of both legs stays UNDECIDED.\n- **H, HEAT-FAIL:** for the 26.12.1 pass, \"{m_h.split(': ', 1)[1]}\".\n- **L5 and L6:** not run, so there is no verdict for disk I/O or for cache and latency.")
    p.append("For the 26.12.1 small pass this means:\n\n- It may not use three busy compare lanes. The limit is two busy lanes plus a light one.\n- It may not take an absolute figure of a compute cell from a compare lane until the L1 result is understood.\n- The L2 result is about the probe on `compare1` beside idle and compute neighbours. By itself it moves no real cell off the solo lane.\n- The pilot asked about absolute figures only, so it changes nothing about other uses of the compare lanes beyond the heat limit.")
    p.append("## Idle-neighbour figure")
    p.append(figures)
    p.append("## Neighbour effects")
    p.append(effects)
    p.append(f"Each of these intervals includes 1. That does not show that a neighbour has no effect: the widest runs from {widest[0]:.4f} to {widest[1]:.4f}, which reaches more than {band:g} percent from 1 on both sides.")
    assert widest[0] < 1 - an.BAND and widest[1] > 1 + an.BAND
    p.append("Lane position effects (L2 has none, because its target runs on `compare1` only):")
    p.append(positions)
    p.append("## Why the stability rule tripped")
    p.append(f"A target is UNDECIDED when the largest and smallest run of a full-width solo set are more than {band:g} percent apart, or when the start and end medians differ by more than that. Each of these sets has {runs_per_set} runs of {box:g} s. Spreads in percent:")
    p.append(reftab)
    p.append(f"For the `cpu` probe, {n_trip} of the {n_sets} start and end sets in L1, L3, and L4 are over the limit. For `membw` in L2, none is. Across all {len(cpu_runs)} full-width solo runs of `cpu` in those three legs (start, middle, and end), the largest figure is {pct(max(cpu_runs) / min(cpu_runs) - 1)} percent above the smallest. None of these runs recorded throttle, and each passed the start gate. I do not know what causes the spread. The limit stays as registered, because changing it would make this a new pilot (section 7).")
    p.append("## Drift over the run")
    p.append("Full-width solo sets of the `cpu` probe in time order:")
    p.append(daytab)
    p.append(f"The set medians lie between {min(meds):.4f} and {max(meds):.4f} of the first one. The drift term and the middle anchors per leg:")
    p.append(drifttab)
    excl = [leg for leg in LEGS if not (res[leg]["fit"]["interval"][-1][0] < 0 < res[leg]["fit"]["interval"][-1][1])]
    assert excl == ["L4"], excl
    p.append("Of the four drift terms, only the L4 interval excludes 1.")
    p.append("## Heat run")
    p.append(heattab)
    p.append("## Runs, retries, and departures")
    p.append(f"- The hashes of `analyze.py`, `plan.py`, the order files, and the three study files match the lock block.\n- L0, the smoke of the chain, ran first. Its rows are never data.\n- L1 to L4 had {permn} permuted runs, all valid, with no invalid or missing run in any set, so there was no top-up stage. No row in L0 to L4 recorded throttle. The longest wait at the thermal gate was {gate_max:g} s, lanes of a unit started within {sync_text} s of each other, and every neighbour covered at least {cover_text} percent of its target run.\n- One stage was queued twice. The first attempt at stage `s4` of L1 had only its `compare1` claim queued before the Tower's write limit ({rate} calls an hour) cut in. It started at {t_claim} UTC, the rendezvous failed at {t_fail} UTC with exit code 4, and no unit ran. I then queued the three claims of the stage with `-r2` on each, as the run recipe says.\n- The `bw_heavy` claim (L2, L3, H) and the `io_heavy` claim (L4) on `compare1` were admitted beside `compute` claims, which no run had shown before.\n- No end record shows a Worker halt or a lane job from outside the pilot beside a claim, and in every stage of L1 to L4 and H that ran units it counts no busy foreign process on the lane's own cores. These records say nothing about the other cores.\n- I have no saved interim read from before stage `s3`. Run afterwards, `analyze.py --interim` says NO-EARLY-FAIL for L1 to L4.\n- I wrote that I would report each leg here. This one comment reports them together.")
    p.append("## What is not claimed")
    p.append(f"- No figure here is a benchmark row, and none goes on the page or into a paper.\n- Nothing about an engine, a real cell, or the new host.\n- UNDECIDED is neither a pass nor a fail, and no neighbour is shown to have no effect.\n- The L2 PROBE-PASS says nothing about `compare2` or `compare3`, or about a bandwidth target beside a `membw` or `io` neighbour.\n- HEAT-FAIL was measured with one `membw` and two `cpu` probes for {hwall} s. It does not show that two busy lanes stay free of throttle over that time: in L1 to L4 the busy runs were short, each unit passed the {gate_c} C start gate, and the highest package reading was {two_busy_max:g} C.")
    public = "\n\n".join(p) + "\n"

    # ---- the humem-ops comment -----------------------------------------------------------------------------------------------------------------------------------
    h = []
    h.append("Heat run of the pilot of humemai/mmdbbench#164 (leg H): HEAT-FAIL with three busy compare lanes")
    h.append(f"On {utc(facts['H']['first'], '%Y-%m-%d %H:%M')} to {utc(facts['H']['last'], '%Y-%m-%d %H:%M')} UTC I ran one probe on each compare lane of the mini at once for {hwall} s. The registered limits were at most {an.THROTTLE_SHARE * 100:g} percent throttle per lane and a package of at most {an.HEAT_MAX_C:g} C.")
    h.append(heattab)
    quals = {e["qualification"] for k, e in evidence.items() if k[0] == "H"}
    assert len(quals) == 1
    qual = quals.pop()
    h.append(f"For lane admission: at most two busy compute lanes on the mini, plus a light one, until the qualification record is updated. The record in force for these runs (`{qual}`) admitted all three, so the gate does not hold this limit, and I hold it when I queue. I changed no code.")
    h.append(f"Limits of this result: two busy lanes are not shown to be safe over a long run (two busy lanes also throttled on 2026-11-22, see my comment above; the pilot's shorter blocks recorded no throttle, highest package {two_busy_max:g} C). It covers these probes, not a JVM study. The end records show no other lane job beside the three claims and no busy foreign process on the lanes' own cores. They say nothing about the bulk cores, so I do not count this as the empty-host check of point 1.")
    humemops = "\n\n".join(h) + "\n"

    # ---- the private text ------------------------------------------------------------------------------------------------------------------------------------------
    would = []
    for leg in LEGS:
        r = res[leg]
        ok = abs(r["ratio_full"] - 1) <= an.BAND and r["half_width"] <= an.BAND
        would.append([leg, f"{r['ratio_full']:.4f}", pct(r["half_width"]), "met" if ok else "not met"])
    runtab = table(["Run", "Start, UTC", "Figure", "Package at start / max, C", "Gate wait, s"],
                   [[uid, utc(r["t_start"], "%H:%M:%S"), f"{r['figure']:.7g} {r['unit_label']}", f"{r['pkg_c_start']:g} / {r['pkg_c_max']:g}", f"{r['gate_wait_s']:g}"] for _, _, uid, r in sorted(solo_rows, key=lambda x: x[3]["t_start"])])
    facttab = table(["Leg", "Units", "Rows", "Throttled rows", "Package max, C", "Longest gate wait, s", "First to last, UTC"],
                    [[leg, f["units"], f["rows"], f["throttled"], f"{f['pkg_max']:g}", f"{f['gate_wait']:g}", f"{utc(f['first'], '%m-%d %H:%M')} to {utc(f['last'], '%m-%d %H:%M')}"] for leg, f in facts.items()])
    priv = ["# RESULT of the pilot of mmdbbench#164 (private; generated by make_result.py, do not edit by hand)",
            f"Inputs: rows and analysis outputs under `{a.results}`, the registration as posted (comment 7131678713, sha256 `{sha(a.prereg)}`), `analyze.py` sha256 `{sha(os.path.join(HERE, 'analyze.py'))}`. Public text: `POST-pilot164-result.md`. Heat comment: `POST-humemops480-heat.md`.",
            "Re-run: `uv run --no-project python -I -B make_result.py --prereg <posted body> --results <results> --out-dir .`",
            "## The public text, as generated", public.replace("\n## ", "\n### ").replace("# Result of", "### Result of", 1).strip(),
            "## Per leg, from the rows", facttab,
            "## Every full-width solo run", runtab,
            "## Not a verdict, not for posting: the two numeric conditions of the pass rule without the reference rule", table(["Leg", "Over solo", "Half-width, percent", "Both conditions"], would),
            "The registered verdicts stand (UNDECIDED stays UNDECIDED). This is here only for the design of the next pilot: a rule changed after a run is a new pilot of that leg.",
            "## Sources and oddities",
            f"- The cause of the failed first `s4` of L1 (the write limit cut the claims) comes from `bench/SESSION-STATE-20261125.md`; the files show only that `compare1` alone started, waited {wait_min:.1f} minutes, and exited 4.\n- `analysis.txt` prints each reference reason twice (`analyze.py` appends the reference problems to the reasons and prints both lists). Cosmetic; the code was not changed.\n- The L0 analysis says UNDECIDED (model cannot be identified): a smoke leg with too few runs, never data.\n- The interim outputs in `pilot164-l*-interim-posthoc/` were computed after the run, by this script.\n- The Tower `history` and `queue` tools returned no row for these claims on 2026-11-25, so the claim times come from the `night.log` files."]
    private = "\n\n".join(priv) + "\n"

    for name, text in (("RESULT-pilot164.md", private), ("POST-pilot164-result.md", public), ("POST-humemops480-heat.md", humemops)):
        if name.startswith("POST"):
            for bad in (", ", "–", ".notes", "/home/", "humem-drill", "SESSION-STATE", " we ", " our ", "We ", "Our "):
                assert bad not in text, (name, bad)
            assert not re.search(r"\bequal", text, re.I), name
        with open(os.path.join(a.out_dir, name), "w", encoding="utf-8") as fh:
            fh.write(text)
        print("wrote", name, len(text), "chars")


if __name__ == "__main__":
    main()
