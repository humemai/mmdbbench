#!/usr/bin/env python3
"""estimate_lanes.py assign | estimate [--slow S] [--wait W]: README section 8. Arithmetic over the laptop study's LOGGED durations, nothing measured on the mini. REMOVE WHEN: the lanes kit is retired.
  assign    write pilot/study.json (the pre-registered lane sets for N = 3, 2, 1 and the solo set, by longest-processing-time from the measured seconds per process) and pilot/SHA256SUMS
  estimate  the hours of the pilot and of the candidate PR studies, one laptop lane versus N mini lanes (every parameter that is an assumption is printed as one)
Inputs: gate2/ab/<unit>.<arm>.<round>.meta of repros/post3-glue-ab-laptop-20261114 (t0 and t1 of 504 runs). Run: uv run --no-project python -I estimate_lanes.py estimate"""
import glob
import hashlib
import json
import os
import re
import statistics
import sys

H = os.path.dirname(os.path.abspath(__file__))
GATE2 = os.path.normpath(H + "/../../repros/post3-glue-ab-laptop-20261114/gate2/ab")
UNITS = ["j_rd_plain", "j_rd_tagged", "j_ins_ts", "j_ctl", "n_tx", "n_upd", "n_vec", "n_ctl"]
SHARED = "n_ctl"                         # the control figure that every lane runs
SOLO = ["n_tx", "j_ins_ts", "n_ctl"]     # the solo control: a CPU-bound native micro unit, the memory-heavy JVM bulk insert, the shared control
ROUNDS, CAP = 13, 21                     # rounds 0..12 planned; 0..20 at the cap
MINI_SLOWDOWN = 1.5                      # ASSUMPTION: a mini P-core thread at 2.5 GHz (turbo off) against the laptop's E-cores 6,7 at 4.0 GHz; the pilot measures it (A medians)
START_TICKET_S, JITTER_MEAN_S, OFFSET_MEAN_S = 2.5, 10.0, 450.0   # the kit's own waits: mean ticket wait, mean per-unit-round jitter (max 20 s), mean start offset (max 900 s)


def logged():
    P, rounds, gaps, rows = {}, {}, [], {}
    for f in glob.glob(GATE2 + "/*.meta"):
        m = re.match(r"(\w+)\.([ABZ])\.(\d+)\.meta", os.path.basename(f))
        d = json.load(open(f))
        u, k = m.group(1), int(m.group(3))
        P.setdefault(u, []).append(d["t1"] - d["t0"])
        rows.setdefault((u, k), []).append(d)
    for (u, k), ds in rows.items():
        s = sorted(ds, key=lambda d: d["t0"])
        gaps += [y["t0"] - x["t1"] for x, y in zip(s, s[1:])]
        rounds.setdefault(u, set()).add(k)
    allm = [d for ds in rows.values() for d in ds]
    span = max(d["t1"] for d in allm) - min(d["t0"] for d in allm)
    return {u: statistics.median(v) for u, v in P.items()}, statistics.median(gaps), span, max(max(r) for r in rounds.values()) + 1, len(allm)


def lpt(units, n, P):
    lanes = {str(k + 1): [] for k in range(n)}
    load = {k: 0.0 for k in lanes}
    for u in sorted(units, key=lambda u: (-P[u], u)):
        k = min(load, key=lambda x: (load[x], int(x)))
        lanes[k].append(u)
        load[k] += P[u]
    return {k: sorted(v, key=lambda u: -P[u]) + [SHARED] for k, v in lanes.items()}


