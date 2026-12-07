#!/usr/bin/env python3
"""judge.py: the registered analysis of the new pilot of humemai/mmdbbench#164 (PREREG.md sections 4 to 6). Standard library only.

  judge.py report STUDY_DIR [--allow-test-hooks]   reads order*.json, targets.json and every */rows.jsonl and */lane-evidence.json of the folder
  judge.py need-topup STUDY_DIR                    prints the targets with fewer than 6 valid pairs in an arm (comma separated)
  judge.py smoke STUDY_DIR                         the smoke: exit 0 when every unit of it is a valid run
  judge.py heat STUDY_DIR                          prints the throttled share of the compare-lane target runs so far; exit 3 above 20 percent (stop rule)

All constants below are registered. A change after the first data run is a new pilot. odds.py imports arm_verdict, combine and the constants from here, so
the printed odds are the odds of this code.
"""
import glob
import json
import math
import os
import statistics as st
import sys

BOUND = 0.05            # the equivalence bound (odds.py prints the rule that chose it)
ROUNDS = 6
MIN_PAIRS = 5
TOPUPS = 2              # top-up rounds at most; a target gets one while it has fewer than ROUNDS valid pairs in an arm
ARMS = ("idle", "compute")
THROTTLE_SHARE = 0.01   # of the run's wall time
COVERAGE = 0.95         # the busy neighbour covers at least this share of the target run
DEADLINE_UTC = 1797606000  # 2026-12-18T15:00:00Z = 2026-12-18 24:00 KST: a run that starts later is not read
T90 = {1: 6.314, 2: 2.920, 3: 2.353, 4: 2.132, 5: 2.015, 6: 1.943, 7: 1.895, 8: 1.860}      # two-sided 90 percent (each side 5)
T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306}     # two-sided 95 percent


def arm_stats(d):
    n = len(d)
    m = sum(d) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in d) / (n - 1)) if n > 1 else float("inf")
    se = sd / math.sqrt(n)
    df = min(n - 1, max(T90))
    return n, m, T90.get(df, float("inf")) * se, T95.get(df, float("inf")) * se


def arm_verdict(d, bound=BOUND, min_pairs=MIN_PAIRS):
    """d: ln(arm wall / solo wall of the same round), one per valid round. PASS: the 90 percent interval of the mean lies inside +-ln(1+bound)
    (two one-sided tests at 5 percent). FAIL: the 95 percent interval lies wholly outside. UNDECIDED otherwise, and with fewer than min_pairs pairs."""
    if len(d) < min_pairs:
        return "UNDECIDED"
    _, m, h90, h95 = arm_stats(d)
    lim = math.log(1 + bound)
    if m - h90 > -lim and m + h90 < lim:
        return "PASS"
    if m - h95 > lim or m + h95 < -lim:
        return "FAIL"
    return "UNDECIDED"


def combine(verdicts):
    """A target from its arms, a class from its targets: any FAIL is FAIL, all PASS is PASS, else UNDECIDED."""
    if any(v == "FAIL" for v in verdicts):
        return "FAIL"
    if verdicts and all(v == "PASS" for v in verdicts):
        return "PASS"
    return "UNDECIDED"


def cpu_set(text):
    out = set()
    for part in str(text).split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-")
            out.update(range(int(a), int(b) + 1))
        elif part:
            out.add(int(part))
    return out


def load(study, data=True):
    targets = {t["id"]: t for t in json.load(open(os.path.join(study, "targets.json"), encoding="utf-8"))["targets"]}
    units, claims = {}, {}
    for f in sorted(glob.glob(os.path.join(study, "order*.json"))):
        o = json.load(open(f, encoding="utf-8"))
        if o["data"] != data:
            continue
        for u in o["units"]:
            units[u["id"]] = u
        for c in o["claims"]:
            claims[c["out"]] = c
    rows, evidence = [], {}
    for f in sorted(glob.glob(os.path.join(study, "*", "rows.jsonl"))):
        folder = os.path.basename(os.path.dirname(f))
        with open(f, encoding="utf-8") as fh:
            rows += [dict(json.loads(x), folder=folder) for x in fh if x.strip()]
    for f in sorted(glob.glob(os.path.join(study, "*", "lane-evidence.json"))):
        evidence[os.path.basename(os.path.dirname(f))] = json.load(open(f, encoding="utf-8"))
    return targets, units, claims, rows, evidence


