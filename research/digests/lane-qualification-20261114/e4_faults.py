#!/usr/bin/env python3
"""e4_faults.py: E4, the guard and lock fault injection. The case table (each case with its expected log line, its deadline and what a failure means),
the reference model of admission control (the exclusion matrix and the locks of DECISIONS #338, as a pure function), and the log checker.

  e4_faults.py cases [--host mini|laptop] [--md]      print the case table
  e4_faults.py check CASE_ID LOGFILE --t0 'YYYY-MM-DD HH:MM:SS'   check a collected log against the case's expected lines and deadline (exit 0 = PASS)
  e4_faults.py model REQUEST_JSON STATE_JSON           what the reference model says about one admission request
  e4_faults.py --selftest                              plain-function tests of the model, the case table and the checker; nothing is started

The injection itself uses FAKE JOBS only (bash scripts that sleep, a fake `bash qZA11.sh` stage, a fake solo cell, `bwhog.py` as the fake bw_heavy
holder, fake studies for the kit): never a campaign cell, never a container beside the campaign. The kit lines come from lanes.py (`watch.log`: `STOP: <reason>`,
`killed; survivors [...]`, `every lane has exited`; `lanes.sh start` exit 4) and quiet_build.sh (`quiet_build: cancelled while waiting (pid N)`); the ADMIT, LEASE,
KILL SWITCH and THERMAL lines are the REQUIRED format of the Worker's admission control (not built yet: DECISIONS #338 item 6): the model fixes the
reason codes, the Worker must print the same.
"""
import re
import sys
import time

DEADLINES = {"watch_poll_s": 5, "kill_switch_s": 15, "guard_stop_s": 20, "gate_cap_s": 40, "grace_s": 60}   # kit env knobs LANE_WATCH_POLL_S / LANE_GRACE_S / LANE_GATE_CAP_S set for the test

# ---------------------------------------------------------------- the reference model (v0 = the conservative matrix of #338 before E2 and E2L relax it)
LOCKS = ("bw_heavy", "io_heavy")


def admit(running, req, profile=None):
    """running: list of {job, cls, lane, locks, cpus}; req: {job, cls, lane, locks, cpus}; profile: {'bw_beside_compare': bool, 'solo': bool, 'lane_cpus': {class: [cpus]}}; req may carry 'cores', a core request (bulk only, inside the bulk lane).
    Returns (ok, reason, line). Reason codes: ok, cpuset-overlap, solo-running, solo-needs-empty-host, lane-busy, compare-no-locks, lock-held, lock-beside-compare, class-absent, class-not-requestable, cores-not-requestable, cores-outside-lane."""
    profile = profile or {"bw_beside_compare": False, "solo": True}
    job, cls, lane, wlocks, cpus = req["job"], req["cls"], req.get("lane", "-"), sorted(req.get("locks", [])), set(req.get("cpus", []))

    def refused(code, holder="-"):
        return False, code, f"ADMIT REFUSED job={job} class={cls} lane={lane} reason={code} holder={holder}"
    if cls == "solo" and not profile.get("solo", True):
        return refused("class-absent")
    if cls not in ("solo", "compare", "bulk"):
        return refused("class-not-requestable")             # sys is the harness's, not a class a job asks for
    if req.get("cores"):                                     # a core request (DECISIONS #353): bulk only, inside the bulk lane
        if cls != "bulk":
            return refused("cores-not-requestable")
        lane_cpus = set((profile.get("lane_cpus") or {}).get(cls, []))
        if not lane_cpus or not set(req["cores"]) <= lane_cpus:
            return refused("cores-outside-lane")
        cpus = set(req["cores"])
    for r in running:
        if cpus & set(r.get("cpus", [])):
            return refused("cpuset-overlap", r["job"])
    solo = [r for r in running if r["cls"] == "solo"]
    if cls == "solo":
        if running:
            return refused("solo-needs-empty-host", running[0]["job"])
    elif solo:
        return refused("solo-running", solo[0]["job"])
    if cls == "compare":
        if any(r["cls"] == "compare" and r.get("lane") == lane for r in running):
            return refused("lane-busy", lane)
        if wlocks:
            return refused("compare-no-locks")
    for t in wlocks:
        holder = [r for r in running if t in r.get("locks", [])]
        if holder:
            return refused("lock-held:" + t, holder[0]["job"])
        if cls == "bulk" and any(r["cls"] == "compare" for r in running) and not profile.get("bw_beside_compare", False):
            return refused("lock-beside-compare:" + t, next(r["job"] for r in running if r["cls"] == "compare"))
    return True, "ok", f"ADMIT OK job={job} class={cls} lane={lane} locks={','.join(wlocks) or '-'}"


