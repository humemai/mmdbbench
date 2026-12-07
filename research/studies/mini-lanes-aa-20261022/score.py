#!/usr/bin/env python3
"""score.py RESULTS_DIR [--ab PATH/ab.py] [--noise FILE]: score the mini lanes A/A calibration (README.md here has the pass rule, written before the run).
REMOVE WHEN: the verdict is in DECISIONS.md.
RESULTS_DIR holds c1/ and t3-l1/ t3-l2/ t3-l3/ (A.K.txt, B.K.txt, *.meta, pad/), times files and noise-slice.jsonl. Per lane and figure: fig-<figure>.jsonl -> tools/ab.py --noise
(the standard decision: median of per-round B/A ratios, bootstrap 95% CI, pair rules), the dropped rounds with the reason (failed run, noise, throttle, temperature),
wall per run, and for T3 the overlap with the other two lanes. Writes score.txt and score.json in RESULTS_DIR. Standard library only."""
import glob, json, os, re, statistics as st, subprocess, sys

LANES = ["c1", "t3-l1", "t3-l2", "t3-l3"]
CPUS = {"c1": "2,4", "t3-l1": "2,4", "t3-l2": "6,8", "t3-l3": "12,13"}
FIGS = ["total", "insert_s", "vec_s", "first_s", "search_s"]
HEADLINE = "total"
HW_FACTOR, HW_ABS = 1.5, 0.03   # the pass rule: half-width <= 1.5 x C1's and <= 3 percent


def runs_of(d, sub=""):
    out = {}
    for f in glob.glob(os.path.join(d, sub, "*.txt")):
        m = re.match(r"(A|B|PAD)\.(\d+)\.txt$", os.path.basename(f))
        if not m or not os.path.exists(f[:-4] + ".meta"):
            continue
        txt = open(f, errors="replace").read()
        meta = json.load(open(f[:-4] + ".meta"))
        res = {g[0]: float(g[1]) for g in re.findall(r"RESULT (\w+) (\S+)", txt)}
        out[(m.group(1), int(m.group(2)))] = {"ok": "CHECK ok" in txt, "meta": meta, "res": res}
    return out


def write_figs(d, runs):
    for fig in FIGS:
        rows = []
        for (arm, k), r in sorted(runs.items(), key=lambda x: (x[0][1], x[0][0])):
            if arm in ("A", "B") and r["ok"] and fig in r["res"]:
                rows.append({"round": k, "arm": arm, "value": r["res"][fig], **r["meta"]})
        with open(os.path.join(d, f"fig-{fig}.jsonl"), "w") as o:
            for r in rows:
                o.write(json.dumps(r) + "\n")


def run_ab(ab, d, fig, noise):
    cmd = [sys.executable, "-I", ab, os.path.join(d, f"fig-{fig}.jsonl")] + (["--noise", noise] if noise and os.path.exists(noise) else [])
    out = subprocess.run(cmd, capture_output=True, text=True).stdout
    r = {"text": out, "noise_rounds": {}, "median": None, "lo": None, "hi": None, "clean": 0, "ab_dropped": [], "verdict": ""}
    for m in re.finditer(r"noise: dropped round (\d+) arm (\w)( \(no noise sample covers it\))?", out):
        r["noise_rounds"].setdefault(int(m.group(1)), []).append("no noise sample" if m.group(3) else "noise")
    m = re.search(r"clean pairs (\d+), dropped (\d+)", out)
    if m:
        r["clean"] = int(m.group(1))
    m = re.search(r"median ratio B vs A (\S+)\s+95% CI \[(\S+), (\S+)\]", out)
    if m:
        r["median"], r["lo"], r["hi"] = float(m.group(1)), float(m.group(2)), float(m.group(3))
    m = re.search(r"VERDICT: (.*)", out)
    r["verdict"] = m.group(1) if m else ""
    return r