def evidence_problems(rec, lane):
    """Hard problems of a Worker end record (humem-ops docs/lanes.md, Evidence). A claim with one has no valid run."""
    p = []
    if rec.get("host_lane") not in (None, lane):
        p.append(f"the record says lane {rec.get('host_lane')}, the claim is {lane}")
    cs, ca = rec.get("cpuset"), rec.get("cpus_allowed")
    if cs is not None and ca is not None and cpu_set(ca) != cpu_set(cs):
        p.append(f"cpus_allowed {ca} is not the lane's cores {cs}")
    if lane == "solo" and rec.get("host_co_runners"):
        p.append(f"a solo claim had co-runners: {rec.get('host_co_runners')}")
    for k in ("governor_ok", "turbo_ok", "latency_ok"):
        if rec.get(k) is False:
            p.append(f"{k} is false")
    return p


def why_invalid(u, mine, evidence, allow_hooks):
    """(target row, None) for a valid run of unit u, else (row or None, reason)."""
    tr = sorted((r for r in mine if r.get("role") == "target"), key=lambda r: r.get("t_start") or float("inf"))
    if not tr:
        return None, "no row"
    r = tr[0]  # the first run of a unit counts, whatever came later
    if r.get("status") != "ok" or not isinstance(r.get("figure"), (int, float)) or r["figure"] <= 0:
        return r, "failed: " + str(r.get("reason"))[:120]
    if r.get("test_hooks") and not allow_hooks:
        return r, "made with a test hook"
    if r["t_start"] > DEADLINE_UTC and not allow_hooks:
        return r, "started after the stop date"
    if not r.get("gate_ok"):
        return r, "the 70 C start gate was not held"
    if r.get("throttle_ms") is None:
        return r, "throttle time could not be read"
    if r["throttle_ms"] > THROTTLE_SHARE * r["wall_s"] * 1000:
        return r, f"throttled {r['throttle_ms']} ms of {r['wall_s']:.0f} s"
    if cpu_set(r.get("cpus_allowed", "")) != cpu_set(r.get("cpus_expected", "")):
        return r, f"cores {r.get('cpus_allowed')} instead of {r.get('cpus_expected')}"
    if u["busy_lane"]:
        br = sorted((b for b in mine if b.get("role") == "busy" and b.get("lane") == u["busy_lane"]), key=lambda b: b.get("t_start") or float("inf"))
        if not br or br[0].get("status") not in ("ok", "partial"):
            return r, "no row of the busy neighbour"
        cover = min(r["t_end"], br[0]["t_end"]) - max(r["t_start"], br[0]["t_start"])
        if cover < COVERAGE * (r["t_end"] - r["t_start"]):
            return r, f"the neighbour covered {cover:.0f} s of {r['t_end'] - r['t_start']:.0f} s"
    ev = evidence.get(r["folder"])
    if ev is not None:
        hard = evidence_problems(ev, r["lane"])
        if hard:
            return r, "lane record: " + "; ".join(hard)
    return r, None


def collect(study, allow_hooks=False):
    targets, units, claims, rows, evidence = load(study)
    by_unit = {}
    for r in rows:
        by_unit.setdefault(r["unit"], []).append(r)
    runs = {}  # (target, round, level) -> (row, reason, unit)
    for uid, u in units.items():
        row, why = why_invalid(u, by_unit.get(uid, []), evidence, allow_hooks)
        runs[(u["target"], u["round"], u["level"])] = (row, why, u)
    # one set of images and one harness for all valid runs of a target (a changed pin is another measurement)
    for tid in targets:
        pins = [(k, json.dumps([v[0].get("cell_images"), v[0].get("cell_harness_commit")], sort_keys=True))
                for k, v in sorted(runs.items(), key=lambda kv: kv[1][0].get("t_start", 0) if kv[1][0] else 0) if k[0] == tid and v[1] is None]
        for k, p in pins[1:]:
            if p != pins[0][1]:
                runs[k] = (runs[k][0], "images or harness differ from the first valid run of this target", runs[k][2])
    pairs = {(tid, a): [] for tid in targets for a in ARMS}
    for (tid, rnd, level), (row, why, _) in runs.items():
        if level == "solo" or why is not None:
            continue
        s = runs.get((tid, rnd, "solo"))
        if s and s[1] is None:
            pairs[(tid, level)].append((rnd, math.log(row["figure"] / s[0]["figure"]), row, s[0]))
    for v in pairs.values():
        v.sort(key=lambda x: x[0])
    return targets, units, claims, rows, evidence, runs, pairs


