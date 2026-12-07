"""Analyzer of lane-layout-laptop-20261206 (derived from the analyzer of lane-layout-20261205): reads rows.jsonl files, prints per host and cell the per-slot ratios (all slots at once / that slot alone, same round) with a
bootstrap interval, the A/A control, the compare-lane work against placement CTL (today's layout), and the verdicts of the rules in PREREG.md.

Usage: uv run --no-project --python 3.12 python analyze_place.py OUT/rows.jsonl [more rows files]
Standard library only. Bootstrap: resample the rounds with replacement, 10000 times, seed 20261205, median of the paired per-round values, 2.5 and 97.5 percent.
"""
import json
import random
import statistics as st
import sys

B = 10000
SEED = 20261205
TIGHT = (0.95, 0.90)  # median ratio at least, lower bound at least
LOOSE = (0.90, 0.85)
AA_GATE = (0.95, 1.05)
DISK_LOCK_BELOW = 0.90
BASE = "CTL"  # the control placement: today's layout (now1 6,7; now2 10,11; solo 4,5,8,9; bulk 12,13)
# Heat rule H1 (PREREG.md; the same numbers as H1_THROTTLE_SHARE and H1_TEMP_C of config.env): of the all-slots runs of a placement at most this share saw the package throttle counter rise, and none reached this temperature.
H1_THROTTLE_SHARE = 0.10
H1_TEMP_C = 99.0
# NOWORSE (PREREG.md): every compare lane of C4 against a compare lane of the control CTL. Placement name -> {its slot: the CTL slot it is compared with}. compare2 and compare4 sit on the cpus of now1 and now2.
NOWORSE_MAP = {"C4": {"compare2": "now1", "compare4": "now2", "compare1": "now1", "compare3": "now2"}}
BANNER = """SCREENING STUDY, NOT A BENCHMARK RESULT. It says how much a lane's throughput falls when the other lanes of a placement run the same cell at once, and how much work
a placement gets done, on this host, on this day, with these small programs. It measures no database and no figure here goes into a page, a paper or a comparison."""


def boot(vals, rnd, stat=st.median):
    n = len(vals)
    if n == 0:
        return None, None, None
    res = sorted(stat([vals[rnd.randrange(n)] for _ in range(n)]) for _ in range(B))
    return stat(vals), res[int(0.025 * B)], res[int(0.975 * B) - 1]


def fmt(t, nd=3):
    return "-" if t is None or t[0] is None else f"{t[0]:.{nd}f} [{t[1]:.{nd}f},{t[2]:.{nd}f}]"


def grade(t):
    if t[0] is None:
        return "none"
    if t[0] >= TIGHT[0] and t[1] >= TIGHT[1]:
        return "tight"
    if t[0] >= LOOSE[0] and t[1] >= LOOSE[1]:
        return "loose"
    return "fail"


def index(rows):
    """{(host, cell, placement): {rep: {'alone': {slot: row}, 'aa': row, 'all': row}}}"""
    d = {}
    for r in rows:
        g = d.setdefault((r["host"], r["cell"], r["placement"]), {}).setdefault(r["rep"], {"alone": {}})
        if r["kind"] == "alone":
            g["alone"][r["slot"]] = r
        else:
            g[r["kind"]] = r
    return d


def round_vals(rounds, s):
    """{rep: (all per-copy median, alone per-copy median)} of slot s, for the rounds that have both."""
    out = {}
    for rep, g in rounds.items():
        al = g["alone"].get(s)
        if "all" in g and al and s in g["all"]["slots"]:
            out[rep] = (g["all"]["slots"][s]["median"], al["slots"][s]["median"])
    return out


def noworse(host, idx, results, rnd, out, types, summary):
    """NOWORSE: per round, the slot's ratio (all slots running / alone) in M or E3 divided by the ratio of the mapped slot of A; loose bar on that quotient. Information: the absolute per-copy throughput with all running, same cpus."""
    for tname, c in types:
        if (host, c, BASE) not in idx or (host, c, BASE) not in results:
            continue
        ra = idx[(host, c, BASE)]
        for pn in sorted(k[2] for k in idx if k[0] == host and k[1] == c and k[2] in NOWORSE_MAP):
            rp = idx[(host, c, pn)]
            bad = []
            for s, t in NOWORSE_MAP[pn].items():
                vp, va = round_vals(rp, s), round_vals(ra, t)
                reps = sorted(set(vp) & set(va))
                q = boot([(vp[r][0] / vp[r][1]) / (va[r][0] / va[r][1]) for r in reps], rnd)
                ab = boot([vp[r][0] / va[r][0] for r in reps], rnd) if s == t else None
                gq = grade(q)
                out.append(f"NOWORSE {host} {tname} ({c}) {pn} slot {s} vs CTL slot {t}: ratio quotient {fmt(q)} {gq} over {len(reps)} rounds"
                           + (f"; all-running per-copy throughput {pn}/CTL, same cpus (information) {fmt(ab)}" if ab else ""))
                if gq not in ("tight", "loose"):
                    bad.append(s)
            okaa = all(results[(host, c, n)]["aa"][0] is not None and AA_GATE[0] <= results[(host, c, n)]["aa"][1] and results[(host, c, n)]["aa"][2] <= AA_GATE[1] for n in (BASE, pn))
            if not okaa:
                verdict = "UNDECIDED (the A/A gate is not met for CTL or for it)"
            elif bad:
                verdict = f"WORSE than CTL at the loose bar on slot(s) {','.join(bad)}"
            else:
                verdict = "not worse than CTL at the loose bar on any compare lane"
            out.append(f"NOWORSE VERDICT {host} {tname} {pn}: {verdict}")
            summary.setdefault(pn, {})[tname] = verdict


