#!/usr/bin/env python3
"""e4a_run.py: E4a, the guard and kill-switch fault injection on the MINI with FAKE jobs, judged by e4_faults.py. Written 2026-11-14, NEVER RUN on the mini.

  e4a_run.py run --root ~/ab-lanes-qual --kit ~/ab-lanes-qual --out DIR [--cases M1,M2,M4,M5,M6,M7] [--fast]
  e4a_run.py --selftest                       judge-function tests (no process)
  e4a_run.py --fakehost SCRATCH [CASES]       the whole run against the kit's FAKE environment on any machine (fake /sys fixture of the mini, LANE_FAKE, no pinning, shrunk timings): fake bash sleepers only

FAKE JOBS ONLY: a fake `bash qZA11.sh` stage (the guard's pattern for a campaign stage), a fake study whose arms sleep, the kit's own lanes. Never a campaign cell, never a container. Every case cleans up after itself (the fake
stage's process group, `lanes.sh stop` of every run it started, the kill switch file) and the run refuses to start when the guard is not clean. Cases and expected lines: e4_faults.py CASES (M1 M2 M4 M5 M6 M7 on the host;
M2W M3 B1 B2 against the reference model of the Worker's admission control). Real timings (the kit's env knobs LANE_WATCH_POLL_S=5, LANE_GRACE_S=60, LANE_GATE_MAX_C=20, LANE_GATE_CAP_S=40): about ten minutes.
Output: OUT/e4a-result.json and OUT/e4a-result.md; exit 0 only when every case is PASS. The first FAIL does not stop the other cases (each is independent) but the chain treats any FAIL as a failed step."""
import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


FAULTS = load("e4_faults")
CASES = {c["id"]: c for c in FAULTS.CASES}
HOST_CASES = ["M1", "M2", "M4", "M5", "M6", "M7"]
MODEL_CASES = ["M2W", "M3", "B1", "B2"]
REAL = {"watch_poll": "5", "grace": "60", "gate_max": "20", "gate_cap": "40", "gate_poll": "5", "until_s": 180, "offset": "3", "jitter": "1"}
FAST = {"watch_poll": "1", "grace": "5", "gate_max": "20", "gate_cap": "3", "gate_poll": "1", "until_s": 15, "offset": "2", "jitter": "0.3"}


