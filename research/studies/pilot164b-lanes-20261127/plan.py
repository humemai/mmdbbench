#!/usr/bin/env python3
"""plan.py: the seeded, balanced order of the new pilot of mmdbbench#164 and the claims that carry it. Standard library only; the same arguments give the same bytes.

  plan.py build                      writes study/order-smoke.json, study/order.json and claims.tsv, and prints the balance checks and the hours
  plan.py topup N T1,T2 [--out DIR]  top-up round N (1 or 2) for the named targets: DIR/order-t<N>.json (default study/) and its claim lines

DESIGN (PREREG.md section 3). A round holds, for every target: one run on the `solo` lane (cores 0-11), one on compare1 with compare2 idle, one on compare1
with the compute probe running on compare2 for the whole run. The solo runs of a round are one claim; the compare runs of a round are one claim on compare1 and
one on compare2, which run the units in lock step. compare3 is not used, so at most two lanes are busy.
Balance: the target order of a round is a rotation of a seeded permutation (every target in every position once or twice in 6 rounds); of the 6 rounds every
target has 3 with the idle run first and 3 with the busy run first; the odd rounds run solo first and the even rounds compare first, so a steady drift of the
host cancels inside the pair of a round.
"""
import hashlib
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY_NAME = "pilot164b-lanes-20261127"
ISSUE = "humemai/mmdbbench#164"
SEED, ROUNDS, MEMORY_GB = 20261127, 6, 12
SMOKE_TARGET = "composed_qdrant_neo4j.atomicity"
CALLS = {  # claim stages per queue_add_many call (at most 12 claims), in the order the host runs them
    "Q0": ["ms", "mc"],
    "Q1": ["r1s", "r1c", "r2c", "r2s", "r3s", "r3c", "r4c", "r4s"],
    "Q2": ["r5s", "r5c", "r6c", "r6s"],
}
WHEN = {"Q0": "when the mini is idle, from 2026-12-11", "Q1": "after the smoke is judged OK", "Q2": "right after Q1"}
# hours, assumptions (low, central, high): seconds per unit outside the cell's wall time (gate wait, start, stop); compare-lane wall over solo wall; seconds per claim stage
OVERHEAD_S, INFLATE, STAGE_S = (30, 90, 200), (1.0, 1.05, 1.15), (60, 300, 600)


def targets():
    with open(os.path.join(HERE, "study", "targets.json"), encoding="utf-8") as fh:
        return json.load(fh)["targets"]


def unit(leg, rnd, t, level, stage):
    solo = level == "solo"
    return {"id": f"{leg}.r{rnd}.{t['id']}.{level}", "stage": stage, "kind": "solo" if solo else "perm", "target": t["id"], "level": level, "round": rnd,
            "position": "solo" if solo else "compare1", "busy_lane": "compare2" if level == "compute" else None,
            "busy_stream": "probe:cpu" if level == "compute" else None, "light_lanes": [], "box_s": round(t["wall_s"])}


def claim(stage, lane, out):
    cls = "compute" if lane == "compare2" else None
    return {"out": out, "lane": lane, "stage": stage, "cell_class": cls, "claimable": True, "study": STUDY_NAME, "issue": ISSUE, "job": f"{STUDY_NAME}@{out}",
            "note": f"new lane pilot of #164, {out}, lane {lane}"}


def claims_of(stages):
    out = []
    for stage in stages:
        name = stage[:-1] if stage[:-1] else stage
        if stage.endswith("s"):
            out.append(claim(stage, "solo", f"{name}-solo"))
        else:
            out += [claim(stage, "compare1", f"{name}-c1"), claim(stage, "compare2", f"{name}-c2")]
    return out


def order(leg, data, units, stages, tgts):
    return {"leg": leg, "data": data, "claimable": True, "seed": SEED, "salt": 0, "claims": claims_of(stages), "units": units,
            "targets": [{"id": t["id"], "workload": "cell:" + t["id"]} for t in tgts]}