def slot_names(rounds):
    for g in rounds.values():
        if "all" in g:
            return list(g["all"]["slots"])
    return []


def analyse_cell(host, cell, pname, rounds, out, rnd, ref=None):
    slots = slot_names(rounds)
    res = {"slots": {}, "aa": None}
    aa = []
    for rep, g in sorted(rounds.items()):
        first = slots[0]
        rg = (ref or {}).get(rep, {"alone": {}})
        a1 = g["alone"].get(first) or rg["alone"].get(first)
        a2 = g.get("aa") or rg.get("aa")
        if a2 and a1:
            aa.append(a2["slots"][first]["median"] / a1["slots"][first]["median"])
    res["aa"] = boot(aa, rnd)
    res["aa_n"] = len(aa)
    out.append(f"  placement {pname}: A/A (the first slot {slots[0] if slots else '-'} alone twice, same cell, same cpus) = {fmt(res['aa'])} over {len(aa)} rounds"
               + ("" if res["aa"][0] is None else ("  gate " + ("ok" if AA_GATE[0] <= res["aa"][1] and res["aa"][2] <= AA_GATE[1] else "NOT met") + f" ({AA_GATE[0]} to {AA_GATE[1]})")))
    out.append(f"    {'slot':<6} {'cpus':<14} {'alone/copy':>12} {'all/copy':>12} {'ratio all/alone [95% CI]':>28} {'grade':>6} {'p99 ratio':>10}")
    for s in slots:
        ratios, p99r, alones, alls = [], [], [], []
        cpus = None
        for rep, g in sorted(rounds.items()):
            rg = (ref or {}).get(rep, {"alone": {}})
            al = g["alone"].get(s) or rg["alone"].get(s)
            if "all" in g and al and s in g["all"]["slots"]:
                a, t = al["slots"][s], g["all"]["slots"][s]
                ratios.append(t["median"] / a["median"])
                if a["p99_us"] and t["p99_us"]:
                    p99r.append(t["p99_us"] / a["p99_us"])
                alones.append(a["median"])
                alls.append(t["median"])
                cpus = t["cpus"]
        t = boot(ratios, rnd)
        res["slots"][s] = {"ratio": t, "grade": grade(t), "alone": st.median(alones) if alones else None, "all": st.median(alls) if alls else None, "n": len(ratios)}
        out.append(f"    {s:<6} {','.join(map(str, cpus or [])):<14} {st.median(alones) if alones else float('nan'):>12.4g} {st.median(alls) if alls else float('nan'):>12.4g} "
                   f"{fmt(t):>28} {grade(t) if s != 'bulk' else '(info)':>6} {st.median(p99r) if p99r else float('nan'):>10.2f}")
    res["rounds"] = {rep: sum(sum(v["per_copy"]) for s, v in g["all"]["slots"].items() if s not in ("bulk", "solo")) for rep, g in rounds.items() if "all" in g}
    res["ncpu"] = sum(len(v["cpus"]) for s, v in next(g for g in rounds.values() if "all" in g)["all"]["slots"].items() if s not in ("bulk", "solo")) if slots else 0
    return res


def thermal(rows, out):
    allr = [r for r in rows]
    th = sum(1 for r in allr if r.get("pkg_throttle_delta"))
    gate = sum(1 for r in allr if not r.get("gate_ok"))
    fb = [max((v for v in (r.get("foreign_busy") or {}).values() if v is not None), default=0) for r in allr]
    hot = sum(1 for x in fb if x > 0.25)
    tmax = max((r["temp_max_c"] for r in allr if r.get("temp_max_c") is not None), default=None)
    out.append(f"  runs {len(allr)}; package throttle counter rose in {th}; cool-down gate not reached in {gate}; a cpu the run did not use was more than 25% busy in {hot}; hottest package {tmax} C")