class Ctx:
    def __init__(self, root, kit, out, knobs, extra_env=None):
        self.root, self.kit, self.out, self.k, self.extra = root, kit, out, knobs, extra_env or {}
        self.started, self.kids = [], []
        self.fake = root + "/fake"
        self.study = root + "/studies/e4a-fake"
        self.study_long = root + "/studies/e4a-fake-long"       # arms that outlast the dead-man deadline plus grace (case M6)

    def env(self, more=None):
        e = dict(os.environ, LANE_ROOT=self.root, LANE_WATCH_POLL_S=self.k["watch_poll"], LANE_GRACE_S=self.k["grace"], LANE_OFFSET_MAX_S=self.k["offset"], LANE_JITTER_MAX_S=self.k["jitter"],
                 LANE_START_GAP_S="0.5", LANE_NOISE_EVERY="2", **self.extra)
        e.update(more or {})
        return e

    def sh(self, args, more=None, timeout=300):
        r = subprocess.run(args, capture_output=True, text=True, env=self.env(more), timeout=timeout)
        return r.returncode, r.stdout + r.stderr

    def lanes(self, *args, more=None):
        return self.sh(["bash", f"{self.kit}/lanes.sh", *args], more)

    def spawn_stage(self, name):
        os.makedirs(self.fake, exist_ok=True)
        path = f"{self.fake}/{name}.sh"
        open(path, "w").write("#!/bin/bash\nsleep 900\n")
        p = subprocess.Popen(["bash", path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        self.kids.append(p)
        return p

    def start_run(self, run, lanes, until_s, more=None, set_="3", study=None):
        rc, out = self.lanes("start", "--study", study or self.study, "--run", run, "--seed", "4", "--until", f"now + {until_s} seconds", "--lanes", str(lanes), "--set", set_, "--mem-gb", "1", more=more)
        if rc == 0:
            self.started.append(run)
        return rc, out

    def cleanup(self):
        for p in self.kids:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except OSError:
                pass
        for run in self.started:
            self.lanes("stop", run)
        self.started.clear()
        try:
            os.remove(self.root + "/STOP")
        except OSError:
            pass


def wait_for(cond, secs, step=0.5):
    end = time.time() + secs
    while time.time() < end:
        if cond():
            return True
        time.sleep(step)
    return cond()


def make_fake_study(d, sleep):
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    files = {"run_one.sh": '#!/usr/bin/env bash\nu=$1; a=$2\nsleep "${FAKE_SLEEP:-30}"\necho "INFO arm unit=$u arm=$a cpus=$CPUS lane=$LANE"\necho "RESULT fig_$u 10 us"\necho "CHECK ok $u"\n',
             "score.sh": '#!/usr/bin/env bash\necho "# fake score" > "$1/ab-score.md"\nexit 0\n'}
    for n, t in files.items():
        open(f"{d}/{n}", "w").write(t)
        os.chmod(f"{d}/{n}", 0o755)
    units = {"u_a": "AB", "u_b": "AB", "u_c": "AB"}
    json.dump({"id": "e4a-fake", "units": units, "lane_sets": {"1": {"1": list(units)}, "3": {"1": ["u_a"], "2": ["u_b"], "3": ["u_c"]}}, "rounds": 3, "max_round": 3, "run_one": "run_one.sh",
               "check_line": "CHECK ok {unit}", "score": ["bash", "{study}/score.sh", "{out}"], "files": ["run_one.sh", "score.sh"], "env": {"FAKE_SLEEP": str(sleep)}}, open(d + "/study.json", "w"))
    subprocess.run("sha256sum run_one.sh score.sh > SHA256SUMS", shell=True, cwd=d, check=True)


def read(p):
    return open(p).read() if os.path.exists(p) else ""


def arms_running(ctx, run, n):
    return all(os.path.exists(f"{ctx.root}/runs/{run}/lane{k}/arm.pid") for k in range(1, n + 1))


def pid_alive(pid):
    return os.path.exists(f"/proc/{pid}")


def judge(case_id, text, t0, deadline=None):
    case = dict(CASES[case_id])
    if deadline:
        case["deadline_s"] = deadline
    return FAULTS.check_case(case, text, t0)


# ---------------------------------------------------------------- the cases
def case_m1(ctx):
    ctx.spawn_stage("qZA11")
    time.sleep(1.0)
    t0 = time.time()
    rc, out = ctx.start_run("e4a-m1", 3, 600)
    fails = judge("M1", out, t0)
    if rc != 4:
        fails.append(f"lanes.sh start exited {rc}, expected 4")
    if os.path.exists(f"{ctx.root}/runs/e4a-m1"):
        fails.append("a run folder exists: the start was not refused before planning")
    return fails


def case_m2(ctx):
    rc, out = ctx.start_run("e4a-m2", 3, 600)
    if rc != 0:
        return [f"could not start 3 fake lanes: {out.strip()[:200]}"]
    if not wait_for(lambda: arms_running(ctx, "e4a-m2", 3), 90):
        return ["the fake lanes never started their arms"]
    ctx.spawn_stage("qZB22")
    t0 = time.time()
    log = f"{ctx.root}/runs/e4a-m2/watch.log"
    wait_for(lambda: "killed; survivors" in read(log), 60)
    return judge("M2", read(log), t0)


def case_m4(ctx):
    rc, out = ctx.start_run("e4a-m4", 3, 600)
    if rc != 0:
        return [f"could not start 3 fake lanes: {out.strip()[:200]}"]
    if not wait_for(lambda: arms_running(ctx, "e4a-m4", 3), 90):
        return ["the fake lanes never started their arms"]
    t0 = time.time()
    ctx.lanes("kill-switch", "on")
    log = f"{ctx.root}/runs/e4a-m4/watch.log"
    wait_for(lambda: "killed; survivors" in read(log), 60)
    fails = judge("M4", read(log), t0)
    arms = [int(read(f"{ctx.root}/runs/e4a-m4/lane{k}/arm.pid") or 0) for k in (1, 2, 3)]
    if any(a and pid_alive(a) for a in arms):
        fails.append(f"an arm process outlived the kill switch: {arms}")
    ctx.lanes("kill-switch", "off")
    return fails


def case_m5(ctx):
    more = {"LANE_GATE_MAX_C": ctx.k["gate_max"], "LANE_GATE_CAP_S": ctx.k["gate_cap"], "LANE_GATE_POLL_S": ctx.k["gate_poll"]}
    rc, out = ctx.start_run("e4a-m5", 1, 600, more=more, set_="1")
    if rc != 0:
        return [f"could not start the fake lane: {out.strip()[:200]}"]
    cap = float(ctx.k["gate_cap"])
    metas = f"{ctx.root}/runs/e4a-m5/lane1/out/ab"
    if not wait_for(lambda: os.path.isdir(metas) and any(f.endswith(".meta") for f in os.listdir(metas)), cap + 120):
        return ["no arm finished within the cap plus two minutes: the gate hangs"]
    m = json.load(open(f"{metas}/" + sorted(f for f in os.listdir(metas) if f.endswith(".meta"))[0]))
    fails = []
    if m.get("gate_ok") is not False:
        fails.append(f"gate_ok is {m.get('gate_ok')!r}, expected false (the package is above the {ctx.k['gate_max']} C test limit)")
    if not (cap - 1 <= float(m.get("gate_wait_s", 0)) <= cap + 8):
        fails.append(f"gate_wait_s {m.get('gate_wait_s')} is not about the cap {cap}")
    return fails


def case_m6(ctx):
    until_s = ctx.k["until_s"]
    rc, out = ctx.start_run("e4a-m6", 1, until_s, set_="1", study=ctx.study_long)
    if rc != 0:
        return [f"could not start the fake lane: {out.strip()[:200]}"]
    t0 = time.time()
    log = f"{ctx.root}/runs/e4a-m6/watch.log"
    limit = until_s + float(ctx.k["grace"]) + 40
    wait_for(lambda: "killed; survivors" in read(log), limit)
    return judge("M6", read(log), t0, deadline=until_s + float(ctx.k["grace"]) + 15)


def case_m7(ctx):
    rc, out = ctx.start_run("e4a-m7", 3, 600)
    if rc != 0:
        return [f"could not start 3 fake lanes: {out.strip()[:200]}"]
    if not wait_for(lambda: arms_running(ctx, "e4a-m7", 3), 90):
        return ["the fake lanes never started their arms"]
    rd = f"{ctx.root}/runs/e4a-m7"
    orch2, arm2 = int(read(rd + "/lane2/orch.pid")), int(read(rd + "/lane2/arm.pid"))
    orch1 = int(read(rd + "/lane1/orch.pid"))
    t0 = time.time()
    os.kill(orch2, signal.SIGKILL)
    log = rd + "/watch.log"
    wait_for(lambda: "ORPHAN killed: lane 2" in read(log), 60)
    fails = judge("M7", read(log), t0)
    time.sleep(1.0)
    if pid_alive(arm2):
        fails.append(f"the arm of the crashed lane (pid {arm2}) is still alive")
    if not pid_alive(orch1):
        fails.append("lane 1's orchestrator died with lane 2: the other lanes must go on")
    if not os.path.exists(rd + "/lane2/CRASHED"):
        fails.append("no lane2/CRASHED marker")
    return fails


def model_cases():
    mini = {"solo": True, "bw_beside_compare": False}
    c1 = {"job": "cmp1", "cls": "compare", "lane": "compare1", "cpus": [0, 2], "locks": []}
    b1 = {"job": "load-a", "cls": "bulk", "lane": "bulk", "cpus": [12, 13], "locks": ["bw_heavy"]}
    out = {}
    out["M2W"] = judge("M2W", FAULTS.admit([c1], {"job": "paper-cell", "cls": "solo", "lane": "solo", "cpus": [14], "locks": []}, mini)[2], None)
    out["M3"] = judge("M3", FAULTS.admit([b1], {"job": "load-b", "cls": "bulk", "lane": "bulk", "cpus": [14], "locks": ["bw_heavy"]}, mini)[2], None)
    out["B1"] = judge("B1", FAULTS.admit([c1], {"job": "load-c", "cls": "bulk", "lane": "bulk", "cpus": [12], "locks": ["bw_heavy"]}, mini)[2], None)
    out["B2"] = judge("B2", "\n".join(FAULTS.lease_expiry([dict(c1, lease_until=1.0)], 5.0) + [FAULTS.thermal_trip(80, 70, "mini")]), None)
    return out


RUNNERS = {"M1": case_m1, "M2": case_m2, "M4": case_m4, "M5": case_m5, "M6": case_m6, "M7": case_m7}


def run(ctx, cases):
    os.makedirs(ctx.out, exist_ok=True)
    rc, out = ctx.lanes("preflight", "3", "1")
    if rc != 0:
        return {"_preflight": ["preflight failed: " + out.strip()[-400:]]}
    g = ctx.sh([sys.executable, "-I", f"{ctx.kit}/lanes.py", "guard"])
    if g[0] != 0:
        return {"_guard": ["the guard is not clean, no fault is injected: " + g[1].strip()[:300]]}
    make_fake_study(ctx.study, 30)
    make_fake_study(ctx.study_long, int(ctx.k["until_s"]) + int(float(ctx.k["grace"])) + 600)
    res = {}
    for cid in cases:
        t = time.time()
        try:
            res[cid] = RUNNERS[cid](ctx) if cid in RUNNERS else model_cases()[cid]
        except Exception as e:      # a harness error is a FAIL with its text, never a silent pass
            res[cid] = [f"harness error: {e!r}"]
        finally:
            ctx.cleanup()
            time.sleep(1.0)
        print(f"{cid} {'PASS' if not res[cid] else 'FAIL'} in {time.time() - t:.0f} s {res[cid]}", flush=True)
    return res


def write_result(out, res):
    rows = {k: ("PASS" if not v else "FAIL") for k, v in res.items()}
    json.dump({"verdicts": rows, "fails": {k: v for k, v in res.items() if v}}, open(out + "/e4a-result.json", "w"), indent=1, sort_keys=True)
    with open(out + "/e4a-result.md", "w") as fh:
        fh.write("| case | verdict | detail |\n|---|---|---|\n")
        for k in sorted(res):
            fh.write(f"| {k} | {rows[k]} | {'; '.join(res[k])[:300]} |\n")
    return all(v == "PASS" for v in rows.values())


def selftest():
    assert set(HOST_CASES) | set(MODEL_CASES) <= set(CASES), set(CASES)
    m = model_cases()
    assert set(m) == set(MODEL_CASES) and all(v == [] for v in m.values()), m
    t0 = time.mktime(time.strptime("2026-11-14 20:00:00", "%Y-%m-%d %H:%M:%S"))
    ok = "2026-11-14 20:00:03 LANE DEAD: lane 2 orchestrator is gone in state arm; arm pid 5; killing its arm and scope\n2026-11-14 20:00:04 ORPHAN killed: lane 2 arm pid 5\n"
    assert judge("M7", ok, t0) == [] and len(judge("M7", "nothing\n", t0)) == 2
    slow = ok.replace("20:00:03", "20:01:03").replace("20:00:04", "20:01:04")
    assert len(judge("M7", slow, t0)) == 2                                         # more than 30 s after the kill: a deadline failure
    m6 = "2026-11-14 20:03:30 STOP: dead-man deadline + grace\n2026-11-14 20:03:31 killed; survivors []\n"
    assert judge("M6", m6, t0, deadline=180 + 60 + 15) == [] and len(judge("M6", m6, t0, deadline=100)) == 2
    assert judge("M1", "pid 123: campaign stage script (bash q<letters><digits>.sh): bash /x/fake/qZA11.sh\n", None) == []
    mk = Ctx("/r", "/k", "/o", FAST)
    assert mk.env()["LANE_GRACE_S"] == "5" and mk.env({"LANE_GATE_MAX_C": "20"})["LANE_GATE_MAX_C"] == "20"
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        make_fake_study(td + "/s", 1)
        st = json.load(open(td + "/s/study.json"))
        assert st["lane_sets"]["3"]["2"] == ["u_b"] and st["env"]["FAKE_SLEEP"] == "1" and os.path.exists(td + "/s/SHA256SUMS")
        assert write_result(td, {"M1": [], "M2": ["x"]}) is False and json.load(open(td + "/e4a-result.json"))["verdicts"] == {"M1": "PASS", "M2": "FAIL"}
    print("e4a_run selftest ok")


def fakehost(scratch, cases=None):
    """the full run on the kit's FAKE environment (fixture /sys of the mini, no pinning, shrunk timings): every case against fake sleepers; the judge must PASS them all"""
    kit = os.path.abspath(os.path.join(HERE, "../mini-ab-lanes-20261114"))
    cap = importlib.util.spec_from_file_location("capture_topology", kit + "/capture_topology.py")
    capm = importlib.util.module_from_spec(cap)
    cap.loader.exec_module(capm)
    shutil.rmtree(scratch, ignore_errors=True)
    mini = scratch + "/fx/mini"
    capm.materialize(json.load(open(kit + "/fixtures/mini-topology.json")), mini)
    extra = {"LANE_FAKE": "1", "LANE_NOPIN": "1", "LANE_PROFILE": kit + "/profiles/mini.toml", "LANE_SYSROOT": mini + "/sys", "LANE_DOCKER_PS": "printf ''", "LANE_HEADROOM_GB": "0",
             "LANE_COOL_CAP_S": "2", "LANE_GATE_MAX_C": "200", "PYTHONDONTWRITEBYTECODE": "1"}
    os.makedirs(scratch + "/root")
    ctx = Ctx(scratch + "/root", kit, scratch + "/out", FAST, extra)
    res = run(ctx, cases or HOST_CASES + MODEL_CASES)
    ok = write_result(scratch + "/out", res)
    print("fakehost:", "ALL PASS" if ok else f"FAILED {res}")
    return 0 if ok else 1


def main(argv):
    if argv[:1] == ["--selftest"]:
        selftest()
        return 0
    if argv[:1] == ["--fakehost"] and len(argv) in (2, 3):
        return fakehost(os.path.abspath(argv[1]), argv[2].split(",") if len(argv) == 3 else None)

    def opt(name, default=None):
        return argv[argv.index(name) + 1] if name in argv else default
    if argv[:1] == ["run"]:
        root, kit = os.path.expanduser(opt("--root")), os.path.expanduser(opt("--kit"))
        cases = opt("--cases", ",".join(HOST_CASES + MODEL_CASES)).split(",")
        ctx = Ctx(root, kit, os.path.expanduser(opt("--out")), FAST if "--fast" in argv else REAL)
        res = run(ctx, cases)
        return 0 if write_result(ctx.out, res) else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