def classify(runs, ab, rounds):
    """per round 1..N: kept, or the reason the pair is not in ab.py's count (same rules as ab.py)."""
    why = {}
    for k in rounds:
        a, b = runs.get(("A", k)), runs.get(("B", k))
        if not a or not b or not a["ok"] or not b["ok"]:
            bad = [n for n, r in (("A", a), ("B", b)) if not r or not r["ok"]]
            why[k] = "failed run " + "+".join(bad); continue
        if k in ab["noise_rounds"]:
            why[k] = "/".join(sorted(set(ab["noise_rounds"][k]))); continue
        ma, mb = a["meta"], b["meta"]; reasons = []
        wall_ms = 1000.0 * ((ma["t1"] - ma["t0"]) + (mb["t1"] - mb["t0"])) / 2
        if abs(ma["throttle_ms"] - mb["throttle_ms"]) > 0.01 * wall_ms:
            reasons.append(f"throttle differs ({ma['throttle_ms']} vs {mb['throttle_ms']} ms, limit {0.01 * wall_ms:.0f})")
        if abs(ma["pkg_c"] - mb["pkg_c"]) > 5:
            reasons.append(f"start temperature differs ({ma['pkg_c']} vs {mb['pkg_c']} C)")
        why[k] = "; ".join(reasons) if reasons else "kept"
    return why


def overlap(all_iv, lane, t0, t1):
    """fraction of [t0, t1] during which each other lane had a run active; returns the smaller of the other lanes' fractions."""
    fr = []
    for other, ivs in all_iv.items():
        if other == lane or other == "c1":
            continue
        cov = sum(max(0.0, min(t1, b) - max(t0, a)) for a, b in ivs)
        fr.append(min(1.0, cov / (t1 - t0)))
    return min(fr) if fr else None


def fnum(path, default=None):
    try:
        return float(open(path).read().split()[0])
    except Exception:
        return default


