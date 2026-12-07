#!/usr/bin/env python3
"""e2l_run.py: the E2L (lock experiment) DRIVER: a compare lane beside no hog, hog-1, hog-6, hog-6 plus two heavy lanes, an io hog; two passes, the second reversed; resumable; one decision log. Written 2026-11-14, NEVER RUN.

  e2l_run.py run --root ~/ab-qual/e2l-ID --plan generated/e2l-plan.json --kit ~/ab-lanes --study ~/ab-lanes/studies/pilot-r6 --corun-study ~/ab-lanes/studies/pilot-corun --qual ~/ab-lanes/qual [--seed 20261114] [--dry]
  e2l_run.py status --root DIR
  e2l_run.py --selftest

WHAT IT DOES (rules: e2_score.py docstring, README section 5): for every (condition, pass) of the plan, in order: start the condition's co-runners (bwhog hog, and kit lanes in co-runner mode through e2_run.SubprocessEnv), let them settle,
run the VICTIM, a compare lane of the kit's `solo` set from the 6-round study variant on {0,2} (`lanes.sh start --lanes 1 --set solo`), wait for it to end, stop the co-runners. Then e2_score.score_lock: MOVES, TOLERATED or REPEAT per condition.
REPEAT is the ONE declared confirmatory rerun: two new passes (p3, p4, the second reversed) of that condition and c0; the final verdict is MOVES when the union of the figures that moved in both passes of p1/p2 and of p3/p4 holds at least 2 figures, else TOLERATED.
RESUME: a (condition, pass) with its ab-score.md on disk is skipped. HOLD or STOP in the root (or its parent) stops cleanly before the next run (exit 75). A victim run that does not end ALLDONE stops the driver (exit 1) with the reason.
WRITES only under --root and under the kit's runs folder (the victim lane runs). Output: lock-verdict.json and lock-verdict.md, decision.log."""
import importlib.util
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


PLAN, SCORE, E2RUN = load("e2_plan"), load("e2_score"), load("e2_run")


def run_order(lock_plan):
    return [(c, f"p{i}") for i, order in enumerate(lock_plan["passes"], 1) for c in order]


def repeat_order(conds):
    first = ["c0"] + sorted(conds)
    return [(c, "p3") for c in first] + [(c, "p4") for c in first[::-1]]


def load_runs(paths, passes):
    return {(c, p): SCORE.parse_scores(path) for (c, p), path in paths.items() if p in passes}


def final_verdicts(paths, repeated):
    """first pair p1/p2; for the conditions in `repeated` the union with the pair p3/p4"""
    first = SCORE.score_lock(load_runs(paths, ("p1", "p2")))
    out = {}
    for c, v in first.items():
        if v["verdict"] != "REPEAT":
            out[c] = {"verdict": v["verdict"], "moved": v["moved_in_all_passes"], "pairs": 1}
        elif c in repeated and all((x, p) in paths for x in ("c0", c) for p in ("p3", "p4")):
            second = SCORE.score_lock(load_runs(paths, ("p3", "p4")))[c]
            union = sorted(set(v["moved_in_all_passes"]) | set(second["moved_in_all_passes"]))
            out[c] = {"verdict": "MOVES" if len(union) >= 2 else "TOLERATED", "moved": union, "pairs": 2}
        else:
            out[c] = {"verdict": "REPEAT", "moved": v["moved_in_all_passes"], "pairs": 1}
    return out


def md(verdicts):
    lines = ["| condition | verdict | figures moved | pass pairs |", "|---|---|---|---|"]
    for c, v in sorted(verdicts.items()):
        lines.append(f"| {c} | {v['verdict']} | {', '.join(v['moved']) or '-'} | {v['pairs']} |")
    return "\n".join(lines)