def assign():
    P, _g, _s, _r, _n = logged()
    rest = [u for u in UNITS if u != SHARED]
    sets = {str(n): lpt(rest, n, P) for n in (1, 2, 3)}
    sets["solo"] = {"1": list(SOLO)}
    study = {"id": "post3-gate2-mini-pilot", "units": {u: "ABZ" for u in UNITS}, "lane_sets": sets, "rounds": 12, "max_round": 20, "topup_step": 2, "run_one": "run_one.sh", "check_line": "CHECK ok {unit}",
             "score": ["{py}", "-I", "{study}/score.py", "{out}"], "files": ["post3_ab.py", "score.py", "run_one.sh", "prep.sh", "env.sh"], "env": {"GLUE_SCALE": "full"},
             "note": "lane sets by longest processing time from the logged per-process seconds of the laptop gate2 (estimate_lanes.py assign); n_ctl runs in every lane; solo = the solo control set"}
    d = H + "/pilot"
    with open(d + "/study.json", "w") as fh:
        json.dump(study, fh, indent=1, sort_keys=True)
        fh.write("\n")
    names = ["post3_ab.py", "score.py", "run_one.sh", "prep.sh", "env.sh", "study.json"]
    with open(d + "/SHA256SUMS", "w") as fh:
        for n in names:
            fh.write(hashlib.sha256(open(os.path.join(d, n), "rb").read()).hexdigest() + "  " + n + "\n")
    print(json.dumps(sets, indent=1, sort_keys=True))
    print("measured P per process (s):", {u: round(P[u], 2) for u in UNITS})


def study_hours(parts, rounds, slow, g, wait):
    """parts = [(P_laptop_seconds, arms)] per unit; seconds of one lane to run them rounds times, mini: slow x P + gap + ticket + temperature wait per arm run, jitter per unit round"""
    return sum(rounds * (arms * (slow * p + g + START_TICKET_S + wait) + JITTER_MEAN_S) for p, arms in parts)


def makespan(jobs, n):
    load = [0.0] * n
    for j in sorted(jobs, reverse=True):
        i = load.index(min(load))
        load[i] += j
    return max(load)