def main():
    a = sys.argv[1:]
    d = a[0]
    ab_py = a[a.index("--ab") + 1] if "--ab" in a else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "ab.py")
    noise = a[a.index("--noise") + 1] if "--noise" in a else os.path.join(d, "noise-slice.jsonl")
    out, js = [], {"lanes": {}}
    P = out.append
    all_runs, all_iv, rounds_n = {}, {}, 12
    for lane in LANES:
        ld = os.path.join(d, lane)
        if not os.path.isdir(ld):
            continue
        runs = runs_of(ld); all_runs[lane] = runs
        iv = [(r["meta"]["t0"], r["meta"]["t1"]) for r in runs.values()] + [(r["meta"]["t0"], r["meta"]["t1"]) for r in runs_of(ld, "pad").values()]
        all_iv[lane] = iv
        write_figs(ld, runs)
    sizes = open(os.path.join(d, "sizes.env")).read().strip() if os.path.exists(os.path.join(d, "sizes.env")) else "?"
    P(f"MINI LANES A/A SCORE  ({sizes})")
    P("env: " + " | ".join(open(os.path.join(d, "env.txt")).read().splitlines()[1:4]) if os.path.exists(os.path.join(d, "env.txt")) else "env: ?")
    P("")
    for lane, runs in all_runs.items():
        ld = os.path.join(d, lane)
        L = {"cpus": CPUS[lane], "figs": {}}
        js["lanes"][lane] = L
        scheduled = {k: r for k, r in runs.items() if k[0] in ("A", "B")}
        ok = {k: r for k, r in scheduled.items() if r["ok"] and k[1] >= 1}
        walls = [r["meta"]["t1"] - r["meta"]["t0"] for r in ok.values()]
        L["runs"], L["ok_runs"] = len(scheduled), len(ok)
        L["wall_s_median"] = st.median(walls) if walls else None
        L["total_s_median"] = st.median([r["res"]["total"] for r in ok.values() if "total" in r["res"]]) if ok else None
        L["pkg_c_start_median"] = st.median([r["meta"]["pkg_c"] for r in ok.values()]) if ok else None
        L["throttle_pct_median"] = st.median([100.0 * r["meta"]["throttle_ms"] / (1000.0 * (r["meta"]["t1"] - r["meta"]["t0"])) for r in ok.values()]) if ok else None
        L["gate_wait_s_median"] = st.median([r["meta"].get("gate_wait_s", 0) for r in ok.values()]) if ok else None
        if lane != "c1":
            ov = [overlap(all_iv, lane, r["meta"]["t0"], r["meta"]["t1"]) for r in ok.values()]
            ov = [x for x in ov if x is not None]
            L["neighbour_overlap_min"] = min(ov) if ov else None
            L["neighbour_overlap_median"] = st.median(ov) if ov else None
        for fig in FIGS:
            ab = run_ab(ab_py, ld, fig, noise)
            f = {"median": ab["median"], "lo": ab["lo"], "hi": ab["hi"], "clean": ab["clean"], "verdict": ab["verdict"]}
            if fig == HEADLINE:
                why = classify(runs, ab, range(1, rounds_n + 1)); f["rounds"] = why
                open(os.path.join(ld, "ab-total.txt"), "w").write(ab["text"])
            L["figs"][fig] = f
        P(f"== {lane}  (CPUs {CPUS[lane]})")
        P(f"  runs {len(scheduled)} scheduled, {len(ok)} ok after warm-up; wall per run median {L['wall_s_median']:.1f} s, total_s median {L['total_s_median']:.1f} s, "
          f"start pkg {L['pkg_c_start_median']:.0f} C, throttled {L['throttle_pct_median']:.1f} % of wall (median), gate wait median {L['gate_wait_s_median']:.0f} s" if walls else "  no ok runs")
        if lane != "c1" and L.get("neighbour_overlap_median") is not None:
            P(f"  neighbour overlap (both other lanes busy during the run): median {L['neighbour_overlap_median']:.3f}, min {L['neighbour_overlap_min']:.3f}")
        for fig in FIGS:
            f = L["figs"][fig]
            if f["median"] is None:
                P(f"  {fig:12s} {f['verdict'] or 'no result'} (clean pairs {f['clean']})")
            else:
                P(f"  {fig:12s} median A/A ratio {f['median']:.4f}  95% CI [{f['lo']:.4f}, {f['hi']:.4f}]  half-width {(f['hi'] - f['lo']) / 2:.4f}  clean pairs {f['clean']}  ({f['verdict']})")
        dropped = {k: v for k, v in L["figs"][HEADLINE]["rounds"].items() if v != "kept"}
        P(f"  dropped rounds ({HEADLINE}): " + ("none" if not dropped else "; ".join(f"{k}: {v}" for k, v in sorted(dropped.items()))))
        P("")
    # ---- pass rule
    c1 = js["lanes"].get("c1")
    P("== PASS RULE (README.md): T3 lane passes if its A/A CI contains 1.000, its half-width <= 1.5 x C1's and <= 3 percent; 7+ clean pairs needed")
    verdict = {}
    if c1 and c1["figs"][HEADLINE]["median"] is not None:
        hw1 = (c1["figs"][HEADLINE]["hi"] - c1["figs"][HEADLINE]["lo"]) / 2
        c1ok = c1["figs"][HEADLINE]["lo"] <= 1.0 <= c1["figs"][HEADLINE]["hi"]
        P(f"  C1 control: CI [{c1['figs'][HEADLINE]['lo']:.4f}, {c1['figs'][HEADLINE]['hi']:.4f}], half-width {hw1:.4f}, contains 1.000: {c1ok}"
          + ("" if c1ok else "  <- the control itself misses 1.000 (5 percent chance for a true 1.000); read with care"))
        for fig in FIGS:
            P(f"  figure {fig}" + ("  (HEADLINE: decides the pass)" if fig == HEADLINE else "  (reported, does not decide)"))
            for lane in ("t3-l1", "t3-l2", "t3-l3"):
                L = js["lanes"].get(lane)
                f = L["figs"][fig] if L else None
                c = c1["figs"][fig]
                if not f or f["median"] is None or c["median"] is None:
                    P(f"    {lane}: FAIL (no result: {f['verdict'] if f else 'lane missing'})"); verdict[(fig, lane)] = False; continue
                hw = (f["hi"] - f["lo"]) / 2; hwc = (c["hi"] - c["lo"]) / 2
                contains = f["lo"] <= 1.0 <= f["hi"]; narrow = hw <= HW_FACTOR * hwc; small = hw <= HW_ABS
                verdict[(fig, lane)] = contains and narrow and small
                P(f"    {lane}: {'PASS' if verdict[(fig, lane)] else 'FAIL'}  CI contains 1.000: {contains}; half-width {hw:.4f} <= 1.5 x C1 {HW_FACTOR * hwc:.4f}: {narrow}; <= {HW_ABS}: {small}")
        npass = sum(1 for lane in ("t3-l1", "t3-l2", "t3-l3") if verdict.get((HEADLINE, lane)))
        P(f"  RESULT ({HEADLINE}): {npass} of 3 T3 lanes pass")
        js["pass"] = {"headline_lanes_passing": npass, "per_lane": {l: bool(verdict.get((HEADLINE, l))) for l in ("t3-l1", "t3-l2", "t3-l3")}}
    else:
        npass = 0; P("  C1 has no result: no verdict")
    P("")
    # ---- wall time
    P("== WALL TIME")
    if c1 and c1["wall_s_median"]:
        for lane in ("t3-l1", "t3-l2", "t3-l3"):
            L = js["lanes"].get(lane)
            if L and L["wall_s_median"]:
                P(f"  {lane}: wall per run {L['wall_s_median']:.1f} s vs C1 {c1['wall_s_median']:.1f} s = x{L['wall_s_median'] / c1['wall_s_median']:.2f}; total_s median {L['total_s_median']:.1f} vs {c1['total_s_median']:.1f} = x{L['total_s_median'] / c1['total_s_median']:.2f}; "
                  f"throttled {L['throttle_pct_median']:.1f} % vs {c1['throttle_pct_median']:.1f} %; start {L['pkg_c_start_median']:.0f} C vs {c1['pkg_c_start_median']:.0f} C")
    t = lambda n: fnum(os.path.join(d, n))
    c1w = (t("c1.t_end") - t("c1.t_start")) if t("c1.t_end") and t("c1.t_start") else None
    t3w = (t("t3.t_end") - t("t3.t_start")) if t("t3.t_end") and t("t3.t_start") else None
    if t3w:  # T3 as scored: until the last lane finished its 13 rounds (pad runs after that are not scored); the pad tail is what the last lane needed beyond the others
        done = [fnum(os.path.join(d, "sync", f"done-t3-l{i}")) for i in (1, 2, 3)]
        t3w_sched = (max(x for x in done if x) - t("t3.t_start")) if any(done) else t3w
    if c1w and t3w:
        npass = max(npass, 0)
        P(f"  C1: {c1w / 3600:.2f} h for 1 figure = {c1w / 60:.0f} min per figure (gate on: includes the cool-down waits)")
        P(f"  T3: {t3w_sched / 3600:.2f} h (until the last lane finished its 13 rounds) for 3 figures = {t3w_sched / 180:.0f} min per figure"
          + (f"; per PASSING figure: {t3w_sched / 60 / npass:.0f} min" if npass else "; no passing figure"))
        P(f"  Three lanes one after the other, as C1: {3 * c1w / 3600:.2f} h; T3 / that = {t3w_sched / (3 * c1w):.2f}  (speed-up x{3 * c1w / t3w_sched:.2f}" + (f", counting only passing lanes x{npass * c1w / t3w_sched:.2f}" if npass else "") + ")")
        js["wall"] = {"c1_s": c1w, "t3_s": t3w_sched, "t3_incl_pad_s": t3w}
    txt = "\n".join(out)
    open(os.path.join(d, "score.txt"), "w").write(txt + "\n")
    json.dump(js, open(os.path.join(d, "score.json"), "w"), indent=1, default=str)
    print(txt)


if __name__ == "__main__":
    main()