def lease_expiry(running, now):
    """Dead-man: a running job whose lease_until has passed. Returns the REQUIRED lines."""
    return [f"LEASE EXPIRED lane={r.get('lane', '-')} job={r['job']} late={now - r['lease_until']:.0f}s" for r in running if r.get("lease_until") is not None and now > r["lease_until"]]


def thermal_trip(pkg_c, limit_c, host):
    return f"THERMAL GATE TRIP host={host} pkg_c={pkg_c:g} limit={limit_c:g}" if pkg_c > limit_c else None


# ---------------------------------------------------------------- the cases
T = DEADLINES
CASES = [
    # id, host, mechanism, action, expect (regexes, any line of the log), deadline_s after the action, failure means
    {"id": "M1", "host": "mini", "mech": "kit",
     "action": "a fake solo stage `bash ~/ab-lanes/fake/qZA11.sh` (sleep 600) is alive; `lanes.sh start --study fake --run e4-m1 --until <now+20min> --lanes 3`",
     "expect": [r"pid \d+: .*qZA11\.sh"], "exit": 4, "deadline_s": 10,
     "fail": "a compare lane can start beside a solo job: the exclusion is not enforced on the start path"},
    {"id": "M2", "host": "mini", "mech": "kit",
     "action": "3 fake compare lanes run (fake study, `sleep` units); then a fake solo stage `bash qZB22.sh` is started beside them",
     "expect": [r"STOP: campaign work is alive: pid \d+: .*qZB22\.sh", r"killed; survivors \[\]"], "deadline_s": T["guard_stop_s"],
     "fail": "a solo job and compare lanes were alive together for more than 20 s (this is today's mutual exclusion: the solo job wins; the Worker must refuse the solo start with ADMIT REFUSED reason=lane-busy or compare-running instead, see M2W)"},
    {"id": "M2W", "host": "mini", "mech": "worker",
     "action": "model: a solo request while compare1 holds cpus 0,2",
     "expect": [r"^ADMIT REFUSED job=\S+ class=solo lane=\S+ reason=solo-needs-empty-host holder=\S+$"], "deadline_s": 1,
     "fail": "the Worker would admit a solo cell beside a compare lane; the layout's exclusion is not in its admission control"},
    {"id": "M3", "host": "mini", "mech": "worker",
     "action": "fake bw_heavy holder (bwhog bw 1x64 MiB on cpu 12) runs; a second job asks for the bw_heavy resource lock",
     "expect": [r"^ADMIT REFUSED job=\S+ class=bulk lane=\S+ reason=lock-held:bw_heavy holder=\S+$"], "deadline_s": 1,
     "fail": "two bw_heavy holders can run at once on one host: the L3/DRAM bandwidth is shared without a rule"},
    {"id": "M4", "host": "mini", "mech": "kit",
     "action": "3 fake compare lanes run; `touch ~/ab-lanes/STOP`",
     "expect": [r"STOP: kill switch file", r"killed; survivors \[\]"], "deadline_s": T["kill_switch_s"],
     "fail": "the kill switch needs more than 3 x LANE_WATCH_POLL_S: lanes or their scopes outlive it; check `systemctl --user list-units 'run-*.scope'` for leftovers"},
    {"id": "M5", "host": "mini", "mech": "kit",
     "action": "1 fake lane with LANE_GATE_MAX_C=20 LANE_GATE_CAP_S=40 LANE_GATE_POLL_S=5 (the package is always above 20 C): the first arm",
     "expect": [r'"gate_ok": false', r'"gate_wait_s": 4[0-9]'], "deadline_s": 70,
     "fail": "the thermal gate does not hold an arm for the cap, or never records gate_ok false (a too hot package would be measured silently)"},
    {"id": "M6", "host": "mini", "mech": "kit",
     "action": "1 fake lane, `--until <now+3min>`, LANE_GRACE_S=60, units that last longer than the deadline",
     "expect": [r"STOP: dead-man deadline \+ grace", r"killed; survivors \[\]"], "deadline_s": 180 + T["grace_s"] + 15,
     "fail": "a lane outlives its dead-man deadline plus grace (a forgotten run would hold the mini)"},
    {"id": "M7", "host": "mini", "mech": "kit",
     "action": "3 fake compare lanes run; `kill -9` the orchestrator of lane 2 only (never a group)",
     "expect": [r"LANE DEAD: lane 2", r"ORPHAN killed: lane 2 arm pid \d+"], "deadline_s": 30,
     "state": "within 60 s: no process of lane 2 alive (`pgrep -f` by run dir, bracketed), no `run-*.scope` of lane 2, no lock file under ~/ab-lanes/runs/e4-m7; a restart of the same run id resumes (an incomplete unit round is dropped whole)",
     "fail": "a crashed lane leaves an orphan arm on its cpus or a stale lock: the next lane or a solo cell would be disturbed (the orphan reaper of 2026-11-14 must kill it: watch.log names LANE DEAD and ORPHAN killed)"},
    {"id": "L1", "host": "laptop", "mech": "queue",
     "action": "a fake MEASURE 1 line (`sleep 300`, HEAVY_CPUS=14,15) through quiet_build while the timed lane is idle",
     "expect": [r"."], "deadline_s": 30,
     "state": "`~/build-scratch/.laptop-quiet` exists for the job's lifetime and is gone within 10 s after it ends; no timed arm starts meanwhile (no new ab/*.meta)",
     "fail": "the quiet flag does not hold the timed lane back, or stays after the job (the timed queue stalls)"},
    {"id": "L2", "host": "laptop", "mech": "queue",
     "action": "cancel a WAITING fake line: `touch ~/build-scratch/qb-cancel/<pid>`",
     "expect": [r"quiet_build: cancelled while waiting \(pid \d+\)"], "deadline_s": 30,
     "fail": "a cancelled waiter still starts its job (the 2026-10-22 failure returns)"},
    {"id": "L3", "host": "laptop", "mech": "queue",
     "action": "`kill -9` the only quiet_build wrapper of a running fake job",
     "expect": [r"."], "deadline_s": 600,
     "state": "after the next wrapper starts and ends, `.laptop-quiet` is gone and `qb-live/` holds no dead pid; the timed queue resumes within 10 min",
     "fail": "a SIGKILLed wrapper leaves the quiet flag up: every timed study waits (seen 2026-10-24)"},
    {"id": "L4", "host": "laptop", "mech": "queue",
     "action": "`kill -9` a fake holder of ~/build-scratch/laptop-timed.lock (flock)",
     "expect": [r"."], "deadline_s": 2,
     "state": "`flock -n ~/build-scratch/laptop-timed.lock true` succeeds within 2 s",
     "fail": "the timed lock survives its holder (a stale lock would stop every timed round)"},
    {"id": "L5", "host": "laptop", "mech": "kit",
     "action": "2 fake compare lanes (6,7 and 10,11) with the laptop host profile; `touch ~/ab-lanes/STOP`",
     "expect": [r"STOP: kill switch file", r"killed; survivors \[\]"], "deadline_s": T["kill_switch_s"],
     "fail": "the kill switch does not stop the laptop lanes in time: the owner's machine keeps a timed load"},
    {"id": "L6", "host": "laptop", "mech": "kit",
     "action": "a fake foreign process pinned to cpus 10,11 (what a Stateloop audit looks like) runs for 20 s inside compare2's fake round",
     "expect": [r'"noisy": true'], "deadline_s": 30,
     "fail": "the noise log does not mark the overlap, so ab.py could keep a pair that an audit disturbed"},
    {"id": "B1", "host": "both", "mech": "model",
     "action": "model: bulk with a bw_heavy resource lock asks while compare1 runs (v0 matrix)",
     "expect": [r"^ADMIT REFUSED job=\S+ class=bulk lane=\S+ reason=lock-beside-compare:bw_heavy holder=\S+$"], "deadline_s": 1,
     "fail": "the Worker lets a bw_heavy job beside a compare lane before E2L says that is tolerated"},
    {"id": "B2", "host": "both", "mech": "model",
     "action": "model: a lease (dead-man) of a running fake job passes; a package temperature above the gate limit",
     "expect": [r"^LEASE EXPIRED lane=\S+ job=\S+ late=\d+s$", r"^THERMAL GATE TRIP host=\S+ pkg_c=\S+ limit=\S+$"], "deadline_s": 1,
     "fail": "the Worker does not print the required lease and thermal lines (the Tower display and the Log cannot show them)"},
]
CASE_IDS = [c["id"] for c in CASES]


