#!/usr/bin/env python3
"""Synthetic tests for laptop_noise.timed_trees (no load, no /proc writes): python3 tools/test_laptop_noise.py"""

import importlib.machinery
import importlib.util
import os
import sys

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_loader(
    "laptop_noise",
    importlib.machinery.SourceFileLoader(
        "laptop_noise",
        os.path.join(
            os.path.dirname(os.path.abspath(__file__)), sys.argv[1] if len(sys.argv) > 1 else "laptop_noise.py"
        ),
    ),
)
ln = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ln)
HZ, DT, T = ln.HZ, 5.0, {6, 7}
ALL = set(range(16))


def world(procs, allowed):
    """procs: pid -> (comm, ppid, busy_cores, flags). Returns (cur, prev, allowed_fn)."""
    cur = {p: (c, int(b * HZ * DT) + 1000, 0, pp, fl) for p, (c, pp, b, fl) in procs.items()}
    prev = {p: (c, 1000, 0, pp, fl) for p, (c, pp, b, fl) in procs.items()}
    return cur, prev, lambda pid: allowed.get(pid, ALL)


def run(procs, allowed, **kw):
    cur, prev, al = world(procs, allowed)
    return ln.timed_trees(cur, prev, DT, T, allowed=al, **kw)


base = {1: ("systemd", 0, 0, 0), 50: ("systemd", 1, 0, 0)}  # 50 = systemd --user
fails = []


def check(name, got, want_n):
    ok = got[0] == want_n
    print(("PASS " if ok else "FAIL ") + f"{name}: {got}")
    if not ok:
        fails.append(name)


# 1. one study: driver bash (unpinned) -> taskset python (pinned) -> its pinned child JVM: one tree
check(
    "one study with a child",
    run(
        {**base, 100: ("bash", 50, 0, 0), 101: ("python3", 100, 1.0, 0), 102: ("java", 101, 1.0, 0)},
        {101: {6, 7}, 102: {6, 7}},
    ),
    1,
)
# 2. JMH harness with two forked JVMs: one tree
check(
    "JMH forks",
    run(
        {
            **base,
            100: ("bash", 50, 0, 0),
            101: ("java", 100, 0.2, 0),
            102: ("java", 101, 1, 0),
            103: ("java", 101, 1, 0),
        },
        {101: {6, 7}, 102: {6, 7}, 103: {6, 7}},
    ),
    1,
)
# 3. two studies, two drivers: two trees (the 2026-10-23 incident)
check(
    "two studies",
    run(
        {
            **base,
            100: ("bash", 50, 0, 0),
            101: ("python3", 100, 1.0, 0),
            200: ("bash", 50, 0, 0),
            201: ("python3", 200, 1.0, 0),
        },
        {101: {6, 7}, 201: {6, 7}},
    ),
    2,
)
# 4. docker: two containers under two shims pinned by cpuset
check(
    "two containers",
    run(
        {
            **base,
            300: ("containerd-shim", 1, 0, 0),
            301: ("java", 300, 1, 0),
            310: ("containerd-shim", 1, 0, 0),
            311: ("java", 310, 1, 0),
        },
        {301: {6, 7}, 311: {6, 7}},
    ),
    2,
)
check(
    "one container",
    run(
        {**base, 300: ("containerd-shim", 1, 0, 0), 301: ("java", 300, 1, 0), 302: ("java", 301, 1, 0)},
        {301: {6, 7}, 302: {6, 7}},
    ),
    1,
)
# 5. two detached jobs re-parented to systemd --user: the pinned top is the root, so still two
check(
    "two setsid -f jobs", run({**base, 400: ("busy", 50, 1, 0), 401: ("busy", 50, 1, 0)}, {400: {6, 7}, 401: {6, 7}}), 2
)
# 6. pinned elsewhere or unpinned: nothing
check(
    "other cores",
    run(
        {**base, 100: ("bash", 50, 0, 0), 101: ("java", 100, 2, 0), 201: ("java", 100, 2, 0)},
        {101: {14, 15}, 201: set(range(16))},
    ),
    0,
)
# 7. kernel threads pinned to one timed core (kworker/6:1, ksoftirqd/6) are not jobs
check(
    "kernel threads",
    run(
        {
            **base,
            2: ("kthreadd", 0, 0, 0x200000),
            20: ("kworker/6:1", 2, 0.3, 0x200000),
            21: ("ksoftirqd/7", 2, 0.3, 0x200000),
            101: ("python3", 50, 1, 0),
        },
        {20: {6}, 21: {7}, 101: {6, 7}},
    ),
    1,
)
# 8. a pinned but idle process (below --busy) does not count; a new process (not in prev) is skipped
check(
    "idle pinned",
    run(
        {**base, 100: ("bash", 50, 0, 0), 101: ("python3", 100, 1, 0), 201: ("java", 50, 0.01, 0)},
        {101: {6, 7}, 201: {6, 7}},
    ),
    1,
)
cur, prev, al = world({**base, 101: ("python3", 50, 1, 0), 201: ("python3", 50, 1, 0)}, {101: {6, 7}, 201: {6, 7}})
del prev[201]
check("new process skipped", ln.timed_trees(cur, prev, DT, T, allowed=al), 1)
# 9. a process that exited between the stat scan and the status read (allowed None) is ignored
check(
    "vanished",
    run({**base, 101: ("python3", 50, 1, 0), 201: ("python3", 50, 1, 0)}, {101: {6, 7}, 201: None})
    if False
    else ln.timed_trees(
        *world({**base, 101: ("python3", 50, 1, 0), 201: ("python3", 50, 1, 0)}, {101: {6, 7}})[:2],
        DT,
        T,
        allowed=lambda p: {6, 7} if p == 101 else None,
    ),
    1,
)
# 10. timed set override: cores 14,15
check(
    "timed override",
    ln.timed_trees(
        *world({**base, 101: ("java", 50, 1, 0), 201: ("java", 50, 1, 0)}, {101: {14, 15}, 201: {14}})[:2],
        DT,
        {14, 15},
        allowed=lambda p: {14, 15} if p == 101 else ({14} if p == 201 else ALL),
    ),
    2,
)
check("parse", (len(ln.parse_cpus("6-7,9")), 0), 3)


