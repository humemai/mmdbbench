#!/usr/bin/env python3
"""e2_plan.py: the E2 (cell classes, solo versus beside) and E2L (resource lock) run plans, seeded and reproducible, plus the study variant for E2L. No side effect.

  e2_plan.py plan --seed 20261114 --n 10 [--json OUT]        the rep-major randomised block plan for E2: every block holds ALL arms of ALL shapes for one class
  e2_plan.py hours --ranges e2/ranges.json                   E2 hours at each stage of the ladder (arithmetic on logged per-run seconds, labelled assumptions)
  e2_plan.py lock --seed 20261114                           the E2L condition order (two passes, the second reversed: ABBA)
  e2_plan.py variant SRC_STUDY DST_STUDY --id ID --rounds R  copy a kit study folder, set id, rounds and max_round (no top-up); the SHA256SUMS lines are checked, not changed
  e2_plan.py --selftest

ARMS (fixed before any run). The VICTIM is one paper cell of a class, launched the way the campaign launches it, once per run:
  shape S12 = the paper shape, cpuset 0-11; shape SP = one P pair {0,2} (SMT siblings 1,3 idle), the lane shape. Co-runners never share a victim CPU.
  a0   alone, S12 (the reference of S12)      a0z  alone again, S12 (the A/A control of S12)
  h6   S12 + hog-6 (bwhog bw 6 x 512 MiB on E cores 12-17: the bulk lane at the full size the bw_heavy resource lock allows)
  p0   alone, SP (the reference of SP)        p0z  alone again, SP (the A/A control of SP)
  l1   SP + one compare lane with the small unit set (kit lane set 3 of N=3: j_rd_plain j_ctl n_tx n_ctl) on {4,6}
  l2   SP + two HEAVY compare lanes (kit lane sets 1 and 2 of N=3: j_ins_ts n_vec n_ctl / j_rd_tagged n_upd n_ctl) on {4,6} and {8,10}:
       with the victim, all three P pairs are busy (the 'three compare lanes' of the layout; the victim takes the place of one)
A BLOCK is one run of each of the 7 arms, in a seeded random order; odd blocks use the order, even blocks use it reversed (ABBA over every two blocks).
Ratios are paired inside a block: arm / the reference of its shape; the A/A is the shape's z arm / its reference; p0 / a0 is the shape check.
LADDER of blocks per class: 3, 5, 10 (repetitions-scale-with-the-claim: an ACCEPT claims a shift below 1.3x, so 10 per arm; a REJECT needs 3, 5 or 10 by its size).
"""
import hashlib
import json
import os
import random
import shutil
import sys

ARMS = {
    "a0": {"shape": "S12", "role": "ref", "corun": []},
    "a0z": {"shape": "S12", "role": "aa", "corun": []},
    "h6": {"shape": "S12", "role": "beside", "corun": [{"kind": "hog", "mode": "bw", "procs": 6, "mib": 512, "cpus": "12-17"}]},
    "p0": {"shape": "SP", "role": "ref", "corun": []},
    "p0z": {"shape": "SP", "role": "aa", "corun": []},
    "l1": {"shape": "SP", "role": "beside", "corun": [{"kind": "lane", "set": "3", "lane": 3, "cpus": "4,6"}]},
    "l2": {"shape": "SP", "role": "beside", "corun": [{"kind": "lane", "set": "3", "lane": 1, "cpus": "4,6"}, {"kind": "lane", "set": "3", "lane": 2, "cpus": "8,10"}]},
}
SHAPES = {"S12": "0-11", "SP": "0,2"}
CLASS_ORDER = ["cpu_short", "mid", "memory_heavy"]
LADDER = [3, 5, 10]
LANE_WARM_S = 150.0   # ASSUMED per run with lane co-runners: start the lanes, one full unit round of steady state before the victim, stop afterwards
HOG_WARM_S = 30.0     # ASSUMED per run with a hog: start, steady state, stop
# the E2L lock conditions: the victim is a compare lane (kit solo set on {0,2}); hog size as in E2
LOCK_CONDITIONS = {
    "c0": [],
    "c1": [{"kind": "hog", "mode": "bw", "procs": 1, "mib": 512, "cpus": "12"}],
    "c6": [{"kind": "hog", "mode": "bw", "procs": 6, "mib": 512, "cpus": "12-17"}],
    "c6l": [{"kind": "hog", "mode": "bw", "procs": 6, "mib": 512, "cpus": "12-17"}, {"kind": "lane", "set": "3", "lane": 2, "cpus": "4,6"}, {"kind": "lane", "set": "3", "lane": 3, "cpus": "8,10"}],
    "cio": [{"kind": "hog", "mode": "io", "procs": 1, "mib": 256, "cpus": "12"}],
}
LOCK_ROUNDS = 6   # rounds 1..6 after the dropped round 0, per condition and pass; 2 passes give 12 pairs per condition and figure


