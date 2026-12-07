#!/usr/bin/env python3
"""e2_run.py: the E2 ORCHESTRATOR (solo versus beside calibration of three cell classes), rung by rung, resumable, one decision log. Written 2026-11-14, NEVER RUN.

  e2_run.py run --root ~/ab-qual/e2-ID --plan generated/e2-plan.json --ranges e2/ranges.json --cells e2_cells.json --kit ~/ab-lanes --study ~/ab-lanes/studies/pilot-corun \
                [--qual DIR_OF_bwhog.py] [--seed 20261114] [--ladder 3,5,10] [--classes cpu_short,mid,memory_heavy] [--dry]
  e2_run.py status --root DIR           the rung progress and the tail of decision.log
  e2_run.py --selftest                  fake environment: the rung logic, ABBA order, resume, HOLD, the command sequence of every arm kind (nothing is started)

WHAT IT DOES (pre-registered rules: README.md here, section 4; scoring: e2_score.py; arms and block order: e2_plan.py; cell launch: cell_recipe.py):
  rung n in the ladder (3, 5, 10 blocks); inside a rung, class by class (cpu_short, mid, memory_heavy: all classes reach 3 blocks before any goes to 5); inside a class, block by block;
  inside a block, the ACTIVE arms in the plan's seeded order (odd blocks as drawn, even blocks reversed: ABBA). One run = start the arm's co-runners (kit lanes in co-runner mode, or the bwhog hog),
  wait for them to settle, open the guard's calibration mode for this one victim, ask solo-admit (the symmetric refusal), launch the cell from its live stage's own recipe, release, stop the co-runners,
  append one row to results.csv. After the rung of a class the pre-registered scorer runs: an arm that is ACCEPTED, REJECTED, INVALID or (at the last rung) NOT-ACCEPTED is DECIDED and stops running;
  the references of a shape keep running while one of its beside arms is undecided. The experiment ends when every beside arm of every class is decided (an ACCEPT needs 10 blocks by the rule,
  so only REJECT and INVALID can end an arm early). INVALID (A/A not clean) is not rerun here: the declared one rerun is a new --root with a new run id.
  RESUME: a run is skipped when its row is in results.csv. HOLD: a file HOLD in the root or in its parent folder stops the experiment cleanly before the next run (exit 75), so a higher
  priority job (the post4 paper reruns, DECISIONS #341 D8) can take the host between runs; delete the file and run again to continue. STOP does the same.
  WRITES only under --root (results.csv, state.json, decision.log, logs/, hog logs, the rows files of the cell go under the cell's own results folder as named by the recipe).
REMOVE WHEN: E2 is recorded and the lane qualification is complete."""
import csv
import importlib.util
import json
import os
import random
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PLAN, SCORE, RECIPE = load("e2_plan"), load("e2_score"), load("cell_recipe")
FIXED = ["e2_class", "e2_arm", "e2_block", "run_id", "rc", "oom_killed"]
DECIDED = {"ACCEPTED", "REJECTED", "INVALID", "NOT-ACCEPTED"}


def stamp():
    return time.strftime("%Y-%m-%d %H:%M:%S")


class DecisionLog:
    def __init__(self, path):
        self.path = path

    def __call__(self, kind, text):
        with open(self.path, "a") as fh:
            fh.write(f"{stamp()} {kind} {text}\n")


def figure_columns(ranges):
    cols = []
    for c in ranges["classes"].values():
        for f in c["figures"]:
            if f not in cols:
                cols.append(f)
    return cols