def heat(rows, out):
    """H1 per placement: share of its all-slots runs in which the package throttle counter rose, and the hottest package. Returns {placement: bool}."""
    ok = {}
    for pn in sorted({r["placement"] for r in rows}):
        rr = [r for r in rows if r["placement"] == pn and r["kind"] == "all"]
        th = sum(1 for r in rr if (r.get("pkg_throttle_delta") or 0) >= 1)
        tmax = max((r["temp_max_c"] for r in rr if r.get("temp_max_c") is not None), default=None)
        share = th / len(rr) if rr else None
        ok[pn] = bool(rr) and share <= H1_THROTTLE_SHARE and (tmax is None or tmax < H1_TEMP_C)
        out.append(f"  H1 {pn}: {len(rr)} all-slots runs, package throttle counter rose in {th}" + ("" if share is None else f" ({share:.0%})") + f", hottest package {tmax} C; bar at most {H1_THROTTLE_SHARE:.0%} and below {H1_TEMP_C} C: "
                   + ("MET" if ok[pn] else "NOT MET"))
    return ok


def main(paths):
    rows = []
    for p in paths:
        with open(p) as f:
            for ln in f:
                ln = ln.strip()
                if ln:
                    r = json.loads(ln)
                    if r.get("ok"):
                        rows.append(r)
    out = [BANNER, ""]
    if not rows:
        out.append("no finished runs in the rows files")
        print("\n".join(out))
        return 1
    scales = sorted({r["scale"] for r in rows})
    out.append(f"rows: {len(rows)} finished runs, scale {', '.join(scales)}" + ("  (SMOKE: tiny data and clock, proves the kit runs, the numbers mean nothing)" if "smoke" in scales else ""))
    out.append("")
    idx = index(rows)
    hosts = sorted({k[0] for k in idx})
    rnd = random.Random(SEED)
    for host in hosts:
        out.append(f"=== {host} ===")
        thermal([r for r in rows if r["host"] == host], out)
        heat_ok = heat([r for r in rows if r["host"] == host], out)
        results = {}
        for cell in sorted({k[1] for k in idx if k[0] == host}):
            out.append("")
            out.append(f"{host} cell {cell}   [per-copy throughput; ratio = all slots running / that slot alone, the same round]")
            for key in sorted(k for k in idx if k[0] == host and k[1] == cell):
                results[key] = analyse_cell(host, cell, key[2], idx[key], out, rnd, idx.get((host, "sys", "S_cpu")) if cell == "sys" else None)
            names = sorted(k[2] for k in results if k[1] == cell)
            if BASE in names:
                base = results[(host, cell, BASE)]["rounds"]
                for n in names:
                    if n == BASE:
                        continue
                    cur = results[(host, cell, n)]["rounds"]
                    rs = [cur[r] / base[r] for r in sorted(cur) if r in base and base[r]]
                    t = boot(rs, rnd)
                    results[(host, cell, n)]["work_vs_A"] = t
                    out.append(f"  compare-lane work of {n} / that of CTL (sum of all copies of the compare slots, solo and bulk not counted, same round): {fmt(t, 2)}")
                    nb, nc = results[(host, cell, BASE)]["ncpu"], results[(host, cell, n)]["ncpu"]
                    es = [(cur[r] / nc) / (base[r] / nb) for r in sorted(cur) if r in base and base[r] and nb and nc]
                    te = boot(es, rnd)
                    results[(host, cell, n)]["eff_vs_A"] = te
                    out.append(f"  compare-lane work per compare cpu of {n} ({nc} cpus) / that of CTL ({nb} cpus): {fmt(te, 2)}")
        # R7: bulk on the system cores (variant M) against system cores kept free (variant S), per bulk filler
        if any(k[1] == "sys" for k in results):
            out.append("")
            for filler in ("cpu", "disk"):
                base = (0, 0)
                for var in ("S", "M"):
                    pn = f"{var}_{filler}"
                    r = results.get((host, "sys", pn))
                    rr = [x for x in rows if x["host"] == host and x["cell"] == "sys" and x["placement"] == pn and x["kind"] == "all"]
                    late = sum(x.get("hb_late_n") or 0 for x in rr)
                    stale = sum(x.get("tower_stale_n") or 0 for x in rr)
                    hbm = max((x.get("hb_age_max_s") or 0 for x in rr), default=None)
                    twm = max((x.get("tower_age_max_min") or 0 for x in rr), default=None)
                    nn = sum(x.get("hb_n") or 0 for x in rr)
                    grades = {s: v["grade"] for s, v in r["slots"].items() if s != "bulk"} if r else {}
                    out.append(f"R7 {host} {pn}: timed slot grades {grades}; daemons while the 'all' runs: {nn} heartbeat samples, oldest {hbm} s, late (over the fixed 90 s) {late}, "
                               f"Tower view oldest {twm} min, stale (3 min, the Tower's rule) {stale}")
                    if var == "S":
                        base = (late, stale)
                    if var == "M":
                        ok = bool(r) and all(g == "tight" for g in grades.values()) and late <= base[0] and stale <= base[1]
                        sgr = results.get((host, "sys", f"S_{filler}"))
                        out.append(f"R7 VERDICT {host} filler {filler}: " + ("MERGE bulk onto the system cores is accepted (every timed slot tight, late heartbeats and stale Tower views no more than in S)" if ok
                                   else "MERGE NOT accepted (a timed slot is below tight, or a heartbeat was late, or a Tower view went stale, or no rows)")
                                   + ("" if sgr else "; S rows missing"))
        # one verdict per job type (rules R2 and R3), never mixed
        out.append("")
        types = (("compute", "w1"), ("mixed", "w3"), ("bandwidth", "w2"), ("io", "w4i"))
        cand_by = {}
        for tname, c in types:
            names = sorted({k[2] for k in results if k[1] == c})
            if not names:
                out.append(f"TYPE {tname} ({c}) on {host}: no rows")
                continue
            cand, why = [], {}
            for n in names:
                r = results[(host, c, n)]
                if not (r["aa"][0] is not None and AA_GATE[0] <= r["aa"][1] and r["aa"][2] <= AA_GATE[1]):
                    why[n] = "A/A gate not met (undecided)"
                    continue
                if not heat_ok.get(n, True):
                    why[n] = "heat bar H1 not met"
                    continue
                bad = [s for s, v in r["slots"].items() if s != "bulk" and v["grade"] not in ("tight", "loose")]
                if bad:
                    why[n] = f"slot(s) {','.join(bad)} fail the loose bar"
                    continue
                cand.append(n)
            grades = {n: {s: v["grade"] for s, v in results[(host, c, n)]["slots"].items() if s != "bulk"} for n in names}
            out.append(f"TYPE {tname} ({c}) on {host}: slot grades {grades}")
            out.append(f"  candidates: {', '.join(cand) if cand else 'none'}; excluded: {why}")
            cand_by[tname] = list(cand)
            better = []
            for n in cand:
                if n == BASE:
                    continue
                w, e = results[(host, c, n)].get("work_vs_A"), results[(host, c, n)].get("eff_vs_A")
                if w and e and w[1] is not None and w[1] > 1.0 and e[1] is not None and e[1] >= 0.90:
                    better.append((round(w[0], 2), n))
            better.sort(reverse=True)
            if better:
                out.append(f"  R3 VERDICT {host} {tname}: placement {better[0][1]} wins (compare-lane work above CTL with its interval above 1, work per compare cpu at least 0.90 of CTL's); all that qualify: {better}")
            elif BASE in cand:
                out.append(f"  R3 VERDICT {host} {tname}: CTL stays (no other candidate has compare-lane work above CTL with its interval above 1 and work per cpu within 0.90 of CTL)")
            else:
                out.append(f"  R3 VERDICT {host} {tname}: undecided or CTL fails its own bar; read the tables")
            shared = [n for n in cand]
            out.append(f"  R6 lock reading {host} {tname}: the lanes of {', '.join(shared) if shared else 'no placement'} may run this job type at once at the loose bar; "
                       + ("the lock for this type may rise to the number of lanes of those placements" if shared else "a lock of max 1 per host stays for this type"))
        nw_summary = {}
        noworse(host, idx, results, rnd, out, types, nw_summary)
        for pn, d in sorted(nw_summary.items()):
            good = sorted(t for t, v in d.items() if v.startswith("not worse"))
            other = sorted(t for t, v in d.items() if not v.startswith("not worse"))
            out.append(f"NOWORSE SUMMARY {host} {pn}: not worse than CTL in job types {good}; worse or undecided in {other}")
            usable = [t for t, _c in types if pn in cand_by.get(t, []) and d.get(t, "").startswith("not worse")]
            out.append(f"C4 SUMMARY {host} {pn}: a candidate (valid A/A, every slot at least loose, heat bar H1 met) and not worse than CTL in job types {usable} of {[t for t, _c in types]}; "
                       + ("usable as the layout of the compare lanes in every job type" if len(usable) == len(types) else "NOT usable in every job type: read the lines above"))
        for c in ("w4s", "w4l"):
            for key, r in sorted(results.items()):
                if key[1] == c:
                    s = r["slots"]
                    t = s["a"]["ratio"]
                    lock = t[0] is not None and t[0] < DISK_LOCK_BELOW
                    out.append(f"R5 disk {host} {c}: a copy beside a second copy keeps {fmt(t)} of its alone throughput; A/A {fmt(r['aa'])}; "
                               + ("io_heavy stays a lane rule for this shape" if lock else "io_heavy is not needed for this shape at the 0.90 bar"))
        out.append("")
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1:]))
