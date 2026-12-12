#!/usr/bin/env python3
"""Synthetic tests for ab.py's drop reasons and own-process attribution (2026-10-25). Tiny files only, no load: python3 tools/test_ab.py [ab.py]

Cases: every dropped pair prints its reason (TEMP, THROTTLE by share and by count, unpaired); the study's own container root (own_pids / --own) is not a collision
while a foreign root still is; a round-0 collision still makes the verdict WEAK; a clean study has no drop lines. THROTTLE share per timed core (2026-10-25): a 2-core pair keeps/drops exactly
as before (boundary included), an 8-core pair with the same per-core share is kept, `ncores` absent counts as 2 and says so, arms with different `ncores` fall back the same way.
OTHER-BENCH (2026-10-26): a pair where EITHER arm overlapped other benchmark load is dropped as a pair with its own reason, ahead of TEMP and THROTTLE, listed in `dropped by reason`, not forced
weak; --keep-other-bench keeps the pairs and says so; a load below 0.5 cores, a sample without the field, and round 0 drop nothing.
AB_OLD=<path of the previous ab.py> additionally proves the 2-core output is byte-identical to that version."""

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
AB = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, "ab.py")
tmp = tempfile.mkdtemp(prefix="test-ab-", dir=os.path.expanduser("~/build-scratch"))
fails = []
T0 = 1_000_000.0


def rows(spec, **extra):
    """spec: round -> (pkg_a, pkg_b, thr_a_ms, thr_b_ms); each arm lasts 4 s, A then B, 20 s apart per round."""
    out = []
    for k, (pa, pb, ta, tb) in spec.items():
        for i, (arm, pkg, thr, v) in enumerate((("A", pa, ta, 100.0), ("B", pb, tb, 90.0))):
            t0 = T0 + k * 20 + i * 6
            out.append(
                {
                    "round": k,
                    "arm": arm,
                    "value": v + k * 0.01,
                    "pkg_c": pkg,
                    "throttle_ms": thr,
                    "t0": t0,
                    "t1": t0 + 4,
                    **extra,
                }
            )
    return out


def noise(samples):
    p = os.path.join(tmp, "noise.jsonl")
    with open(p, "w") as f:
        for s in samples:
            f.write(json.dumps(s) + "\n")
    return p


def quiet(ts, trees=0, roots=()):
    return {
        "ts": ts,
        "noisy": False,
        "timed_trees": trees,
        "timed_roots": list(roots),
        "other_bench_cores": 0,
        "other_bench_roots": [],
    }


def samples(upto=26, per=lambda ts: quiet(ts)):
    return [per(T0 + 2.5 * i) for i in range(-4, int(upto * 20 / 2.5))]


def run(rs, noise_samples, *extra):
    p = os.path.join(tmp, "r.jsonl")
    with open(p, "w") as f:
        for r in rs:
            f.write(json.dumps(r) + "\n")
    q = subprocess.run(
        [sys.executable, "-I", AB, p, "--noise", noise(noise_samples), *extra],
        capture_output=True,
        text=True,
        timeout=60,
    )
    return q.stdout