def report(study, allow_hooks):
    targets, units, claims, rows, evidence, runs, pairs = collect(study, allow_hooks)
    print(f"bound {BOUND * 100:.0f} percent (limits ratio {1 / (1 + BOUND):.4f} to {1 + BOUND:.4f}); rounds {ROUNDS}; at least {MIN_PAIRS} valid pairs per arm")
    classes = {}
    for tid, t in sorted(targets.items()):
        verdicts = []
        print(f"\n{tid} ({t['klass']}; {t['label']})")
        for a in ARMS:
            d = [x[1] for x in pairs[(tid, a)]]
            v = arm_verdict(d)
            verdicts.append(v)
            if len(d) > 1:
                n, m, h90, h95 = arm_stats(d)
                print(f"  {a:8s} neighbour: {n} pairs, arm over solo {math.exp(m):.4f}, 90% [{math.exp(m - h90):.4f}, {math.exp(m + h90):.4f}], "
                      f"95% [{math.exp(m - h95):.4f}, {math.exp(m + h95):.4f}] -> {v}")
                for key in ("cell_build_s", "cell_oltp_total_s"):
                    q = [x[2][key] / x[3][key] for x in pairs[(tid, a)] if x[2].get(key) and x[3].get(key)]
                    if q:
                        print(f"           descriptive, not deciding: {key[5:]} arm over solo, median {st.median(q):.4f} of {len(q)}")
            else:
                print(f"  {a:8s} neighbour: {len(d)} pairs -> {v}")
        by_round = {x[0]: x[2]["figure"] for x in pairs[(tid, "idle")]}
        nb = [math.log(x[2]["figure"] / by_round[x[0]]) for x in pairs[(tid, "compute")] if x[0] in by_round]
        if nb:
            print(f"  descriptive: compute neighbour over idle neighbour, geometric mean {math.exp(sum(nb) / len(nb)):.4f} of {len(nb)}")
        tv = combine(verdicts)
        classes.setdefault(t["klass"], []).append(tv)
        print(f"  TARGET {tv}")
    print()
    for k, v in sorted(classes.items()):
        print(f"CLASS {k}: {combine(v)} ({len(v)} cell{'s' if len(v) > 1 else ''})")
    print("\ninvalid or missing runs:")
    bad = sorted((u["id"], why) for _, why, u in runs.values() if why is not None)
    for uid, why in bad:
        print(f"  {uid}: {why}")
    print(f"  total {len(bad)} of {len(runs)}")
    for name, rec in sorted(evidence.items()):
        print(f"lane record {name}: throttle_ms {rec.get('throttle_ms')}, foreign_cpu_max {rec.get('foreign_cpu_max')}, co_runners {rec.get('host_co_runners')}, halted_by {rec.get('halted_by')}")
    missing = sorted({r['folder'] for r in rows if r['folder'] in claims} - set(evidence))
    if missing:
        print("claim folders with rows and no lane-evidence.json (read it before posting): " + ", ".join(missing))
    return 0


def need_topup(study, allow_hooks=False):
    targets, *_, pairs = collect(study, allow_hooks)
    return sorted(t for t in targets if any(len(pairs[(t, a)]) < ROUNDS for a in ARMS))


def heat(study, allow_hooks=False):
    runs = collect(study, allow_hooks)[5]
    done = [(row, why) for (tid, rnd, level), (row, why, _) in runs.items() if level != "solo" and row is not None]
    hot = sum(1 for _, why in done if why and why.startswith("throttled"))
    share = hot / len(done) if done else 0.0
    print(f"compare-lane target runs with a row: {len(done)}, throttled above 1 percent: {hot} ({share * 100:.0f} percent; stop above 20 percent once 20 runs exist)")
    return 3 if len(done) >= 20 and share > 0.20 else 0


def smoke(study, allow_hooks=False):
    """The smoke (never data): every unit of order-smoke.json is a valid run by the rules of the data runs. Exit 0 only then."""
    _, units, _, rows, evidence = load(study, data=False)
    bad = 0
    for uid, u in units.items():
        row, why = why_invalid(u, [r for r in rows if r["unit"] == uid], evidence, allow_hooks)
        bad += why is not None
        print(f"{uid}: {'OK' if why is None else 'INVALID: ' + why}" + (f", wall {row['figure']} s, throttle {row.get('throttle_ms')} ms" if row and row.get("figure") else ""))
    print("SMOKE OK" if units and not bad else f"SMOKE FAILED: {bad} of {len(units)}")
    return 0 if units and not bad else 1


def main(argv):
    if len(argv) < 3 or argv[1] not in ("report", "need-topup", "heat", "smoke"):
        print(__doc__, file=sys.stderr)
        return 2
    hooks = "--allow-test-hooks" in argv
    if argv[1] == "smoke":
        return smoke(argv[2], hooks)
    if argv[1] == "report":
        return report(argv[2], hooks)
    if argv[1] == "need-topup":
        print(",".join(need_topup(argv[2], hooks)))
        return 0
    return heat(argv[2], hooks)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