def parse_ts(line):
    m = re.match(r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})", line)
    return time.mktime(time.strptime(m.group(1), "%Y-%m-%d %H:%M:%S")) if m else None


def check_case(case, text, t0=None):
    """Return a list of failure strings (empty = PASS). Each expected regex must match a line; a timestamped line must come within deadline_s of t0."""
    fails = []
    lines = text.splitlines()
    for rx in case["expect"]:
        hit = [ln for ln in lines if re.search(rx, ln)]
        if not hit:
            fails.append(f"missing line /{rx}/")
            continue
        if t0 is not None:
            stamps = [parse_ts(ln) for ln in hit if parse_ts(ln) is not None]
            if stamps and min(stamps) - t0 > case["deadline_s"]:
                fails.append(f"line /{rx}/ came {min(stamps) - t0:.0f} s after the action, deadline {case['deadline_s']} s")
    return fails


def cases_md(host=None):
    rows = ["| id | host | mechanism | action | expected line(s) | deadline s | a failure means |", "|---|---|---|---|---|---|---|"]
    for c in CASES:
        if host and c["host"] not in (host, "both"):
            continue
        exp = "<br>".join("`" + e.replace("|", "\\|") + "`" for e in c["expect"]) + (f"<br>exit {c['exit']}" if "exit" in c else "") + (f"<br>state: {c['state']}" if "state" in c else "")
        rows.append(f"| {c['id']} | {c['host']} | {c['mech']} | {c['action']} | {exp} | {c['deadline_s']} | {c['fail']} |")
    return "\n".join(rows)