def check(name, ok, out):
    print(("PASS " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)
        print(out)


# 1. every pair drop names its reason (TEMP after 5 C, THROTTLE by share, THROTTLE by count when throttle_ms is absent), and the summary adds them up
spec = {k: (45, 46, 0, 0) for k in range(0, 13)}
spec[3] = (44, 55, 0, 0)  # TEMP
spec[4] = (45, 46, 0, 900)  # THROTTLE share: B throttled 900 ms of 4 s (22.5%) against 0
spec[5] = (55, 44, 0, 0)  # TEMP
out = run(rows(spec), samples())
check("TEMP drop prints its reason", "pair: dropped round 3 (TEMP: start temperature A 44 C vs B 55 C" in out, out)
check(
    "THROTTLE share drop prints its reason",
    "pair: dropped round 4 (THROTTLE: throttled share of wall time A 0.0% vs B 22.5%" in out,
    out,
)
check(
    "summary counts reasons",
    "dropped by reason: TEMP 2, THROTTLE 1" in out and "clean pairs 9, dropped 3 [3, 4, 5]" in out,
    out,
)
r = rows({k: (45, 46, 0, 0) for k in range(0, 13)})
for x in r:
    x.pop("throttle_ms")
    x["throttle"] = 2 if (x["round"] == 7 and x["arm"] == "B") else 0
out = run(r, samples())
check(
    "THROTTLE count drop prints its reason", "pair: dropped round 7 (THROTTLE: throttle count A 0 vs B 2)" in out, out
)

# 2. a noisy window drops the arm with a reason, the other arm's round says why it is unpaired
ns = samples(
    per=lambda ts: (
        {**quiet(ts), "noisy": True, "foreign": {"P0-3": 0.9, "E4-7": 0.0}}
        if T0 + 6 * 20 - 5 <= ts <= T0 + 6 * 20 + 2
        else quiet(ts)
    )
)
out = run(rows({k: (45, 46, 0, 0) for k in range(0, 13)}), ns)
check(
    "noisy drop prints its reason", "noise: dropped round 6 arm A (NOISY: foreign CPU over half a core 0.9)" in out, out
)
check(
    "unpaired round says why",
    "pair: round 6 unpaired (arm A missing" in out or "pair: round 6 unpaired (arm B missing" in out,
    out,
)


# 3. collision: the study's own container root (shim) plus its client root is NOT a collision when declared, a foreign root still is
def two(ts):
    return quiet(ts, 2, ["bash(1111)", "containerd-shim(2222)"]) if abs(ts - (T0 + 3 * 20 + 2)) < 3 else quiet(ts)


base = {k: (45, 46, 0, 0) for k in range(0, 13)}
out = run(rows(base), samples(per=two))
check(
    "undeclared second root: COLLISION and WEAK",
    "COLLISION: 2 timed trees at once" in out and "VERDICT: WEAK" in out,
    out,
)
out = run(rows(base, own_pids=[2222]), samples(per=two))
check(
    "declared own container: no collision, clean verdict",
    "COLLISION" not in out and "VERDICT: WEAK" not in out and "VERDICT:" in out,
    out,
)
out = run(rows(base), samples(per=two), "--own", "2222")
check("--own does the same for the whole file", "COLLISION" not in out and "VERDICT: WEAK" not in out, out)


def three(ts):
    return (
        quiet(ts, 3, ["bash(1111)", "containerd-shim(2222)", "bash(3333)"])
        if abs(ts - (T0 + 3 * 20 + 2)) < 3
        else quiet(ts)
    )


out = run(rows(base, own_pids=[2222]), samples(per=three))
check(
    "declared own container plus a FOREIGN root: still a collision",
    "COLLISION: 2 timed trees at once ['bash(1111)', 'bash(3333)']" in out and "VERDICT: WEAK" in out,
    out,
)


# an old sample without the root list keeps the sampler's count
def old(ts):
    return {"ts": ts, "noisy": False, "timed_trees": 2} if abs(ts - (T0 + 3 * 20 + 2)) < 3 else quiet(ts)


out = run(rows(base, own_pids=[2222]), samples(per=old))
check("sample without timed_roots keeps the count", "COLLISION" in out, out)

# 4. a clean study prints no drop line and a verdict
out = run(rows(base), samples())
check(
    "clean study: no drop lines",
    "dropped round" not in out
    and "pair:" not in out
    and "clean pairs 12, dropped 0" in out
    and "VERDICT: B better" in out,
    out,
)


# 5. THROTTLE share per timed core (2026-10-25). Arms last 4 s. Summed throttle_ms; 2 cores: share = ms / 4000 as before; N cores: ms / (4000 * N / 2).
def drops(out):
    return sorted(int(m.group(1)) for m in __import__("re").finditer(r"pair: dropped round (\d+) \(THROTTLE", out))


two_core = {k: (45, 46, 0, 0) for k in range(0, 13)}
two_core[2] = (45, 46, 100, 130)  # 0.75 point apart: kept
two_core[3] = (45, 46, 0, 40)  # exactly 1.0 point (40 / 4000): kept, the rule is "more than 1 point"
two_core[4] = (45, 46, 0, 60)  # 1.5 points: dropped
two_core[5] = (45, 46, 0, 900)  # 22.5 points: dropped
two_core[6] = (45, 46, 900, 0)  # the other way round: dropped
for label, extra in (
    ("no ncores field", {}),
    ("ncores=2 recorded", {"ncores": 2}),
    ("throttle_cores list of 2", {"throttle_cores": [6, 7]}),
):
    out = run(rows(two_core, **extra), samples())
    check(
        f"2-core pairs keep/drop as before ({label})",
        drops(out) == [4, 5, 6] and "clean pairs 9, dropped 3 [4, 5, 6]" in out,
        out,
    )
    if extra:
        check(
            f"2-core reason text unchanged, no note ({label})",
            "pair: dropped round 4 (THROTTLE: throttled share of wall time A 0.0% vs B 1.5%, more than 1 point apart)"
            in out,
            out,
        )
out = run(rows(two_core), samples())
check(
    "ncores absent: today's rule and the reason says so",
    "pair: dropped round 4 (THROTTLE: throttled share of wall time A 0.0% vs B 1.5%, more than 1 point apart; ncores not recorded, counted as 2)"
    in out,
    out,
)
OLD = os.environ.get("AB_OLD")
if OLD:
    new_out = run(rows(two_core, ncores=2), samples())  # leaves r.jsonl and noise.jsonl for the old version to read
    old_out = subprocess.run(
        [
            sys.executable,
            "-I",
            os.path.abspath(OLD),
            os.path.join(tmp, "r.jsonl"),
            "--noise",
            os.path.join(tmp, "noise.jsonl"),
        ],
        capture_output=True,
        text=True,
    ).stdout
    check(
        "AB_OLD: 2-core output byte-identical to the previous ab.py",
        new_out == old_out and "clean pairs 9" in new_out,
        new_out + "\n--- old ---\n" + old_out,
    )

# 8 timed cores: ms sums eight counters. Equal per-core share (20 ms each = 160 ms in both arms) is kept; a 0.25-point per-core difference (160 vs 240 ms, i.e. 4% vs 6% summed,
# 1.0% vs 1.5% per 2 cores) is kept; a real difference (160 vs 1600 ms: 1% vs 10% per 2 cores) is dropped.
eight = {k: (45, 46, 160, 160) for k in range(0, 13)}
eight[2] = (45, 46, 160, 240)
eight[3] = (45, 46, 160, 1600)
eight[4] = (45, 46, 1600, 160)
out = run(rows(eight, ncores=8), samples())
check(
    "8 cores, equal and slightly different per-core share are kept, a real difference is dropped",
    drops(out) == [3, 4] and "clean pairs 10, dropped 2 [3, 4]" in out,
    out,
)
check(
    "8-core reason names the scaling",
    "pair: dropped round 3 (THROTTLE: throttled share of wall time per 2 of 8 timed cores A 1.0% vs B 10.0%, more than 1 point apart)"
    in out,
    out,
)
out = run(rows({k: (45, 46, 160, 160) for k in range(0, 13)}, ncores=8), samples())
check(
    "8 cores, equal per-core share in every round: nothing dropped",
    drops(out) == [] and "clean pairs 12, dropped 0" in out and "VERDICT: B better" in out,
    out,
)
out = run(rows(eight, throttle_cores=[0, 2, 4, 6, 8, 10, 12, 14]), samples())
check("8-core list form behaves like ncores=8", drops(out) == [3, 4], out)
out = run(
    rows(eight), samples()
)  # the same file without ncores: today's rule, the 8-core pair 160 vs 240 is dropped (4% vs 6% summed)
check(
    "8-core data without ncores keeps today's rule (round 2 dropped) and says so",
    drops(out) == [2, 3, 4] and "ncores not recorded, counted as 2" in out,
    out,
)
mixed = rows(eight)
for x in mixed:
    if x["arm"] == "B":
        x["ncores"] = 8
out = run(mixed, samples())
check(
    "arms with different ncores fall back to 2 and say so",
    "ncores differ between arms (A None, B 8), counted as 2" in out and 2 in drops(out),
    out,
)


# 6. OTHER-BENCH (2026-10-26): either arm overlapped other benchmark load -> the pair is dropped with its own reason; --keep-other-bench keeps it. Arm windows are [t0 - 5, t1 + 5] and overlap
# (A of round k: T0+20k-5 .. +9, B: +1 .. +15), so one sample is placed where only one arm sees it: before A (T0+20k-5), after B (T0+20k+12.5), or between (T0+20k+2.5 sees both). The sample grid is 2.5 s.
def ob_per(hits, cores=1.2):
    def per(ts):
        for k, off in hits:
            if abs(ts - (T0 + 20 * k + off)) < 0.5:
                return {**quiet(ts), "other_bench_cores": cores, "other_bench_roots": ["java(4242)=1.2"]}
        return quiet(ts)

    return per


many = {k: (45, 46, 0, 0) for k in range(0, 17)}
many[7] = (44, 55, 0, 0)  # TEMP and OTHER-BENCH on the same round: OTHER-BENCH is named
many[9] = (44, 55, 0, 0)  # TEMP alone
hits = [(4, 12.5), (5, -5), (6, 2.5), (7, 12.5), (0, 12.5)]
ns = [quiet(T0 + 2.5 * i) for i in range(-4, 208)]
ns = [ob_per(hits)(x["ts"]) for x in ns]
check(
    "sampler grid hits the placed samples",
    sum(1 for x in ns if x["other_bench_cores"]) == 5,
    str(sum(1 for x in ns if x["other_bench_cores"])),
)
out = run(rows(many), ns)
check(
    "STRICT: arm B overlapped -> pair dropped, reason names the arm and the heavy root",
    "pair: dropped round 4 (OTHER-BENCH: arm B overlapped other benchmark load on non-timed cores ['java(4242)=1.2'])"
    in out,
    out,
)
check("STRICT: arm A overlapped -> pair dropped", "pair: dropped round 5 (OTHER-BENCH: arm A overlapped" in out, out)
check(
    "STRICT: both arms overlapped -> ONE pair drop naming both",
    "pair: dropped round 6 (OTHER-BENCH: arm A and B overlapped" in out and out.count("dropped round 6") == 1,
    out,
)
check(
    "STRICT: OTHER-BENCH wins over TEMP on the same round, TEMP alone still named",
    "pair: dropped round 7 (OTHER-BENCH:" in out and "pair: dropped round 9 (TEMP:" in out,
    out,
)
check(
    "STRICT: summed with the other reasons",
    "dropped by reason: OTHER-BENCH 4, TEMP 1" in out and "clean pairs 11, dropped 5 [4, 5, 6, 7, 9]" in out,
    out,
)
check(
    "STRICT: no row-level noise line for it, the OTHER-BENCH line keeps naming rounds (round 0 too)",
    "noise: dropped" not in out
    and "OTHER-BENCH: 5 round(s) overlapped other benchmark load on non-timed cores [0, 4, 5, 6, 7]" in out,
    out,
)
check(
    "STRICT: not forced weak, verdict still read from the clean pairs",
    "WEAK" not in out and "VERDICT: B better" in out,
    out,
)
out = run(rows(many), ns, "--keep-other-bench")
check(
    "--keep-other-bench: the overlapped pairs stay, only TEMP drops, and the line says kept",
    "OTHER-BENCH: 5 round(s)" in out
    and "KEPT in their pairs" in out
    and "pair: dropped round 4" not in out
    and "clean pairs 14, dropped 2 [7, 9]" in out
    and "dropped by reason: TEMP 2" in out
    and "WEAK" not in out,
    out,
)
low = [ob_per(hits, cores=0.4)(x["ts"]) for x in [quiet(T0 + 2.5 * i) for i in range(-4, 208)]]
out = run(rows(many), low)
check(
    "0.4 cores of other load is below the 0.5 threshold: nothing dropped for it",
    "OTHER-BENCH" not in out and "clean pairs 14, dropped 2 [7, 9]" in out,
    out,
)
nofield = [{k: v for k, v in x.items() if not k.startswith("other_bench")} for x in ns]
out = run(rows(many), nofield)
check(
    "samples without other_bench_cores are unknown, never a drop",
    "OTHER-BENCH" not in out and "clean pairs 14, dropped 2 [7, 9]" in out,
    out,
)
out = run(
    rows({k: (45, 46, 0, 0) for k in range(0, 17)}),
    [ob_per([(0, 12.5)])(x["ts"]) for x in [quiet(T0 + 2.5 * i) for i in range(-4, 208)]],
)
check(
    "round 0 (warm-up) overlapped: listed, no pair dropped",
    "OTHER-BENCH: 1 round(s) overlapped other benchmark load on non-timed cores [0]" in out
    and "clean pairs 16, dropped 0" in out
    and "pair:" not in out,
    out,
)


# 7. SIBLING LANE (2026-12-05, humem-ops#767): load pinned inside an accepted compare lane is split out of other_bench_cores by the sampler (other_bench_sibling_*); only the rest counts toward OTHER-BENCH.
def sib_per(hits, total=1.2, sibling=1.2, lane="compare2", extra_roots=()):
    def per(ts):
        for k, off in hits:
            if abs(ts - (T0 + 20 * k + off)) < 0.5:
                roots = ["uv(1689531)=%.2f" % sibling, *extra_roots]
                return {
                    **quiet(ts),
                    "other_bench_cores": total,
                    "other_bench_roots": roots,
                    "other_bench_sibling_cores": sibling,
                    "other_bench_sibling_lanes": {lane: sibling},
                    "other_bench_sibling_roots": [f"{lane}:uv(1689531)={sibling:.2f}"],
                }
        return quiet(ts)

    return per


sgrid = [quiet(T0 + 2.5 * i) for i in range(-4, 208)]
shits = [(4, 12.5), (5, -5), (6, 2.5), (0, 12.5)]
every = [(k, 2.5) for k in range(1, 17)]
clean16 = {k: (45, 46, 0, 0) for k in range(0, 17)}
out = run(rows(clean16), [sib_per(every)(x["ts"]) for x in sgrid])
check(
    "SIBLING: a neighbour on an accepted lane in every round drops no pair (the 2026-12-05 case: 16 of 16 rounds)",
    "OTHER-BENCH" not in out
    and "pair:" not in out
    and "clean pairs 16, dropped 0" in out
    and "VERDICT: B better" in out,
    out,
)
check(
    "SIBLING: the output prints the sibling load, with the rounds",
    "SIBLING-LANE: 16 round(s) overlapped an accepted compare lane, kept [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16]"
    in out
    and "WEAK" not in out,
    out,
)
out = run(rows(many), [sib_per(shits)(x["ts"]) for x in sgrid])
check(
    "SIBLING: round 0 is listed, other reasons still apply (TEMP alone drops 7 and 9)",
    "SIBLING-LANE: 4 round(s) overlapped an accepted compare lane, kept [0, 4, 5, 6]" in out
    and "clean pairs 14, dropped 2 [7, 9]" in out
    and "dropped by reason: TEMP 2" in out,
    out,
)
mixed_ns = [sib_per(shits, total=2.4, sibling=1.2, extra_roots=["java(4242)=1.20"])(x["ts"]) for x in sgrid]
out = run(rows(many), mixed_ns)
check(
    "SIBLING: sibling plus a non-sibling job over 0.5 still drops the pair, and the reason names only the non-sibling root",
    "pair: dropped round 4 (OTHER-BENCH: arm B overlapped other benchmark load on non-timed cores ['java(4242)=1.20'])"
    in out
    and "uv(1689531)" not in out.split("clean pairs")[0]
    and "SIBLING-LANE: 4 round(s)" in out,
    out,
)
small = [sib_per(shits, total=1.7, sibling=1.2, extra_roots=["java(4242)=0.50"])(x["ts"]) for x in sgrid]
out = run(rows(many), small)
check(
    "SIBLING: the non-sibling part is compared with 0.5 on its own (1.7 total, 1.2 sibling: exactly 0.5 does not drop)",
    "OTHER-BENCH" not in out and "clean pairs 14, dropped 2 [7, 9]" in out,
    out,
)
over = [sib_per(shits, total=1.8, sibling=1.2, extra_roots=["java(4242)=0.60"])(x["ts"]) for x in sgrid]
out = run(rows(many), over)
check("SIBLING: 0.6 non-sibling drops it", "pair: dropped round 4 (OTHER-BENCH" in out, out)
nosib = [
    {**x, "other_bench_cores": 1.2, "other_bench_roots": ["uv(1689531)=1.20"]}
    if abs((x["ts"] - T0 - 2.5) % 20) < 0.5
    else x
    for x in sgrid
]
out = run(rows(clean16), nosib)
check(
    "SIBLING: the same load WITHOUT the sibling fields (an older sampler) drops every pair exactly as the 2026-10-26 rule, and prints no SIBLING line",
    "SIBLING-LANE" not in out and "clean pairs 0, dropped 16" in out and "dropped by reason: OTHER-BENCH 16" in out,
    out,
)
out_old_style = run(rows(many), [ob_per(hits)(x["ts"]) for x in [quiet(T0 + 2.5 * i) for i in range(-4, 208)]])
check(
    "SIBLING: samples with other_bench_cores and no sibling field are unchanged (same drops as section 6)",
    "clean pairs 11, dropped 5 [4, 5, 6, 7, 9]" in out_old_style and "SIBLING-LANE" not in out_old_style,
    out_old_style,
)
out = run(rows(clean16), [sib_per(every)(x["ts"]) for x in sgrid], "--keep-other-bench")
check(
    "SIBLING: --keep-other-bench changes nothing about the sibling line",
    "SIBLING-LANE: 16 round(s)" in out and "OTHER-BENCH" not in out,
    out,
)

import shutil

shutil.rmtree(tmp, ignore_errors=True)
print("ALL PASS" if not fails else "FAILED: " + ", ".join(fails))
sys.exit(1 if fails else 0)