def run_e2l(root, lock_plan, env):
    os.makedirs(root, exist_ok=True)
    log = E2RUN.DecisionLog(root + "/decision.log")
    spath = root + "/state.json"
    state = json.load(open(spath)) if os.path.exists(spath) else {"paths": {}, "repeated": []}

    def save():
        json.dump(state, open(spath + ".new", "w"), indent=1, sort_keys=True)
        os.replace(spath + ".new", spath)

    def do(order):
        for cond, p in order:
            key = f"{cond}:{p}"
            if key in state["paths"] and os.path.exists(state["paths"][key]):
                continue
            if env.hold_requested():
                log("HOLD", f"stopped before {key}: resumable")
                return 75
            log("RUN", f"condition {cond} pass {p} co-runners {[c['kind'] for c in lock_plan['conditions'][cond]]}")
            handles = env.start_corunners(lock_plan["conditions"][cond], cond, p)
            try:
                ok, reason, path = env.run_victim_lane(cond, p)
            finally:
                env.stop_corunners(handles)
            if not ok:
                log("FAIL", f"victim lane of {key}: {reason}")
                return 1
            state["paths"][key] = path
            save()
            log("DONE", f"{key} -> {path}")
        return 0
    log("START", f"{len(run_order(lock_plan))} runs in plan order, {len(state['paths'])} already done")
    rc = do(run_order(lock_plan))
    if rc:
        return rc
    paths = {tuple(k.split(":")): v for k, v in state["paths"].items()}
    first = SCORE.score_lock(load_runs(paths, ("p1", "p2")))
    for c, v in sorted(first.items()):
        log("VERDICT", f"pass pair p1/p2 condition {c}: {v['verdict']} (moved in both passes: {v['moved_in_all_passes']}; moved in a pass: {v['moved_in_some_pass']}; missing: {v['missing']})")
    todo = sorted(c for c, v in first.items() if v["verdict"] == "REPEAT")
    if todo and not state["repeated"]:
        state["repeated"] = todo
        save()
        log("REPEAT", f"the one declared confirmatory rerun for {todo}: passes p3 and p4 of those conditions and c0")
    if state["repeated"]:
        rc = do(repeat_order(state["repeated"]))
        if rc:
            return rc
        paths = {tuple(k.split(":")): v for k, v in state["paths"].items()}
    verdicts = final_verdicts(paths, state["repeated"])
    json.dump(verdicts, open(root + "/lock-verdict.json", "w"), indent=1, sort_keys=True)
    open(root + "/lock-verdict.md", "w").write(md(verdicts) + "\n")
    log("DONE", json.dumps({c: v["verdict"] for c, v in sorted(verdicts.items())}))
    return 0


class E2LEnv:
    """The real environment: co-runners through e2_run.SubprocessEnv (hog and kit lanes in co-runner mode), the victim as a kit lane run. Every effect goes through the wrapped env's run/sleep/now."""

    def __init__(self, se, victim_study, seed, check_state=True, poll_s=15):
        self.se, self.victim_study, self.seed, self.check_state, self.poll_s = se, victim_study, seed, check_state, poll_s

    def hold_requested(self):
        return self.se.hold_requested()

    def start_corunners(self, corun, cond, p):
        handles = self.se.start_corunners({"corun": corun}, "e2l", cond, p)
        self.se.sleep(PLAN.arm_overhead_s_of(corun) if hasattr(PLAN, "arm_overhead_s_of") else max([PLAN.LANE_WARM_S if c["kind"] == "lane" else PLAN.HOG_WARM_S for c in corun] or [0.0]))
        return handles

    def stop_corunners(self, handles):
        self.se.stop_corunners(handles)

    def run_victim_lane(self, cond, p):
        tag = f"{self.se.run_id}-{cond}-{p}"
        until = time.strftime("%Y-%m-%d %H:%M", time.localtime(self.se.now() + 3 * 3600))
        r = self.se.lanes_sh("start", "--study", self.victim_study, "--run", tag, "--seed", str(self.seed), "--until", until, "--lanes", "1", "--set", "solo", "--mem-gb", "4")
        if r.returncode != 0:
            return False, f"lanes.sh start refused: {(r.stdout + r.stderr).strip()[:300]}", None
        run_dir = f"{self.se.kit}/runs/{tag}"
        t_end = self.se.now() + 3 * 3600 + 2400
        while self.se.now() < t_end:                      # the watcher ends when every lane has exited (or the guard, kill switch or deadline stopped it)
            wp = f"{run_dir}/watch.pid"
            pid = open(wp).read().strip() if os.path.exists(wp) else ""
            if not pid or not os.path.exists(f"/proc/{pid}"):
                break
            self.se.sleep(self.poll_s)
        score = f"{run_dir}/lane1/out/ab-score.md"
        if self.check_state:
            sp = f"{run_dir}/lane1/state.json"
            st = json.load(open(sp)) if os.path.exists(sp) else {}
            if st.get("state") != "ALLDONE":
                stopped = open(run_dir + "/STOPPED").read().strip()[:200] if os.path.exists(run_dir + "/STOPPED") else ""
                return False, f"lane state {st.get('state')!r}, halt {st.get('halt')!r} {stopped}", None
        if not os.path.exists(score):
            return False, f"no {score}", None
        return True, "", score