# --- other_bench: a second benchmark outside the timed cores (coordinator's overlap audit, 2026-10-23)
def ob(procs, allowed, cpus=None, **kw):
    cur, prev, al = world(procs, allowed)
    for pid, c in (cpus or {}).items():
        cur[pid] = (cur[pid][0], cur[pid][1], c, cur[pid][3], cur[pid][4])  # the core it last ran on
    rp = set()
    n, roots = ln.timed_trees(cur, prev, DT, T, allowed=al, root_pids=rp)
    return ln.other_bench(cur, prev, DT, T, rp, **kw), n


def check_ob(name, got, want_cores, want_trees):
    (cores, roots), n = got
    ok = abs(cores - want_cores) < 0.02 and n == want_trees
    print(
        ("PASS " if ok else "FAIL ")
        + f"{name}: other_bench={cores} {roots} timed_trees={n} (want {want_cores}, {want_trees})"
    )
    if not ok:
        fails.append(name)


study = {**base, 100: ("bash", 50, 0, 0), 101: ("python3", 100, 1.0, 0)}
check_ob("timed study alone: no other bench", ob(study, {101: {6, 7}}, {101: 6}), 0.0, 1)
check_ob(
    "second study on cores 10-11",
    ob({**study, 200: ("bash", 50, 0, 0), 201: ("java", 200, 2.0, 0)}, {101: {6, 7}, 201: {10, 11}}, {101: 6, 201: 10}),
    2.0,
    1,
)
check_ob(
    "its forked child counts once under its top",
    ob(
        {**study, 200: ("bash", 50, 0, 0), 201: ("mvn", 200, 0.3, 0), 202: ("java", 201, 1.5, 0)},
        {101: {6, 7}},
        {101: 6, 201: 10, 202: 11},
    ),
    1.8,
    1,
)
check_ob(
    "session tools and daemons are not benchmark work",
    ob(
        {**study, 300: ("claude", 50, 1.0, 0), 301: ("dockerd", 1, 0.5, 0), 302: ("bash", 50, 1.0, 0)},
        {101: {6, 7}},
        {101: 6, 300: 12, 301: 12, 302: 12},
    ),
    0.0,
    1,
)
check_ob(
    "descendant of a timed root on another core (study helper) is the tree's",
    ob({**study, 103: ("python3", 100, 0.8, 0)}, {101: {6, 7}}, {101: 6, 103: 14}),
    0.0,
    1,
)
check_ob(
    "idle python elsewhere below the threshold",
    ob({**study, 200: ("python3", 50, 0.02, 0)}, {101: {6, 7}}, {101: 6, 200: 12}),
    0.0,
    1,
)
check_ob(
    "docker container on 4-5 (shim root, java inside)",
    ob(
        {**study, 300: ("containerd-shim", 1, 0, 0), 301: ("java", 300, 1.9, 0)},
        {101: {6, 7}, 301: {4, 5}},
        {101: 6, 301: 4},
    ),
    1.9,
    1,
)
# --- sibling compare lanes (humem-ops#767, 2026-12-05): load pinned inside an accepted compare lane is attributed apart, and stays in the total
LANES = {"compare1": {6, 7}, "compare2": {10, 11}}


def ob_sib(procs, allowed, cpus=None, siblings=LANES):
    cur, prev, al = world(procs, allowed)
    for pid, c in (cpus or {}).items():
        cur[pid] = (cur[pid][0], cur[pid][1], c, cur[pid][3], cur[pid][4])
    rp = set()
    ln.timed_trees(cur, prev, DT, T, allowed=al, root_pids=rp)
    sib = {}
    cores, roots = ln.other_bench(cur, prev, DT, T, rp, siblings=siblings, allowed=al, sib_out=sib)
    return cores, roots, sib