def rng(*parts):
    return random.Random(int(hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()[:16], 16))


def block_order(seed, cls, k, arms=None):
    names = sorted(arms or ARMS)
    pair = (k - 1) // 2
    perm = names[:]
    rng(seed, cls, "block-pair", pair).shuffle(perm)
    return perm if k % 2 == 1 else perm[::-1]


def plan(seed, n, classes=None):
    out = {"seed": seed, "ladder": LADDER, "arms": ARMS, "shapes": SHAPES, "classes": {}}
    for c in classes or CLASS_ORDER:
        out["classes"][c] = [{"block": k, "order": block_order(seed, c, k)} for k in range(1, n + 1)]
    return out


def arm_overhead_s(arm):
    kinds = {c["kind"] for c in ARMS[arm]["corun"]}      # co-runners of one arm start together: the slowest warm-up counts once
    return max([LANE_WARM_S if k == "lane" else HOG_WARM_S for k in kinds] or [0.0])


def block_wall_s(run_wall_s):
    return sum(run_wall_s + arm_overhead_s(a) for a in ARMS)


def hours(ranges):
    rows = {}
    for c in CLASS_ORDER:
        d = ranges["classes"][c]["run_wall_s"]
        rows[c] = {"run_wall_s": d, "block_h": block_wall_s(d) / 3600.0, "stages": {n: n * block_wall_s(d) / 3600.0 for n in LADDER}}
    rows["total"] = {n: sum(rows[c]["stages"][n] for c in CLASS_ORDER) for n in LADDER}
    return rows


def hours_md(rows):
    lines = ["| class | per-run wall s (logged phases + assumed overhead) | one block (7 runs) h | " + " | ".join(f"n={n} h" for n in LADDER) + " |",
             "|---|---|---|" + "---|" * len(LADDER)]
    for c in CLASS_ORDER:
        r = rows[c]
        lines.append(f"| {c} | {r['run_wall_s']:.0f} | {r['block_h']:.2f} | " + " | ".join(f"{r['stages'][n]:.1f}" for n in LADDER) + " |")
    lines.append("| all classes | | | " + " | ".join(f"{rows['total'][n]:.1f}" for n in LADDER) + " |")
    return "\n".join(lines)


def lock_plan(seed):
    names = sorted(LOCK_CONDITIONS)
    p1 = names[:]
    rng(seed, "token", 1).shuffle(p1)   # the stream label stays "token": it seeds the registered order of the conditions (DECISIONS #353); a new label would change the plan
    return {"seed": seed, "rounds": LOCK_ROUNDS, "passes": [p1, p1[::-1]], "conditions": LOCK_CONDITIONS}


def variant(src, dst, sid, rounds):
    if os.path.exists(dst):
        raise SystemExit(f"{dst} exists: a variant never overwrites")
    shutil.copytree(src, dst)
    try:
        return _edit_variant(dst, sid, rounds)
    except BaseException:
        shutil.rmtree(dst, ignore_errors=True)      # a failed variant leaves nothing behind
        raise


def _edit_variant(dst, sid, rounds):
    sj = os.path.join(dst, "study.json")
    st = json.load(open(sj))
    st["id"], st["rounds"], st["max_round"] = sid, rounds, rounds
    with open(sj, "w") as fh:
        json.dump(st, fh, indent=1, sort_keys=True)
    sums = os.path.join(dst, "SHA256SUMS")
    lines = []
    for line in open(sums):
        if not line.strip():
            continue
        want, name = line.split(None, 1)
        name = name.strip().lstrip("*")
        got = hashlib.sha256(open(os.path.join(dst, name), "rb").read()).hexdigest()
        if name == "study.json":        # the one file the variant edits: its line is rewritten, every other line must still match the byte copy
            want = got
        elif got != want:
            raise SystemExit(f"{name}: sha256 differs from SHA256SUMS in the copy: the variant is not a byte copy")
        lines.append(f"{want}  {name}\n")
    with open(sums, "w") as fh:
        fh.writelines(lines)
    return st