def estimate(slow, wait):
    P, gap, span, nround, nruns = logged()
    study = json.load(open(H + "/pilot/study.json"))
    lap_g = gap
    print(f"INPUT laptop gate2 (logged): {nruns} runs, rounds 0..{nround - 1}, wall span {span / 3600:.2f} h = {span / nround / 60:.1f} min per round of all 8 units; median seconds per process "
          + ", ".join(f"{u} {P[u]:.1f}" for u in UNITS) + f"; median gap between arms {gap:.1f} s (gate and cool-down on the laptop)")
    print(f"ASSUMPTIONS (labelled estimates): mini slowdown x{slow} (pilot measures it), temperature wait {wait:g} s per arm run, start ticket {START_TICKET_S} s, jitter {JITTER_MEAN_S} s per unit round, mean offset {OFFSET_MEAN_S} s\n")
    print("### The pilot (the eight gate2 units, 3 arms each)\n")
    print("| run | what | planned (13 rounds) h | at the cap (21 rounds) h |\n|---|---|---|---|")
    for key, label in (("3", "3 lanes in parallel"), ("2", "2 lanes in parallel (the fallback)"), ("1", "1 lane (all units serial, the mini as the laptop lane)"), ("solo", "solo control (alone on the machine)")):
        lanes = study["lane_sets"][key]
        row = []
        for r in (ROUNDS, CAP):
            walls = [OFFSET_MEAN_S + study_hours([(P[u], len(study["units"][u])) for u in us], r, slow, lap_g, wait) for us in lanes.values()]
            row.append(max(walls) / 3600)
        print(f"| {key} | {label} | {row[0]:.2f} | {row[1]:.2f} |")
    lap = sum(ROUNDS * 3 * (P[u] + lap_g) for u in UNITS) / 3600
    print(f"| laptop | the same eight units on the laptop lane, from its logged seconds (no mini factor) | {lap:.2f} | {sum(CAP * 3 * (P[u] + lap_g) for u in UNITS) / 3600:.2f} |")
    print(f"| laptop actual | gate2 as it ran (rounds 0..{nround - 1}) | - | {span / 3600:.2f} |\n")
    ing = P["j_ins_ts"]
    mic = statistics.median([P[u] for u in ("j_ctl", "n_tx", "n_upd", "n_vec")])
    studies = [("#389 native count()", "micro"), ("#390 native GraphBatch create_vertices as a frame", "ingest"), ("#391 JVM graph_batch typed columns", "ingest"), ("#392 JVM insert_many typed columns", "ingest"),
               ("#393 native async create_record batch", "ingest"), ("#395 JVM reader get_rid and element getters", "micro"), ("#396 JVM Vertex.new_edge", "micro"), ("#397 native reply tail peek", "micro"),
               ("#398 native approximate vector search", "micro")]
    print(f"### Nine candidate PR studies (#389 to #398 without #394; ASSUMED shape: each study = 2 target units + the shared control unit n_ctl; ingest class {ing:.1f} s per process like j_ins_ts, micro class {mic:.1f} s like the median of j_ctl n_tx n_upd n_vec)\n")
    cls = {"ingest": ing, "micro": mic}
    print("| study | class | one lane on the mini h (13 rounds) | at the cap h | one laptop lane h (13 rounds) |\n|---|---|---|---|---|")
    jobs13, jobs21, lap13, lap21 = [], [], [], []
    for name, c in studies:
        parts = [(cls[c], 3), (cls[c], 3), (P[SHARED], 3)]
        a, b = study_hours(parts, ROUNDS, slow, lap_g, wait), study_hours(parts, CAP, slow, lap_g, wait)
        la, lb = sum(r * 3 * (p + lap_g) for r, (p, _x) in [(ROUNDS, q) for q in parts]), sum(r * 3 * (p + lap_g) for r, (p, _x) in [(CAP, q) for q in parts])
        jobs13.append(a)
        jobs21.append(b)
        lap13.append(la)
        lap21.append(lb)
        print(f"| {name} | {c} | {a / 3600:.2f} | {b / 3600:.2f} | {la / 3600:.2f} |")
    print("\n| schedule | planned (13 rounds) h | at the cap (21 rounds) h |\n|---|---|---|")
    print(f"| one laptop lane, studies in a queue | {sum(lap13) / 3600:.2f} | {sum(lap21) / 3600:.2f} |")
    for n in (1, 2, 3):
        print(f"| {n} mini lane(s), longest first, plus {OFFSET_MEAN_S / 60:.0f} min start offset | {(makespan(jobs13, n) + OFFSET_MEAN_S) / 3600:.2f} | {(makespan(jobs21, n) + OFFSET_MEAN_S) / 3600:.2f} |")
    t10 = [x for x in jobs13] + [study_hours([(ing, 3), (ing, 3), (P[SHARED], 3)], ROUNDS, slow, lap_g, wait)]
    print(f"\nSensitivity: with #394 (new frame kinds, ASSUMED ingest class) as a tenth study, 3 lanes: {(makespan(t10, 3) + OFFSET_MEAN_S) / 3600:.2f} h planned.")
    print("\n### Sensitivity of the three headline numbers to the two assumptions (mini slowdown x, temperature wait per arm run)\n")
    print("| slowdown | wait s | pilot 3 lanes planned h | pilot 3 lanes at the cap h | nine studies, 3 lanes, planned h | nine studies, 1 mini lane, planned h |\n|---|---|---|---|---|---|")
    st = json.load(open(H + "/pilot/study.json"))
    for sl, w in ((1.0, 0.0), (1.5, 10.0), (2.0, 60.0)):
        ph = [max(OFFSET_MEAN_S + study_hours([(P[u], 3) for u in us], r, sl, lap_g, w) for us in st["lane_sets"]["3"].values()) / 3600 for r in (ROUNDS, CAP)]
        jb = [study_hours([(cls[c], 3), (cls[c], 3), (P[SHARED], 3)], ROUNDS, sl, lap_g, w) for _n, c in studies]
        print(f"| x{sl:g} | {w:g} | {ph[0]:.2f} | {ph[1]:.2f} | {(makespan(jb, 3) + OFFSET_MEAN_S) / 3600:.2f} | {(makespan(jb, 1) + OFFSET_MEAN_S) / 3600:.2f} |")
    print("\nNot counted: building the candidate wheels, the dry runs, the staging of wheels to the mini, the per-study README, and any rerun of a WEAK unit.")


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args[0] not in ("assign", "estimate"):
        sys.exit(__doc__)
    if args[0] == "assign":
        assign()
    else:
        sl = float(args[args.index("--slow") + 1]) if "--slow" in args else MINI_SLOWDOWN
        w = float(args[args.index("--wait") + 1]) if "--wait" in args else 10.0
        estimate(sl, w)