def check_sib(name, procs, allowed, cpus, want_total, want_sib):
    cores, roots, sib = ob_sib(procs, allowed, cpus)
    got = round(sum(sib.values()), 2)
    ok = abs(cores - want_total) < 0.02 and abs(got - want_sib) < 0.02
    print(
        ("PASS " if ok else "FAIL ")
        + f"{name}: other_bench={cores} sibling={got} {sorted(sib)} (want {want_total}, {want_sib})"
    )
    if not ok:
        fails.append(name)


study10 = {**study, 200: ("bash", 50, 0, 0), 201: ("python3", 200, 1.3, 0)}
check_sib(
    "the study on compare2 (pinned 10-11) is sibling load, still in the total",
    study10,
    {101: {6, 7}, 201: {10, 11}},
    {101: 6, 201: 10},
    1.3,
    1.3,
)
check_sib(
    "an unpinned benchmark is not sibling",
    {**study10, 300: ("java", 50, 1.0, 0)},
    {101: {6, 7}, 201: {10, 11}, 300: ALL},
    {101: 6, 201: 10, 300: 3},
    2.3,
    1.3,
)
check_sib(
    "a solo-lane job on 4,5,8,9 is not sibling",
    {**study10, 300: ("java", 50, 1.0, 0)},
    {101: {6, 7}, 201: {10, 11}, 300: {4, 5, 8, 9}},
    {101: 6, 201: 10, 300: 4},
    2.3,
    1.3,
)
check_sib(
    "a bulk job on 12-15 is not sibling",
    {**study10, 300: ("python3", 50, 1.0, 0)},
    {101: {6, 7}, 201: {10, 11}, 300: {12, 13, 14, 15}},
    {101: 6, 201: 10, 300: 12},
    2.3,
    1.3,
)
check_sib(
    "a process on only one core of the lane is inside it",
    {**study10, 300: ("python3", 50, 0.9, 0)},
    {101: {6, 7}, 201: {10, 11}, 300: {11}},
    {101: 6, 201: 10, 300: 11},
    2.2,
    2.2,
)
check_sib(
    "a process allowed on the lane and elsewhere is not inside it",
    {**study10, 300: ("python3", 50, 0.9, 0)},
    {101: {6, 7}, 201: {10, 11}, 300: {10, 11, 12}},
    {101: 6, 201: 10, 300: 11},
    2.2,
    1.3,
)
check_sib(
    "a process that vanished before its status was read (allowed None) is not sibling",
    {**study10, 300: ("python3", 50, 0.9, 0)},
    {101: {6, 7}, 201: {10, 11}, 300: None},
    {101: 6, 201: 10, 300: 11},
    2.2,
    1.3,
)
cores, roots, sib = ob_sib(study10, {101: {6, 7}, 201: {10, 11}}, {101: 6, 201: 10}, siblings={})
ok = sib == {} and abs(cores - 1.3) < 0.02
print(("PASS " if ok else "FAIL ") + "no lane table: no attribution, total unchanged")
if not ok:
    fails.append("no lane table")
import tempfile


def table(text):
    d = tempfile.mkdtemp(prefix="test-lanes-", dir=os.path.expanduser("~/build-scratch"))
    p = os.path.join(d, "worker.toml")
    open(p, "w").write(text)
    return p


LT = """[lanes]
%s
[lanes.solo]
class = "solo"
cpus = "4,5,8,9"
[lanes.compare1]
class = "compare"
cpus = "6,7"
[lanes.compare2]
class = "compare"
cpus = "10,11"
[lanes.bulk]
class = "bulk"
cpus = "12-15"
"""


def check_eq(name, got, want):
    ok = got == want
    print(("PASS " if ok else "FAIL ") + f"{name}: {got}")
    if not ok:
        fails.append(name)


check_eq(
    "accepted_compare_lanes = 2: both compare lanes, not solo or bulk",
    ln.sibling_lanes_of(table(LT % "accepted_compare_lanes = 2")),
    {"compare1": {6, 7}, "compare2": {10, 11}},
)
check_eq("accepted_compare_lanes = 1: none", ln.sibling_lanes_of(table(LT % "accepted_compare_lanes = 1")), {})
check_eq("no accepted_compare_lanes key (the mini): none", ln.sibling_lanes_of(table(LT % "schema = 1")), {})
check_eq("no lane table: none", ln.sibling_lanes_of(table("host = 'x'")), {})
check_eq("a file that is not TOML: none", ln.sibling_lanes_of(table("[[[")), {})
check_eq("a missing file: none", ln.sibling_lanes_of("/nonexistent/worker.toml"), {})
check_eq(
    "the live profile of this host reads without error",
    isinstance(ln.sibling_lanes_of(ln.lanes_profile_path()), dict),
    True,
)
sys.exit(1 if fails else 0)