def selftest():
    import tempfile
    assert sorted(block_order(1, "mid", 1)) == sorted(ARMS)
    assert block_order(1, "mid", 2) == block_order(1, "mid", 1)[::-1]            # ABBA over two blocks
    assert block_order(1, "mid", 1) == block_order(1, "mid", 1)                  # reproducible from the seed
    assert len({tuple(block_order(s, "mid", 1)) for s in range(20)}) > 10        # and different for different seeds
    firsts = {block_order(s, "mid", 1)[0] for s in range(40)}
    assert len(firsts) >= 4, firsts                                              # the first arm really varies with the seed
    p = plan(7, 10)
    assert list(p["classes"]) == CLASS_ORDER and all(len(v) == 10 for v in p["classes"].values())
    json.dumps(p)
    assert arm_overhead_s("a0") == 0.0 and arm_overhead_s("h6") == HOG_WARM_S and arm_overhead_s("l2") == LANE_WARM_S
    for a, d in ARMS.items():                                                    # every shape has exactly one ref and one aa; beside arms name no victim cpu
        assert d["shape"] in SHAPES
    for s in SHAPES:
        assert sorted(d["role"] for d in ARMS.values() if d["shape"] == s).count("ref") == 1 and sorted(d["role"] for d in ARMS.values() if d["shape"] == s).count("aa") == 1
    victim_sp = {0, 2}
    for a, d in ARMS.items():
        for c in d["corun"]:
            cpus = set()
            for part in c["cpus"].split(","):
                lo, _, hi = part.partition("-")
                cpus |= set(range(int(lo), int(hi or lo) + 1))
            assert not (cpus & victim_sp), (a, c)
            if d["shape"] == "S12":
                assert not (cpus & set(range(0, 12))), (a, c)                    # beside a paper-shape victim only E cores
    rows = hours({"classes": {c: {"run_wall_s": 100.0 * (i + 1)} for i, c in enumerate(CLASS_ORDER)}})
    assert abs(rows["cpu_short"]["block_h"] - (7 * 100.0 + 30 + 150 + 150) / 3600) < 1e-9
    assert rows["total"][10] > rows["total"][3] > 0 and "all classes" in hours_md(rows)
    t = lock_plan(5)
    assert t["passes"][1] == t["passes"][0][::-1] and sorted(t["passes"][0]) == sorted(LOCK_CONDITIONS)
    with tempfile.TemporaryDirectory() as td:
        src = os.path.join(td, "s")
        os.mkdir(src)
        open(os.path.join(src, "run_one.sh"), "w").write("#!/bin/sh\n")
        json.dump({"id": "x", "rounds": 12, "max_round": 20}, open(os.path.join(src, "study.json"), "w"))
        h = hashlib.sha256(b"#!/bin/sh\n").hexdigest()
        hs = hashlib.sha256(open(os.path.join(src, "study.json"), "rb").read()).hexdigest()
        open(os.path.join(src, "SHA256SUMS"), "w").write(f"{h}  run_one.sh\n{hs}  study.json\n")
        st = variant(src, os.path.join(td, "d"), "x-r6", 6)
        assert st["rounds"] == 6 and st["max_round"] == 6 and st["id"] == "x-r6"
        got = dict(reversed(x.split("  ")) for x in open(os.path.join(td, "d", "SHA256SUMS")).read().splitlines())
        assert got["run_one.sh"] == h and got["study.json"] == hashlib.sha256(open(os.path.join(td, "d", "study.json"), "rb").read()).hexdigest() != hs
        open(os.path.join(src, "run_one.sh"), "w").write("changed\n")
        try:
            variant(src, os.path.join(td, "d2"), "y", 6)
            raise AssertionError("a changed script was copied")
        except SystemExit:
            pass
    print("e2_plan selftest ok")


def main(argv):
    if argv[:1] == ["--selftest"]:
        selftest()
        return 0

    def opt(name, default=None):
        return argv[argv.index(name) + 1] if name in argv else default
    if argv[:1] == ["plan"]:
        p = plan(opt("--seed", "20261114"), int(opt("--n", "10")))
        if opt("--json"):
            json.dump(p, open(opt("--json"), "w"), indent=1)
        for c, blocks in p["classes"].items():
            print(c, *[f"b{b['block']}:{'-'.join(b['order'])}" for b in blocks[:3]], "...")
        return 0
    if argv[:1] == ["hours"]:
        print(hours_md(hours(json.load(open(opt("--ranges"))))))
        return 0
    if argv[:1] == ["lock"]:
        print(json.dumps(lock_plan(opt("--seed", "20261114")), indent=1))
        return 0
    if argv[:1] == ["variant"] and len(argv) >= 3:
        variant(argv[1], argv[2], opt("--id"), int(opt("--rounds")))
        print("variant written:", argv[2])
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