def read_rows(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def append_row(path, fields, row):
    new = not os.path.exists(path)
    with open(path, "a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        if new:
            w.writeheader()
        w.writerow(row)


def active_arms(arms, undecided):
    """undecided: set of beside arms still running. A shape keeps its reference and its A/A arm while one of its beside arms is undecided; the other shape's references stay only for the shape check."""
    out = set(undecided)
    for a in arms.values():
        if a["role"] == "beside" and any(u for u in undecided if arms[u]["shape"] == a["shape"]):
            out |= {n for n, d in arms.items() if d["shape"] == a["shape"] and d["role"] in ("ref", "aa")}
    return out


def run_experiment(root, plan, ranges, cells, env, ladder=(3, 5, 10), classes=None, arms=None, resamples=10000, max_fail_streak=3):
    """Returns 0 when every beside arm of every class is decided, 75 when stopped by HOLD or STOP (resumable)."""
    arms = arms or PLAN.ARMS
    classes = classes or [c for c in PLAN.CLASS_ORDER if c in ranges["classes"]]
    os.makedirs(root + "/logs", exist_ok=True)
    log = DecisionLog(root + "/decision.log")
    fields = FIXED + figure_columns(ranges) + sorted({k for c in ranges["classes"].values() for k in c.get("censored_columns", [])})
    results = root + "/results.csv"
    spath = root + "/state.json"
    state = json.load(open(spath)) if os.path.exists(spath) else {"decided": {c: {} for c in classes}, "rung_done": {c: 0 for c in classes}}
    beside = [a for a, d in arms.items() if d["role"] == "beside"]
    streak = 0
    log("START", f"classes {classes} ladder {list(ladder)} arms {sorted(arms)} (resumable; {len(read_rows(results))} rows already)")
    for n in ladder:
        for cls in classes:
            undecided = {a for a in beside if a not in state["decided"][cls]}
            if not undecided:
                continue
            act = active_arms(arms, undecided)
            for block in range(1, n + 1):
                have = {(r["e2_class"], r["e2_arm"], int(r["e2_block"])) for r in read_rows(results)}
                for arm in [a for a in plan["classes"][cls][block - 1]["order"] if a in act]:
                    if (cls, arm, block) in have:
                        continue
                    if env.hold_requested():
                        log("HOLD", f"stopped before class {cls} block {block} arm {arm}: resumable (rung {n})")
                        return 75
                    log("RUN", f"class {cls} rung {n} block {block} arm {arm} {arms[arm]['shape']} corun {[c['kind'] for c in arms[arm]['corun']]}")
                    row = env.run_arm(cls, arm, block, cells[cls], arms[arm])
                    row.update({"e2_class": cls, "e2_arm": arm, "e2_block": block})
                    append_row(results, fields, row)
                    log("ROW", f"class {cls} block {block} arm {arm} rc {row.get('rc')} run_id {row.get('run_id')}")
                    streak = streak + 1 if str(row.get("rc")) not in ("0", "0.0") else 0
                    if streak >= max_fail_streak:
                        log("ABORT", f"{streak} runs in a row failed (rc != 0): the recipe or the host is broken; stopping before more hours are spent")
                        return 2
            res = SCORE.score_cells([r for r in read_rows(results)], ranges, arms, resamples).get(cls, {})
            for a in beside:
                if a in state["decided"][cls] or a not in res:
                    continue
                v = res[a]["verdict"]
                log("VERDICT", f"class {cls} rung {n} arm {a}: {v} ({res[a]['blocks']} blocks; REJECT figures {[f for f, o in res[a]['outcomes'].items() if o == 'REJECT']})")
                if v in DECIDED or (n == ladder[-1]):
                    state["decided"][cls][a] = v if v in DECIDED else "NOT-ACCEPTED"
                    log("DECIDED", f"class {cls} arm {a}: {state['decided'][cls][a]} at rung {n}")
            state["rung_done"][cls] = n
            json.dump(state, open(spath + ".new", "w"), indent=1, sort_keys=True)
            os.replace(spath + ".new", spath)
            if env.hold_requested():
                log("HOLD", f"stopped after rung {n} of class {cls}: resumable")
                return 75
        if all(a in state["decided"][c] for c in classes for a in beside):
            break
    log("DONE", json.dumps(state["decided"], sort_keys=True))
    return 0


# ---------------------------------------------------------------- environments
class Env:
    def hold_requested(self):
        raise NotImplementedError

    def run_arm(self, cls, arm, block, cell, spec):
        raise NotImplementedError


class SubprocessEnv(Env):
    """The real thing: every external effect goes through self.run / self.popen / self.sleep, so a test can record the command sequence without starting anything."""

    def __init__(self, root, kit, study, qual, seed, run_id, ladder_max, run=None, popen=None, sleep=None, now=None, lane_of=None, stage_text=None, temp_c=None):
        self.root, self.kit, self.study, self.qual, self.seed, self.run_id, self.ladder_max = root, kit, study, qual, seed, run_id, ladder_max
        self.run = run or (lambda cmd, **kw: subprocess.run(cmd, capture_output=True, text=True, **kw))
        self.popen = popen or subprocess.Popen
        self.sleep = sleep or time.sleep
        self.now = now or time.time
        self.stage_text = stage_text or (lambda path: open(os.path.expanduser(path)).read())
        self.lane_of = lane_of or self.topology_lane_of
        self.temp_c = temp_c or self.pkg_temp
        self.log = DecisionLog(root + "/decision.log")

    def topology_lane_of(self, cpus):
        top = json.loads(self.run([sys.executable, "-I", f"{self.kit}/lanes.py", "topology"]).stdout)
        want = sorted(int(x) for x in cpus.split(","))
        for k, c in top["lanes"].items():
            if sorted(c) == want:
                return int(k)
        raise RuntimeError(f"no compare lane on cpus {cpus}: {top['lanes']}")

    def pkg_temp(self):
        for name in sorted(os.listdir("/sys/class/hwmon")):
            d = f"/sys/class/hwmon/{name}"
            try:
                if open(d + "/name").read().strip() == "coretemp":
                    return int(open(d + "/temp1_input").read()) / 1000.0
            except OSError:
                continue
        return None

    def hold_requested(self):
        return any(os.path.exists(p) for p in (self.root + "/HOLD", os.path.dirname(self.root.rstrip("/")) + "/HOLD", self.root + "/STOP"))

    def lanes_sh(self, *args):
        return self.run(["bash", f"{self.kit}/lanes.sh", *args])

    def start_corunners(self, spec, cls, arm, block):
        handles = []
        until = time.strftime("%Y-%m-%d %H:%M", time.localtime(self.now() + 3 * 3600))
        for i, c in enumerate(spec["corun"]):
            tag = f"{self.run_id}-{cls}-{arm}-b{block}-{i}"
            if c["kind"] == "hog":
                stop = f"{self.root}/logs/{tag}.stop"
                cmd = [sys.executable, "-I", f"{self.qual}/bwhog.py", "run", "--mode", c["mode"], "--procs", str(c["procs"]), "--mib", str(c["mib"]), "--cpus", c["cpus"],
                       "--log", f"{self.root}/logs/{tag}.jsonl", "--stop", stop, "--secs", "14400"] + (["--dir", f"{self.kit}/tmp"] if c["mode"] == "io" else [])
                handles.append(("hog", self.popen(cmd), stop))
            else:
                lane = self.lane_of(c["cpus"])
                r = self.lanes_sh("start", "--study", self.study, "--run", tag, "--seed", str(self.seed), "--until", until, "--lanes", "3", "--set", c["set"], "--only", str(lane),
                                  "--lane-map", f"{lane}={c['lane']}", "--corunner", "--calibration", f"{self.run_id}-{cls}-{arm}-b{block}", "--mem-gb", "4")
                if r.returncode != 0:
                    self.log("REFUSED", f"co-runner lane {tag} did not start: {(r.stdout + r.stderr).strip()[:300]}")
                    raise RuntimeError(f"co-runner {tag} refused")
                handles.append(("lane", tag, None))
        return handles

    def stop_corunners(self, handles):
        for kind, h, stop in handles:
            if kind == "hog":
                open(stop, "w").close()
                try:
                    h.wait(timeout=30)
                except Exception:
                    h.terminate()
            else:
                self.lanes_sh("stop", h)

    def temp_gate(self, env):
        t0, ok, tc = self.now(), False, None
        while True:
            tc = self.temp_c()
            if tc is None or tc <= 70.0:
                ok = tc is not None
                break
            if self.now() - t0 >= 900:
                break
            self.sleep(10)
        env.update({"BENCH_PRECELL_GATE_TEMP_C": "" if tc is None else f"{tc:.1f}", "BENCH_PRECELL_GATE_WAIT_S": str(int(self.now() - t0)), "BENCH_PRECELL_GATE_OK": str(ok).lower(),
                    "BENCH_PRECELL_GATE_MAX_C": "70"})

    def run_victim(self, cls, arm, block, cell, spec):
        text = self.stage_text(cell["stage"])
        cpus = PLAN.SHAPES[spec["shape"]]
        rf = f"e2_{self.run_id}_{arm}.jsonl"
        cmd = RECIPE.cell_command(text, cell["lane"], cell["scale"], cell["backend"], cell["workload"], cell.get("durability", ""), rep=block, reps=self.ladder_max, results_file=rf,
                                  cpuset=cpus, home=os.path.expanduser("~"))
        cal = f"{self.run_id}-{cls}-{arm}-b{block}"
        job = f"e2-{cal}"
        env = dict(os.environ, **cmd["env"])
        self.temp_gate(env)
        me = str(os.getpid())
        self.lanes_sh("calibration", "open", "--run", cal, "--pid", me, "--ttl", str(cmd["cap_s"] + 900), "--regex", r"runner\.py", "--container", cmd["container"])
        adm = self.lanes_sh("solo-admit", job, "--pid", me, "--ttl", str(cmd["cap_s"] + 900), "--calibration", cal)
        if adm.returncode != 0:
            self.log("REFUSED", (adm.stdout + adm.stderr).strip()[:300])
            self.lanes_sh("calibration", "close")
            return {"rc": 97, "oom_killed": "", "run_id": job}
        try:
            r = self.run(cmd["argv"][:1] and ["python3", *cmd["argv"][1:]], cwd=cmd["cwd"], env=env, timeout=cmd["cap_s"] + 900)
            rc = r.returncode
        except subprocess.TimeoutExpired:
            rc = 124
        finally:
            self.lanes_sh("solo-release", job)
            self.lanes_sh("calibration", "close")
        row = {"rc": rc, "oom_killed": "", "run_id": job}
        if os.path.exists(cmd["rows_file"]):
            lines = [x for x in open(cmd["rows_file"]).read().splitlines() if x.strip()]
            if lines:
                got = json.loads(lines[-1])
                got.update({"rc": rc, "run_id": got.get("run_id", job)})
                row = got
        return row

    def run_arm(self, cls, arm, block, cell, spec):
        handles = self.start_corunners(spec, cls, arm, block)
        try:
            self.sleep(PLAN.arm_overhead_s(arm))
            return self.run_victim(cls, arm, block, cell, spec)
        finally:
            self.stop_corunners(handles)


class FakeEnv(Env):
    """Synthetic rows: value = base x factor(arm) x noise; used by --selftest and --dry."""

    def __init__(self, factors=None, hold_after=None):
        self.factors, self.hold_after, self.calls, self.rc = factors or {}, hold_after, [], 0
        self.rnd = random.Random(7)

    def hold_requested(self):
        return self.hold_after is not None and len(self.calls) >= self.hold_after

    def run_arm(self, cls, arm, block, cell, spec):
        self.calls.append((cls, arm, block))
        f = self.factors.get(arm, 1.0)
        return {"rc": self.rc, "oom_killed": "False", "run_id": f"fake-{cls}-{arm}-{block}", "f_a": 100 * f * (1 + self.rnd.uniform(-0.004, 0.004)), "f_b": 50 * f * (1 + self.rnd.uniform(-0.004, 0.004))}


def synthetic_ranges(classes=("mid",)):
    return {"classes": {c: {"headline": ["f_a"], "figures": {"f_a": {"role": "GATING", "margin": 0.03}, "f_b": {"role": "GATING", "margin": 0.03}}} for c in classes}}


def selftest():
    import shutil
    import tempfile
    ranges = synthetic_ranges()
    plan = PLAN.plan(20261114, 10, ["mid"])
    cells = {"mid": {}}
    td = tempfile.mkdtemp()
    try:
        # 1. rung logic: h6 and l2 are 3x and 2.5x (REJECT at rung 3), l1 equals its reference (ACCEPT only at 10 blocks)
        root = td + "/a"
        env = FakeEnv({"h6": 3.0, "l2": 2.5})
        assert run_experiment(root, plan, ranges, cells, env, classes=["mid"], resamples=400) == 0
        st = json.load(open(root + "/state.json"))
        assert st["decided"]["mid"] == {"h6": "REJECTED", "l2": "REJECTED", "l1": "ACCEPTED"}, st
        by_block = {}
        for cls, arm, block in env.calls:
            by_block.setdefault(block, set()).add(arm)
        assert all(len(by_block[b]) == 7 for b in (1, 2, 3)), by_block                      # rung 3: every arm
        assert by_block[4] == {"p0", "p0z", "l1"} and by_block[10] == {"p0", "p0z", "l1"}, by_block  # decided arms and the S12 shape stop; the SP shape runs on
        assert len(env.calls) == 7 * 3 + 3 * 7, len(env.calls)
        log = open(root + "/decision.log").read()
        assert "DECIDED class mid arm h6: REJECTED at rung 3" in log and "DECIDED class mid arm l1: ACCEPTED at rung 10" in log and log.rstrip().splitlines()[-1].split(" ", 3)[2] == "DONE"
        # 2. ABBA order: block 2 is block 1 reversed, filtered to the active arms
        order = {b: [a for (_c, a, bb) in env.calls if bb == b] for b in (1, 2)}
        assert order[2] == order[1][::-1], order
        # 3. resume: nothing new runs when everything is on disk; the results table has one row per run
        env2 = FakeEnv({"h6": 3.0, "l2": 2.5})
        assert run_experiment(root, plan, ranges, cells, env2, classes=["mid"], resamples=400) == 0 and env2.calls == []
        assert len(read_rows(root + "/results.csv")) == len(env.calls)
        # 4. HOLD: stops cleanly, resumes where it stopped, and the final state equals the uninterrupted one
        root3 = td + "/b"
        e3 = FakeEnv({"h6": 3.0, "l2": 2.5}, hold_after=10)
        assert run_experiment(root3, plan, ranges, cells, e3, classes=["mid"], resamples=400) == 75 and len(e3.calls) == 10
        assert "HOLD stopped before class mid" in open(root3 + "/decision.log").read().replace(": ", " ").replace("HOLD", "HOLD", 1) or "HOLD" in open(root3 + "/decision.log").read()
        e4 = FakeEnv({"h6": 3.0, "l2": 2.5})
        e4.rnd = e3.rnd
        assert run_experiment(root3, plan, ranges, cells, e4, classes=["mid"], resamples=400) == 0
        assert json.load(open(root3 + "/state.json"))["decided"] == st["decided"]
        keys = [(r["e2_class"], r["e2_arm"], r["e2_block"]) for r in read_rows(root3 + "/results.csv")]
        assert len(keys) == len(set(keys)) == len(env.calls)                                  # no run twice
        # 5. a class whose A/A is not clean is INVALID and stops (the declared rerun is a new root)
        root4 = td + "/c"
        e5 = FakeEnv({"p0z": 1.5})
        run_experiment(root4, plan, ranges, cells, e5, ladder=(3,), classes=["mid"], resamples=400)
        assert json.load(open(root4 + "/state.json"))["decided"]["mid"]["l1"] == "INVALID"
        # 6. active_arms: a shape stays while one of its beside arms is undecided
        assert active_arms(PLAN.ARMS, {"l1"}) == {"l1", "p0", "p0z"} and active_arms(PLAN.ARMS, {"h6"}) == {"h6", "a0", "a0z"} and active_arms(PLAN.ARMS, set()) == set()
        # 7. the real environment's command sequence, recorded (no process is started)
        cmds = []

        class R:
            returncode = 0
            stdout = '{"lanes": {"1": [0, 2], "2": [4, 6], "3": [8, 10]}}'
            stderr = ""

        class P:
            def wait(self, timeout=None):
                return 0

            def terminate(self):
                pass
        stage = RECIPE.FAKE_STAGE
        se = SubprocessEnv(td + "/d", "/kit", "/kit/studies/pilot-corun", "/qual", 20261114, "e2x", 10, run=lambda cmd, **kw: (cmds.append((cmd, kw)), R())[1],
                           popen=lambda cmd, **kw: (cmds.append((cmd, kw)), P())[1], sleep=lambda s: cmds.append((["sleep", s], {})), now=lambda: 1.0e9, stage_text=lambda p: stage,
                           temp_c=lambda: 55.0)
        os.makedirs(td + "/d/logs")
        cell = {"stage": "x", "lane": "l1tpc", "scale": "tpch1", "backend": "arcadedb_embedded", "workload": "oltp"}
        se.run_arm("cpu_short", "l2", 4, cell, PLAN.ARMS["l2"])
        flat = [" ".join(str(x) for x in c) for c, _ in cmds]
        starts = [i for i, c in enumerate(flat) if "lanes.sh start" in c]
        assert len(starts) == 2 and "--only 2 --lane-map 2=1 --corunner" in flat[starts[0]] and "--only 3 --lane-map 3=2 --corunner" in flat[starts[1]], flat
        i_cal = next(i for i, c in enumerate(flat) if "calibration open" in c)
        i_adm = next(i for i, c in enumerate(flat) if "solo-admit" in c)
        i_run = next(i for i, c in enumerate(flat) if c.startswith("python3 runner.py"))
        i_rel = next(i for i, c in enumerate(flat) if "solo-release" in c)
        i_stop = [i for i, c in enumerate(flat) if "lanes.sh stop" in c]
        assert starts[-1] < i_cal < i_adm < i_run < i_rel < i_stop[0] and len(i_stop) == 2, flat      # lanes first, then calibration, admission, the cell, release, stop
        assert "--cpus" not in flat[i_run] and cmds[i_run][1]["env"]["BENCH_CPUSET"] == "0,2" and cmds[i_run][1]["env"]["BENCH_PRECELL_GATE_OK"] == "true"
        assert "--regex runner\\.py --container cli-l1tpc_arcadedb_embedded_oltp_tpch1_r4" in flat[i_cal] and "--calibration e2x-cpu_short-l2-b4" in flat[i_adm]
        cmds.clear()
        se.run_arm("cpu_short", "h6", 1, cell, PLAN.ARMS["h6"])
        flat = [" ".join(str(x) for x in c) for c, _ in cmds]
        assert any("bwhog.py run --mode bw --procs 6 --mib 512 --cpus 12-17" in c for c in flat) and cmds[[i for i, c in enumerate(flat) if c.startswith("python3 runner.py")][0]][1]["env"]["BENCH_CPUSET"] == "0-11"
        assert os.path.exists(td + "/d/logs/e2x-cpu_short-h6-b1-0.stop")                           # the hog was told to stop
        # 8. a refused admission leaves no victim and a REFUSED line
        class Refuse(R):
            returncode = 4
        cmds.clear()
        se2 = SubprocessEnv(td + "/d", "/kit", "/kit/studies/pilot-corun", "/qual", 1, "e2y", 10, run=lambda cmd, **kw: (cmds.append((cmd, kw)), Refuse() if "solo-admit" in cmd else R())[1],
                            popen=lambda cmd, **kw: P(), sleep=lambda s: None, now=lambda: 1.0e9, stage_text=lambda p: stage, temp_c=lambda: 55.0)
        row = se2.run_arm("cpu_short", "a0", 1, cell, PLAN.ARMS["a0"])
        assert row["rc"] == 97 and not any(c[0][:1] == ["python3"] and "runner.py" in c[0] for c in cmds) and "REFUSED" in open(td + "/d/decision.log").read()
        # 9. three failed runs in a row stop the experiment (a broken recipe must not burn hours)
        e6 = FakeEnv()
        e6.rc = 1
        assert run_experiment(td + "/e", plan, ranges, cells, e6, classes=["mid"], resamples=400) == 2 and len(e6.calls) == 3 and "ABORT" in open(td + "/e/decision.log").read()
    finally:
        shutil.rmtree(td, ignore_errors=True)
    print("e2_run selftest ok")


def main(argv):
    if argv[:1] == ["--selftest"]:
        selftest()
        return 0

    def opt(name, default=None):
        return argv[argv.index(name) + 1] if name in argv else default
    if argv[:1] == ["status"]:
        root = opt("--root")
        print(open(root + "/state.json").read() if os.path.exists(root + "/state.json") else "no state")
        print("\n".join(open(root + "/decision.log").read().splitlines()[-15:]) if os.path.exists(root + "/decision.log") else "no decision log")
        return 0
    if argv[:1] == ["run"]:
        root = os.path.expanduser(opt("--root"))
        os.makedirs(root, exist_ok=True)
        ladder = tuple(int(x) for x in opt("--ladder", "3,5,10").split(","))
        ranges = json.load(open(opt("--ranges")))
        plan = json.load(open(opt("--plan")))
        cells = json.load(open(opt("--cells")))
        classes = opt("--classes").split(",") if opt("--classes") else None
        if "--dry" in argv:
            env = FakeEnv({"h6": 1.0})
        else:
            env = SubprocessEnv(root, os.path.expanduser(opt("--kit")), os.path.expanduser(opt("--study")), os.path.expanduser(opt("--qual", HERE)), opt("--seed", "20261114"),
                                os.path.basename(root.rstrip("/")), ladder[-1])
        return run_experiment(root, plan, ranges, cells, env, ladder, classes)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