class FakeE2LEnv:
    """Synthetic ab-score.md files: shifts[cond] = {figure index: B/A shift}."""

    def __init__(self, root, shifts=None, hold_after=None):
        self.root, self.shifts, self.hold_after, self.calls, self.events = root, shifts or {}, hold_after, [], []

    def hold_requested(self):
        return self.hold_after is not None and len(self.calls) >= self.hold_after

    def start_corunners(self, corun, cond, p):
        self.events.append(("start", cond, p))
        return [cond]

    def stop_corunners(self, handles):
        self.events.append(("stop", handles[0]))

    def run_victim_lane(self, cond, p):
        self.calls.append((cond, p))
        path = f"{self.root}/fake/{cond}-{p}/ab-score.md"
        os.makedirs(os.path.dirname(path), exist_ok=True)
        lines = ["## Verdicts", "", "| figure | role | PR | A | B | Z | B/A | pairs | A/A | verdict | note |", "|---|---|---|---|---|---|---|---|---|---|---|"]
        for i, f in enumerate(SCORE.LOCK_FIGS):
            ba = 0.9 + self.shifts.get(cond, {}).get(p, self.shifts.get(cond, {})).get(i, 0.0) if isinstance(self.shifts.get(cond, {}), dict) else 0.9
            lines.append(f"| {f} | target | x | 1 | 1 | 1 | {ba:.3f} [{ba - 0.01:.3f}, {ba + 0.01:.3f}] | 12 | 1.000 [0.990, 1.010] | SAME |  |")
        open(path, "w").write("\n".join(lines) + "\n")
        return True, "", path