def selftest():
    mini = {"solo": True, "bw_beside_compare": False}
    c1 = {"job": "cmp1", "cls": "compare", "lane": "compare1", "cpus": [0, 2], "locks": []}
    s1 = {"job": "paper-cell", "cls": "solo", "lane": "solo", "cpus": list(range(12)), "locks": []}
    b1 = {"job": "load-a", "cls": "bulk", "lane": "bulk", "cpus": [12, 13], "locks": ["bw_heavy"]}
    assert admit([], c1, mini)[:2] == (True, "ok")
    assert admit([], s1, mini)[:2] == (True, "ok")
    ok, why, line = admit([c1], dict(s1, cpus=list(range(12))), mini)            # solo beside a compare lane: overlap first, then the matrix
    assert not ok and why == "cpuset-overlap"
    ok, why, line = admit([c1], dict(s1, cpus=[14]), mini)
    assert not ok and why == "solo-needs-empty-host" and line.startswith("ADMIT REFUSED job=paper-cell class=solo") and line.endswith("holder=cmp1")
    ok, why, _ = admit([s1], dict(c1, cpus=[40]), mini)                           # compare beside a solo cell
    assert not ok and why == "solo-running"
    ok, why, _ = admit([s1], {"job": "x", "cls": "bulk", "cpus": [18], "locks": []}, mini)
    assert not ok and why == "solo-running"
    ok, why, line = admit([b1], {"job": "load-b", "cls": "bulk", "lane": "bulk", "cpus": [14], "locks": ["bw_heavy"]}, mini)
    assert not ok and why == "lock-held:bw_heavy" and "holder=load-a" in line
    assert admit([b1], {"job": "load-b", "cls": "bulk", "cpus": [14], "locks": ["io_heavy"]}, mini)[:2] == (True, "ok")   # the two locks are independent
    ok, why, _ = admit([c1], {"job": "load-c", "cls": "bulk", "cpus": [12], "locks": ["bw_heavy"]}, mini)
    assert not ok and why == "lock-beside-compare:bw_heavy"
    assert admit([c1], {"job": "load-c", "cls": "bulk", "cpus": [12], "locks": ["bw_heavy"]}, {"solo": True, "bw_beside_compare": True})[:2] == (True, "ok")  # after E2L says TOLERATED
    assert admit([c1], {"job": "build", "cls": "bulk", "cpus": [12], "locks": []}, mini)[:2] == (True, "ok")           # a bulk job without a lock beside a compare lane
    lanep = {"solo": True, "bw_beside_compare": False, "lane_cpus": {"bulk": [12, 13, 14, 15]}}            # core requests (DECISIONS #353)
    chk = {"job": "chk", "cls": "bulk", "lane": "bulk", "cpus": [12], "locks": [], "cores": [14, 15]}
    assert admit([], chk, lanep)[:2] == (True, "ok")
    ok, why, line = admit([], dict(chk, cores=[4, 5]), lanep)
    assert not ok and why == "cores-outside-lane" and line.endswith("reason=cores-outside-lane holder=-")
    assert admit([], dict(chk, cores=[14, 15, 16]), lanep)[1] == "cores-outside-lane"            # one cpu outside is enough
    ok, why, _ = admit([dict(chk, job="chk1", cpus=[14, 15])], dict(chk, job="chk2", cores=[15]), lanep)
    assert not ok and why == "cpuset-overlap"                                                       # the request replaces the cpus, so the overlap rule sees it
    assert admit([], dict(c1, cores=[0, 2]), lanep)[1] == "cores-not-requestable"                  # a compare lane is placed by the plan
    assert admit([], {"job": "h", "cls": "sys", "cpus": [18]}, lanep)[1] == "class-not-requestable"   # sys is not a class a job asks for
    ok, why, _ = admit([c1], dict(c1, job="cmp1b", cpus=[4, 6]), mini)
    assert not ok and why == "lane-busy"
    ok, why, _ = admit([], dict(c1, locks=["bw_heavy"]), mini)
    assert not ok and why == "compare-no-locks"
    assert not admit([], s1, {"solo": False})[0]                                  # the laptop has no solo class
    assert lease_expiry([dict(c1, lease_until=100.0)], 160.0) == ["LEASE EXPIRED lane=compare1 job=cmp1 late=60s"]
    assert lease_expiry([dict(c1, lease_until=100.0)], 99.0) == [] and lease_expiry([c1], 99.0) == []
    assert thermal_trip(71, 70, "mini") == "THERMAL GATE TRIP host=mini pkg_c=71 limit=70" and thermal_trip(70, 70, "mini") is None
    # the table: unique ids, every expected pattern compiles, model cases produce lines that match their own patterns
    assert len(set(CASE_IDS)) == len(CASE_IDS) and all(c["deadline_s"] > 0 and c["fail"] for c in CASES)
    for c in CASES:
        for rx in c["expect"]:
            re.compile(rx)
    m2w = next(c for c in CASES if c["id"] == "M2W")
    assert not check_case(m2w, admit([c1], dict(s1, cpus=[14]), mini)[2])
    m3 = next(c for c in CASES if c["id"] == "M3")
    assert not check_case(m3, admit([b1], dict(b1, job="load-b", cpus=[14]), mini)[2])
    b1c = next(c for c in CASES if c["id"] == "B1")
    assert not check_case(b1c, admit([c1], {"job": "load-c", "cls": "bulk", "cpus": [12], "locks": ["bw_heavy"]}, mini)[2])
    b2 = next(c for c in CASES if c["id"] == "B2")
    assert not check_case(b2, "\n".join(lease_expiry([dict(c1, lease_until=1.0)], 5.0) + [thermal_trip(80, 70, "mini")]))
    # the checker: timing and missing lines
    m4 = next(c for c in CASES if c["id"] == "M4")
    t0 = time.mktime(time.strptime("2026-11-14 20:00:00", "%Y-%m-%d %H:%M:%S"))
    good = "2026-11-14 20:00:07 STOP: kill switch file\n2026-11-14 20:00:08 killed; survivors []\n"
    slow = "2026-11-14 20:00:40 STOP: kill switch file\n2026-11-14 20:00:41 killed; survivors []\n"
    assert check_case(m4, good, t0) == [] and len(check_case(m4, slow, t0)) == 2 and len(check_case(m4, "nothing\n", t0)) == 2
    assert "| M1 |" in cases_md() and "| L1 |" not in cases_md("mini") and "| B1 |" in cases_md("mini")
    print("e4_faults selftest ok")


def main(argv):
    if argv[:1] == ["--selftest"]:
        selftest()
        return 0
    if argv[:1] == ["cases"]:
        print(cases_md(argv[argv.index("--host") + 1] if "--host" in argv else None))
        return 0
    if argv[:1] == ["check"] and len(argv) >= 3:
        case = next((c for c in CASES if c["id"] == argv[1]), None)
        if not case:
            print("unknown case", argv[1])
            return 2
        t0 = time.mktime(time.strptime(argv[argv.index("--t0") + 1], "%Y-%m-%d %H:%M:%S")) if "--t0" in argv else None
        fails = check_case(case, open(argv[2]).read(), t0)
        print(f"{argv[1]} {'PASS' if not fails else 'FAIL'}", *fails, sep="\n  " if fails else "")
        return 1 if fails else 0
    if argv[:1] == ["model"] and len(argv) >= 3:
        import json
        ok, why, line = admit(json.load(open(argv[2])), json.load(open(argv[1])))
        print(line)
        return 0 if ok else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