def build_main(tgts):
    rng = random.Random(SEED)
    ids = sorted(t["id"] for t in tgts)
    by = {t["id"]: t for t in tgts}
    base = rng.sample(ids, len(ids))
    first = {}
    for tid in ids:
        v = ["idle"] * (ROUNDS // 2) + ["compute"] * (ROUNDS // 2)
        rng.shuffle(v)
        first[tid] = v
    units, stages = [], []
    for r in range(1, ROUNDS + 1):
        seq = base[(r - 1) % len(base):] + base[:(r - 1) % len(base)]
        solo = [unit("p", r, by[x], "solo", f"r{r}s") for x in seq]
        comp = []
        for x in seq:
            a = first[x][r - 1]
            comp += [unit("p", r, by[x], lv, f"r{r}c") for lv in (a, "compute" if a == "idle" else "idle")]
        pair = [(f"r{r}s", solo), (f"r{r}c", comp)]
        for name, us in (pair if r % 2 else pair[::-1]):
            stages.append(name)
            units += us
    return order("p", True, units, stages, tgts), first


def build_smoke(tgts):
    t = next(x for x in tgts if x["id"] == SMOKE_TARGET)
    units = [unit("m", 1, t, "solo", "ms"), unit("m", 1, t, "idle", "mc"), unit("m", 1, t, "compute", "mc")]
    return order("m", False, units, ["ms", "mc"], tgts)


def check(o, first):
    ids = sorted({u["target"] for u in o["units"]})
    for tid in ids:
        us = [u for u in o["units"] if u["target"] == tid]
        for lv in ("solo", "idle", "compute"):
            assert sorted(u["round"] for u in us if u["level"] == lv) == list(range(1, ROUNDS + 1)), (tid, lv)
        assert first[tid].count("idle") == ROUNDS // 2
    pos = {tid: [] for tid in ids}
    for r in range(1, ROUNDS + 1):
        for i, u in enumerate(u for u in o["units"] if u["stage"] == f"r{r}s"):
            pos[u["target"]].append(i)
    for tid in ids:
        assert max(pos[tid].count(i) for i in range(len(ids))) <= 2, (tid, pos[tid])
    print(f"balance: {len(ids)} targets, {ROUNDS} rounds, {len(o['units'])} units; every target has {ROUNDS} solo, idle and compute runs, {ROUNDS // 2} idle first; "
          f"no target holds one position of the solo stage more than twice")


def stage_hours(o, stage, by, i):
    s = STAGE_S[i]
    for u in o["units"]:
        if u["stage"] == stage:
            s += by[u["target"]]["wall_s"] * (1.0 if u["kind"] == "solo" else INFLATE[i]) + OVERHEAD_S[i]
    return s / 3600


def write(path, doc):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(f"wrote {os.path.relpath(path, HERE)} sha256 {hashlib.sha256(open(path, 'rb').read()).hexdigest()}")


def build():
    tgts = targets()
    by = {t["id"]: t for t in tgts}
    main_o, first = build_main(tgts)
    smoke = build_smoke(tgts)
    check(main_o, first)
    write(os.path.join(HERE, "study", "order-smoke.json"), smoke)
    write(os.path.join(HERE, "study", "order.json"), main_o)
    head = ["order", "queue_call", "host", "lane", "cell_class", "memory_gb", "issue", "study", "out", "after", "resource locks", "estimated hours (not a queue argument)", "note"]
    lines, n, tot, prev = [head], 0, {}, None
    for call, stages in CALLS.items():
        o = smoke if call == "Q0" else main_o
        if call == "Q1":
            prev = None  # the first data claim waits for nothing: the smoke is judged by hand before this call
        for stage in stages:
            h = [stage_hours(o, stage, by, i) for i in range(3)]
            kind = "solo" if stage.endswith("s") else "compare"
            tot.setdefault((call, kind), [0, 0, 0])
            tot[(call, kind)] = [a + b for a, b in zip(tot[(call, kind)], h)]
            mine = [c for c in o["claims"] if c["stage"] == stage]
            for c in mine:
                n += 1
                if prev is None:
                    after = "-"
                else:  # a claim waits for the claim of the stage before it: its own lane when that stage has it, else that stage's first claim
                    after = STUDY_NAME + "@" + next((p["out"] for p in prev if p["lane"] == c["lane"]), prev[0]["out"])
                lines.append([str(n), f"queue_add_many {call} ({WHEN[call]})", "mini", c["lane"], c["cell_class"] or "-", str(MEMORY_GB), ISSUE, STUDY_NAME, c["out"], after, "-",
                              f"{h[1]:.2f}", c["note"]])
            prev = mine
    with open(os.path.join(HERE, "claims.tsv"), "w", encoding="utf-8") as fh:
        fh.write("".join("\t".join(x) + "\n" for x in lines))
    print(f"wrote claims.tsv: {n} claims in {len(CALLS)} queue calls (" + ", ".join(f"{k} {sum(1 for x in lines[1:] if x[1].split()[1] == k)}" for k in CALLS) + " claims)")
    print("\nhours of host time (the two compare claims of a stage run side by side and count once): low / central / high")
    print(f"  assumptions: per run {OVERHEAD_S} s outside the cell, compare-lane wall {INFLATE} times the solo wall, per stage {STAGE_S} s")
    sums = {"smoke solo": [0, 0, 0], "smoke compare": [0, 0, 0], "rounds solo": [0, 0, 0], "rounds compare": [0, 0, 0]}
    for (batch, kind), h in tot.items():
        key = ("smoke " if batch == "Q0" else "rounds ") + kind
        sums[key] = [a + b for a, b in zip(sums[key], h)]
    for k, h in sums.items():
        print(f"  {k:18s} {h[0]:5.1f} {h[1]:5.1f} {h[2]:5.1f}")
    base = [sum(h[i] for h in sums.values()) for i in range(3)]
    one = [stage_hours(main_o, "r1s", by, i) + stage_hours(main_o, "r1c", by, i) for i in range(3)]
    comp = [sums["smoke compare"][i] + sums["rounds compare"][i] for i in range(3)]
    print(f"  smoke and six rounds {base[0]:5.1f} {base[1]:5.1f} {base[2]:5.1f}   of which both compare lanes held {comp[0]:.1f} {comp[1]:.1f} {comp[2]:.1f} h")
    print(f"  one top-up round of all targets (solo + compare) {one[0]:.1f} {one[1]:.1f} {one[2]:.1f}; at most two: ceiling {base[2] + 2 * one[2]:.1f} h")
    by_batch = {}
    for (batch, _), h in tot.items():
        by_batch[batch] = by_batch.get(batch, 0) + h[1]
    print("  central hours per queue call: " + ", ".join(f"{b} {h:.1f}" for b, h in by_batch.items()))


def topup(n, names, outdir):
    tgts = targets()
    chosen = [t for t in tgts if t["id"] in names]
    assert n in (1, 2) and chosen and len(chosen) == len(names), "top-up 1 or 2, of targets of targets.json"
    rnd = ROUNDS + n
    solo = [unit("p", rnd, t, "solo", f"t{n}s") for t in chosen]
    comp = []
    for i, t in enumerate(chosen):
        levels = ("idle", "compute") if (i + n) % 2 else ("compute", "idle")
        comp += [unit("p", rnd, t, lv, f"t{n}c") for lv in levels]
    o = order(f"t{n}", True, solo + comp, [f"t{n}s", f"t{n}c"], tgts)
    write(os.path.join(outdir, f"order-t{n}.json"), o)
    by = {t["id"]: t for t in tgts}
    print("queue in one call, solo first (lane, cell_class, memory_gb, issue, study, out, after, hours):")
    for c in o["claims"]:
        after = "-" if c["lane"] == "solo" else f"{STUDY_NAME}@t{n}-solo"
        print("\t".join([c["lane"], c["cell_class"] or "-", str(MEMORY_GB), ISSUE, STUDY_NAME, c["out"], after, f"{stage_hours(o, c['stage'], by, 1):.2f}"]))


if __name__ == "__main__":
    if sys.argv[1:2] == ["build"]:
        build()
    elif sys.argv[1:2] == ["topup"]:
        topup(int(sys.argv[2]), sys.argv[3].split(","), sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else os.path.join(HERE, "study"))
    else:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