def selftest():
    import shutil
    import tempfile
    tp = PLAN.lock_plan(20261114)
    td = tempfile.mkdtemp()
    try:
        assert repeat_order(["cio"]) == [("c0", "p3"), ("cio", "p3"), ("cio", "p4"), ("c0", "p4")] and len(run_order(tp)) == 10
        # 1. c1 identical, c6 moves two figures in both passes (MOVES), cio moves ONE figure (REPEAT, then the rerun confirms none: TOLERATED)
        shifts = {"c6": {0: 0.08, 1: 0.08}, "cio": {"p1": {0: 0.08}, "p2": {0: 0.08}}}
        env = FakeE2LEnv(td + "/a", shifts)
        assert run_e2l(td + "/a", tp, env) == 0
        v = json.load(open(td + "/a/lock-verdict.json"))
        assert v["c1"]["verdict"] == "TOLERATED" and v["c6"]["verdict"] == "MOVES" and v["c6l"]["verdict"] == "TOLERATED", v
        assert v["cio"]["verdict"] == "TOLERATED" and v["cio"]["pairs"] == 2 and len(env.calls) == 10 + 4, (v["cio"], len(env.calls))      # one figure in p1/p2, none in p3/p4: union of 1 figure < 2
        assert [e for e in env.events if e[0] == "start"][0][1:] == (run_order(tp)[0]) and len([e for e in env.events if e[0] == "stop"]) == len(env.calls)    # every start has its stop
        log = open(td + "/a/decision.log").read()
        assert "REPEAT the one declared confirmatory rerun for ['cio']" in log and "VERDICT pass pair p1/p2 condition c6: MOVES" in log
        # 2. two figures that moved in the first pair and one new one in the second pair: the union decides
        shifts2 = {"cio": {"p1": {0: 0.08}, "p2": {0: 0.08}, "p3": {1: 0.08}, "p4": {1: 0.08}}}
        env2 = FakeE2LEnv(td + "/b", shifts2)
        run_e2l(td + "/b", tp, env2)
        assert json.load(open(td + "/b/lock-verdict.json"))["cio"] == {"verdict": "MOVES", "moved": [SCORE.LOCK_FIGS[0], SCORE.LOCK_FIGS[1]], "pairs": 2}
        # 3. resume after a HOLD: nothing runs twice and the verdict equals the uninterrupted one
        env3 = FakeE2LEnv(td + "/c", shifts, hold_after=4)
        assert run_e2l(td + "/c", tp, env3) == 75 and len(env3.calls) == 4
        env4 = FakeE2LEnv(td + "/c", shifts)
        assert run_e2l(td + "/c", tp, env4) == 0 and len(env3.calls) + len(env4.calls) == 14
        assert json.load(open(td + "/c/lock-verdict.json")) == v
        # 4. a failing victim lane stops the driver with its reason
        class Bad(FakeE2LEnv):
            def run_victim_lane(self, cond, p):
                return False, "lane state 'HALTED', halt 'turbo is on'", None
        first_key = "%s:%s" % run_order(tp)[0]
        assert run_e2l(td + "/d", tp, Bad(td + "/d")) == 1 and f"FAIL victim lane of {first_key}: lane state 'HALTED'" in open(td + "/d/decision.log").read()
        # 5. the real environment's command order, recorded (no process is started)
        cmds = []

        class R:
            returncode = 0
            stdout = '{"lanes": {"1": [0, 2], "2": [4, 6], "3": [8, 10]}}'
            stderr = ""

        class Pp:
            def wait(self, timeout=None):
                return 0
        os.makedirs(td + "/kit/runs/e2lx-c6l-p1/lane1/out")
        open(td + "/kit/runs/e2lx-c6l-p1/lane1/out/ab-score.md", "w").write("## Verdicts\n")
        se = E2RUN.SubprocessEnv(td + "/e", td + "/kit", "/kit/studies/pilot-corun", "/qual", 20261114, "e2lx", 10, run=lambda cmd, **kw: (cmds.append(cmd), R())[1], popen=lambda cmd, **kw: (cmds.append(cmd), Pp())[1],
                                 sleep=lambda s: cmds.append(["sleep", s]), now=lambda: 1.0e9)
        os.makedirs(td + "/e/logs")
        e = E2LEnv(se, "/kit/studies/pilot-r6", 20261114, check_state=False)
        h = e.start_corunners(tp["conditions"]["c6l"], "c6l", "p1")
        ok, reason, path = e.run_victim_lane("c6l", "p1")
        e.stop_corunners(h)
        flat = [" ".join(str(x) for x in c) for c in cmds]
        i_hog = next(i for i, c in enumerate(flat) if "bwhog.py run --mode bw --procs 6 --mib 512 --cpus 12-17" in c)
        i_lane = [i for i, c in enumerate(flat) if "lanes.sh start" in c and "--corunner" in c]
        i_vic = next(i for i, c in enumerate(flat) if "lanes.sh start" in c and "--set solo --mem-gb 4" in c and "--lanes 1" in c)
        i_stop = [i for i, c in enumerate(flat) if "lanes.sh stop" in c]
        assert ok and path.endswith("/runs/e2lx-c6l-p1/lane1/out/ab-score.md"), (ok, reason, flat)
        assert len(i_lane) == 2 and i_hog < i_vic and max(i_lane) < i_vic < min(i_stop) and len(i_stop) == 2 and any(c.startswith("sleep") for c in flat[: i_vic]), flat
        assert "--only 2 --lane-map 2=2 --corunner" in flat[i_lane[0]] and "--only 3 --lane-map 3=3 --corunner" in flat[i_lane[1]], (flat[i_lane[0]], flat[i_lane[1]])
    finally:
        shutil.rmtree(td, ignore_errors=True)
    print("e2l_run selftest ok")


def main(argv):
    if argv[:1] == ["--selftest"]:
        selftest()
        return 0

    def opt(name, default=None):
        return argv[argv.index(name) + 1] if name in argv else default
    if argv[:1] == ["status"]:
        root = opt("--root")
        print(open(root + "/state.json").read() if os.path.exists(root + "/state.json") else "no state")
        print("\n".join(open(root + "/decision.log").read().splitlines()[-12:]) if os.path.exists(root + "/decision.log") else "no decision log")
        return 0
    if argv[:1] == ["run"]:
        root = os.path.expanduser(opt("--root"))
        os.makedirs(root, exist_ok=True)
        tp = json.load(open(opt("--plan")))
        if "--dry" in argv:
            env = FakeE2LEnv(root, {})
        else:
            se = E2RUN.SubprocessEnv(root, os.path.expanduser(opt("--kit")), os.path.expanduser(opt("--corun-study")), os.path.expanduser(opt("--qual", HERE)), opt("--seed", "20261114"),
                                     os.path.basename(root.rstrip("/")), 10)
            env = E2LEnv(se, os.path.expanduser(opt("--study")), opt("--seed", "20261114"))
        return run_e2l(root, tp, env)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
