#!/usr/bin/env python3
"""dry_test_k.py SCRATCH_DIR: the dry run of the 2026-11-14 kit additions K1 to K4 and the gap fixes G4, G5, G7, G8, G11, G14 (README section 11), with FAKE studies, FAKE processes and the REAL laptop and
mini topology fixtures (fixtures/*-topology.json, captured read-only on 2026-11-14). No benchmark, no container, no pinning (LANE_NOPIN, LANE_FAKE): fake arms are bash scripts that sleep; the
spinners are python processes at about half a core for a few seconds. Run: uv run --no-project python -I dry_test_k.py SCRATCH. Exit 0 = every check passed. REMOVE WHEN: the kit is retired."""
import glob
import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import time

H = os.path.dirname(os.path.abspath(__file__))
T = os.path.abspath(sys.argv[1])
PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + ((" :: " + str(detail)[:400]) if detail and not cond else ""))


def write(path, text, mode=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        fh.write(text)
    if mode:
        os.chmod(path, mode)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


shutil.rmtree(T, ignore_errors=True)
os.makedirs(T)
cap = load("capture_topology", H + "/capture_topology.py")
MINI, LAPTOP = T + "/fx/mini", T + "/fx/laptop"
cap.materialize(json.load(open(H + "/fixtures/mini-topology.json")), MINI)
cap.materialize(json.load(open(H + "/fixtures/laptop-topology.json")), LAPTOP)
ROOT, GP, HOMED = T + "/ab-lanes", T + "/gproc", T + "/home"
os.makedirs(GP)
os.makedirs(HOMED)
BASE = {"LANE_ROOT": ROOT, "LANE_GUARD_PROC_ROOT": GP, "LANE_HOME": HOMED, "LANE_FAKE": "1", "LANE_NOPIN": "1", "LANE_DOCKER_PS": "printf ''", "LANE_HEADROOM_GB": "0",
        "LANE_OFFSET_MAX_S": "2", "LANE_JITTER_MAX_S": "0.3", "LANE_START_GAP_S": "0.2", "LANE_GATE_POLL_S": "1", "LANE_GATE_CAP_S": "3", "LANE_COOL_CAP_S": "2", "LANE_WATCH_POLL_S": "1",
        "LANE_NOISE_EVERY": "1", "LANE_GRACE_S": "5", "PYTHONDONTWRITEBYTECODE": "1"}
ENV_MINI = dict(BASE, LANE_PROFILE=H + "/profiles/mini.toml", LANE_SYSROOT=MINI + "/sys")
ENV_LAP = dict(BASE, LANE_PROFILE=H + "/profiles/laptop.toml", LANE_SYSROOT=LAPTOP + "/sys")


def sh(args, env, timeout=120):
    r = subprocess.run(args, capture_output=True, text=True, env=dict(os.environ, **env), timeout=timeout)
    return r.returncode, r.stdout + r.stderr


def lanes_py(env, *args):
    return sh([sys.executable, "-I", H + "/lanes.py"] + list(args), env)


def lanes_sh(env, *args):
    return sh(["bash", H + "/lanes.sh"] + list(args), env)


def wait_for(cond, secs, step=0.3):
    end = time.time() + secs
    while time.time() < end:
        if cond():
            return True
        time.sleep(step)
    return cond()


def fake_study(d, rounds=1, sleep="0.3"):
    shutil.rmtree(d, ignore_errors=True)
    write(d + "/run_one.sh", '#!/usr/bin/env bash\nu=$1; a=$2\nsleep "${FAKE_SLEEP:-0.3}"\necho "INFO arm unit=$u arm=$a cpus=$CPUS lane=$LANE"\necho "RESULT fig_$u 10 us"\necho "CHECK ok $u"\n', 0o755)
    write(d + "/score.sh", '#!/usr/bin/env bash\necho "# fake score" > "$1/ab-score.md"\nexit 0\n', 0o755)
    units = {"u_a": "ABZ", "u_b": "ABZ", "u_c": "AB"}
    write(d + "/study.json", json.dumps({"id": "fake", "units": units, "lane_sets": {"1": {"1": list(units)}, "2": {"1": ["u_a", "u_c"], "2": ["u_b", "u_c"]}}, "rounds": rounds, "max_round": rounds,
                                         "run_one": "run_one.sh", "check_line": "CHECK ok {unit}", "score": ["bash", "{study}/score.sh", "{out}"], "files": ["run_one.sh", "score.sh"], "env": {"FAKE_SLEEP": sleep}}))
    subprocess.run("sha256sum run_one.sh score.sh > SHA256SUMS", shell=True, cwd=d, check=True)


def fake_proc(root, pid, argv, state="S", ppid=1):
    write(f"{root}/{pid}/cmdline", "\0".join(argv) + "\0")
    write(f"{root}/{pid}/stat", f"{pid} ({os.path.basename(argv[0])[:15]}) {state} {ppid} {pid} {pid} 0 -1 4194304 0 0 0 0 0 0 0 0 20 0 1 0 1 0 0\n")


SPIN = "import ctypes, time, sys\nif len(sys.argv) > 1: ctypes.CDLL(None).prctl(15, sys.argv[1].encode(), 0, 0, 0)\nt = time.time()\nwhile time.time() - t < 12:\n    s = time.time()\n    while time.time() - s < 0.1: pass\n    time.sleep(0.1)\n"
KIDS = []


def spawn(argv):
    p = subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    KIDS.append(p)
    return p


# ---------------------------------------------------------------- 1. G7 / K4: the host profile against the REAL topologies
for k, v in ENV_MINI.items():
    os.environ[k] = v
lm = load("lanes_mod", H + "/lanes.py")


def validate(profile, root, fake=False):
    return lm.validate_profile(lm.load_profile(profile), sysroot=root + "/sys", procroot=root + "/proc", fake=fake)


bad, warn = validate(H + "/profiles/mini.toml", MINI)
check("profile: mini.toml matches the captured mini topology (no problem, no warning)", bad == [] and warn == [], (bad, warn))
bad, warn = validate(H + "/profiles/laptop.toml", LAPTOP)
check("profile: laptop.toml matches the captured laptop topology", bad == [] and warn == [], (bad, warn))
bad, _ = validate(H + "/profiles/laptop.toml", MINI)
check("profile: the laptop profile is refused on the mini's topology (core types, model, turbo)", any("is a P core" in b for b in bad) and any("model" in b for b in bad) and any("turbo on" in b for b in bad), bad)
bad, _ = validate(H + "/profiles/mini.toml", LAPTOP)
check("profile: the mini profile is refused on the laptop's topology", any("is a E core" in b for b in bad) and any("turbo off" in b for b in bad), bad)
rc, out = lanes_py(dict(ENV_LAP, LANE_FAKE=""), "profile-check")
check("profile-check CLI on the REAL laptop /sys and /proc: PASS (read-only)", rc == 0 and out.startswith("PASS"), out)
mini_text, lap_text = open(H + "/profiles/mini.toml").read(), open(H + "/profiles/laptop.toml").read()


def mutated(text, old, new, root, name):
    assert text.count(old) == 1, old
    p = f"{T}/mut-{name}.toml"
    write(p, text.replace(old, new))
    return validate(p, root)[0]


cases = [("overlap", mini_text, 'cpus = "4,6"', 'cpus = "0,2"', MINI, "share cpus"), ("smt-twin", mini_text, 'cpus = "0,2"\nidle = "1,3"', 'cpus = "0,1"\nidle = "2,3"', MINI, "SMT siblings of one physical core"),
         ("idle-missing", mini_text, 'idle = "1,3"\n', "\n", MINI, "must be listed idle"), ("forbidden", mini_text, 'forbidden_cpus = ""', 'forbidden_cpus = "0-3"', MINI, "forbidden_cpus"),
         ("turbo", mini_text, 'turbo = "off"', 'turbo = "on"', MINI, "turbo on but"), ("bad-class", mini_text, 'class = "bulk"', 'class = "weird"', MINI, "is not one of"),
         ("no-cpu", mini_text, 'cpus = "8,10"', 'cpus = "8,40"', MINI, "does not exist"), ("core-type", lap_text, 'core_type = "E"\ncpus = "6,7"', 'core_type = "P"\ncpus = "6,7"', LAPTOP, "the profile says P"),
         ("borrow", lap_text, 'borrow = "4,5,8,9"', 'borrow = "4,5,8,9,6"', LAPTOP, "borrows cpus"), ("idle-far", lap_text, 'idle = "4,5"', 'idle = "12,13"', LAPTOP, "shares neither a core nor an L2 cluster"),
         ("dup-id", mini_text, 'id = "compare3"', 'id = "compare2"', MINI, "not unique"), ("no-sys", mini_text, 'class = "sys"', 'class = "bulk"', MINI, "exactly one sys")]
for name, text, old, new, root, want in cases:
    problems = mutated(text, old, new, root, name)
    check(f"profile mutation '{name}' is caught ({want})", any(want in b for b in problems), problems)
problems = mutated(mini_text, 'class = "bulk"', 'class = "light"', MINI, "removed-class")
check("profile: the removed class light is refused (DECISIONS #353)", any("is not one of" in b for b in problems), problems)
rc, out = lanes_py(ENV_MINI, "plan-write", "--study", T + "/nostudy", "--run-dir", T + "/x")
check("an unreadable profile path stops with a clear message, not a guess", sh([sys.executable, "-I", H + "/lanes.py", "topology"], dict(ENV_MINI, LANE_PROFILE=T + "/missing.toml"))[1].count("no host profile") == 1)

# ---------------------------------------------------------------- 2. G4 / K1: the guard's calibration mode
fake_proc(GP, 9001, ["bash", "~/stages/qZA11.sh"])
rc, out = lanes_py(ENV_MINI, "guard")
check("calibration: a fake campaign stage is refused by the guard", rc == 1 and "qZA11.sh" in out, out)
fake_proc(GP, 9000, ["sshd: tk@notty"])
fake_proc(GP, 9003, ["bash", "-c", "ls ~/stages-2611c/leanov; grep -n qZA11.sh x"], ppid=9000)
fake_proc(GP, 9004, ["/usr/bin/zsh", "-c", "source ~/snap.sh && eval 'ssh mini cat ~/stages-2611c/x/qAB12.sh'"], ppid=9000)
rc, out = lanes_py(ENV_MINI, "guard")
check("guard: a bash -c or zsh -c command line run by a live ssh session that only MENTIONS a stage path or name is not a campaign stage (a read-only ssh diagnostic must not stop the lanes); a detached bash -c waiter and a real stage still are", "9003" not in out and "9004" not in out and "qZA11.sh" in out, out)
shutil.rmtree(GP + "/9003")
shutil.rmtree(GP + "/9004")
shutil.rmtree(GP + "/9000")
rc, out = lanes_py(ENV_MINI, "calibration-open", "--run", "c1", "--pid", str(os.getpid()), "--ttl", "60", "--regex", r"qZA11\.sh")
rc2, out2 = lanes_py(ENV_MINI, "guard")
check("calibration: while open (pid alive, ttl valid) the named victim is not campaign work", rc == 0 and rc2 == 0 and "clean" in out2, (out, out2))
fake_proc(GP, 9002, ["bash", "~/stages/qZB22.sh"])
rc, out = lanes_py(ENV_MINI, "guard")
check("calibration: any OTHER campaign process is still refused", rc == 1 and "qZB22.sh" in out and "qZA11.sh" not in out, out)
shutil.rmtree(GP + "/9002")
rc, out = lanes_py(ENV_MINI, "calibration-open", "--run", "c2", "--pid", str(os.getpid()), "--ttl", "60", "--regex", "x")
check("calibration: a second calibration is refused while one is active", rc == 4 and "REFUSED" in out, out)
lanes_py(ENV_MINI, "calibration-close")
rc, out = lanes_py(ENV_MINI, "guard")
check("calibration: closed, the victim is refused again", rc == 1, out)
dead = subprocess.Popen(["true"])
dead.wait()
lanes_py(ENV_MINI, "calibration-open", "--run", "c3", "--pid", str(dead.pid), "--ttl", "60", "--regex", r"qZA11\.sh")
rc, out = lanes_py(ENV_MINI, "guard")
check("calibration: a stale file (its pid is dead) never switches the guard off (fails closed)", rc == 1, out)
lanes_py(ENV_MINI, "calibration-open", "--run", "c4", "--pid", str(os.getpid()), "--ttl", "1", "--regex", r"qZA11\.sh") if not os.path.exists(ROOT + "/conf/calibration.json") else None
os.remove(ROOT + "/conf/calibration.json")
lanes_py(ENV_MINI, "calibration-open", "--run", "c4", "--pid", str(os.getpid()), "--ttl", "1", "--regex", r"qZA11\.sh")
time.sleep(2.2)
check("calibration: an expired deadline switches the mode off", lanes_py(ENV_MINI, "guard")[0] == 1)
shutil.rmtree(GP + "/9001")
envc = dict(ENV_MINI, LANE_DOCKER_PS="printf 'cli-victim\\n'")
check("calibration: a container refuses the guard, then is allowed by name while open",
      lanes_py(envc, "guard")[0] == 1 and lanes_py(envc, "calibration-open", "--run", "c5", "--pid", str(os.getpid()), "--ttl", "60", "--container", "cli-victim")[0] != 5 and lanes_py(envc, "guard")[0] == 0)
lanes_py(ENV_MINI, "calibration-close")

# ---------------------------------------------------------------- 3. G14: the solo job is refused beside lanes (symmetric), leases refuse lanes
rc, out = lanes_sh(ENV_MINI, "solo-admit", "job1", "--pid", str(os.getpid()))
check("solo-admit on an empty host: ADMIT OK and a lease", rc == 0 and out.startswith("ADMIT OK job=job1 class=solo") and os.path.exists(ROOT + "/solo/job1.lease"), out)
rc, out = lanes_py(ENV_MINI, "guard")
check("a solo lease is a reason for the guard (solo-running): lanes may not start", rc == 1 and "solo-running" in out and "job1" in out, out)
S1 = T + "/studies/s1"
fake_study(S1)
rc, out = lanes_sh(ENV_MINI, "start", "--study", S1, "--run", "x1", "--seed", "1", "--until", "now + 10 minutes", "--lanes", "2", "--set", "2", "--mem-gb", "1")
check("lanes.sh start is refused (exit 4) beside the solo lease and no run folder is made", rc == 4 and not os.path.exists(ROOT + "/runs/x1"), out)
rc, out = lanes_sh(ENV_MINI, "solo-admit", "job2", "--pid", str(os.getpid()))
check("a second solo job is refused: ADMIT REFUSED ... reason=solo-needs-empty-host holder=lease:job1", rc == 4 and "ADMIT REFUSED job=job2 class=solo lane=solo reason=solo-needs-empty-host holder=lease:job1" in out, out)
lanes_sh(ENV_MINI, "solo-release", "job1")
check("solo-release frees the host for lanes", lanes_py(ENV_MINI, "guard")[0] == 0)
lane = spawn(["bash", "-c", "sleep 40; true", "lanes.py"])
write(ROOT + "/runs/r1/plan.json", json.dumps({"lane_units": {"1": {}}, "corunner": False}))
write(ROOT + "/runs/r1/lane1/orch.pid", str(lane.pid))
rc, out = lanes_sh(ENV_MINI, "solo-admit", "job3", "--pid", str(os.getpid()))
check("solo-admit is refused while a lane run is alive: holder=r1:lane1", rc == 4 and "reason=solo-needs-empty-host holder=r1:lane1" in out, out)
write(ROOT + "/runs/r1/plan.json", json.dumps({"lane_units": {"1": {}}, "corunner": True, "calibration": "cal9"}))
rc, out = lanes_sh(ENV_MINI, "solo-admit", "job3", "--pid", str(os.getpid()), "--calibration", "cal9")
check("a calibration victim is refused without an open calibration, even beside its own co-runner run", rc == 4, out)
lanes_py(ENV_MINI, "calibration-open", "--run", "cal9", "--pid", str(os.getpid()), "--ttl", "60", "--regex", "runner")
rc, out = lanes_sh(ENV_MINI, "solo-admit", "job3", "--pid", str(os.getpid()), "--calibration", "cal9")
check("with the calibration open the victim is admitted beside its co-runner lanes (lease records the calibration)", rc == 0 and json.load(open(ROOT + "/solo/job3.lease"))["calibration"] == "cal9", out)
check("the guard lets the calibration's own lease through", lanes_py(ENV_MINI, "guard")[0] == 0)
lanes_sh(ENV_MINI, "solo-release", "job3")
lanes_py(ENV_MINI, "calibration-close")
write(ROOT + "/runs/r1/plan.json", json.dumps({"lane_units": {"1": {}}, "corunner": False}))
os.kill(lane.pid, signal.SIGKILL)
lane.wait()
hog = spawn([sys.executable, "-c", SPIN, "bwhog"])
time.sleep(0.6)
rc, out = lanes_sh(ENV_MINI, "solo-admit", "job4", "--pid", str(os.getpid()))
check("solo-admit is refused while a registered co-runner process (comm bwhog) runs", rc == 4 and "holder=corunner:bwhog(" in out, out)
os.kill(hog.pid, signal.SIGKILL)
hog.wait()
shutil.rmtree(ROOT + "/runs/r1")

# ---------------------------------------------------------------- 4. G5 / K2: the noise sampler records a registered co-runner and still counts an unregistered python
nr = ROOT + "/runs/n1"
write(nr + "/plan.json", json.dumps({"lanes": {"1": [0, 2]}, "lane_units": {"1": {}}, "harness_cpus": [18, 19], "siblings": {"0": [0, 1], "2": [2, 3]}}))
sp = spawn([sys.executable, "-c", SPIN, "bwhog"])
time.sleep(0.5)
lanes_py(ENV_MINI, "noise", "--run-dir", nr, "--every", "1.5", "--once")
rec = json.loads(open(nr + "/noise/lane1.jsonl").read().splitlines()[-1])
check("noise: a bwhog co-runner is recorded in co_runner_cores and is not OTHER-BENCH", rec["co_runner_cores"] >= 0.2 and not any("bwhog" in x for x in rec["other_bench_roots"]), rec)
check("noise: the record carries the lane set and its hash, and the hog shows as proc:bwhogx1", isinstance(rec["lane_set"], list) and "proc:bwhogx1" in rec["lane_set"] and len(rec["lane_set_hash"]) == 12, rec)
os.kill(sp.pid, signal.SIGKILL)
sp.wait()
sp = spawn([sys.executable, "-c", SPIN])
time.sleep(0.5)
lanes_py(ENV_MINI, "noise", "--run-dir", nr, "--every", "1.5", "--once")
rec = json.loads(open(nr + "/noise/lane1.jsonl").read().splitlines()[-1])
check("noise: the same spinner under an unregistered name is still OTHER-BENCH (the strict rule stands)", rec["other_bench_cores"] >= 0.2 and rec["co_runner_cores"] < 0.2, rec)
write(ROOT + "/conf/co_runners.txt", "python3.12\npython3\npython\n")
lanes_py(ENV_MINI, "noise", "--run-dir", nr, "--every", "1.5", "--once")
rec = json.loads(open(nr + "/noise/lane1.jsonl").read().splitlines()[-1])
check("noise: a name added to conf/co_runners.txt becomes a recorded co-runner", rec["co_runner_cores"] >= 0.2, rec)
os.kill(sp.pid, signal.SIGKILL)
sp.wait()
os.remove(ROOT + "/conf/co_runners.txt")

# ---------------------------------------------------------------- 5. G8 / K3: lanes as steady co-runners (--corunner --only --lane-map --rounds, no offset, no scoring)
S2 = T + "/studies/s2"
fake_study(S2)
rc, out = lanes_sh(ENV_MINI, "start", "--study", S2, "--run", "cor1", "--seed", "7", "--until", "now + 10 minutes", "--lanes", "3", "--set", "2", "--only", "2,3", "--lane-map", "2=1,3=2",
                   "--rounds", "2", "--corunner", "--calibration", "calX", "--mem-gb", "1")
plan = json.load(open(ROOT + "/runs/cor1/plan.json")) if os.path.exists(ROOT + "/runs/cor1/plan.json") else {}
check("co-runner start: only lanes 2 and 3 on their cpus, offsets 0, units mapped from set lanes 1 and 2, flagged corunner",
      rc == 0 and plan.get("lanes") == {"2": [4, 6], "3": [8, 10]} and plan.get("offsets") == {"2": 0.0, "3": 0.0} and sorted(plan["lane_units"]["2"]) == ["u_a", "u_c"] and sorted(plan["lane_units"]["3"]) == ["u_b", "u_c"]
      and plan.get("corunner") is True and plan.get("calibration") == "calX" and plan.get("rounds_override") == 2, (out, plan))
check("co-runner run finishes ALLDONE for both lanes", wait_for(lambda: all(os.path.exists(f"{ROOT}/runs/cor1/lane{k}/state.json") and json.load(open(f"{ROOT}/runs/cor1/lane{k}/state.json"))["state"] == "ALLDONE" for k in (2, 3)), 60))
metas = [json.load(open(f)) for f in glob.glob(ROOT + "/runs/cor1/lane*/out/ab/*.meta")]
check("co-runner lanes ran on their own cpus only and nothing was scored", metas and {m["cpus"] for m in metas} == {"4,6", "8,10"} and not glob.glob(ROOT + "/runs/cor1/lane*/out/ab-score.md") and all(m["ncores"] == 2 for m in metas), metas[:1])
rc, out = lanes_sh(ENV_MINI, "start", "--study", S2, "--run", "cor2", "--seed", "7", "--until", "now + 10 minutes", "--lanes", "3", "--set", "2", "--only", "1,9", "--corunner", "--mem-gb", "1")
check("--only with a lane that is not in the profile is refused", rc != 0 and not os.path.exists(ROOT + "/runs/cor2"), out)
wait_for(lambda: not glob.glob("/proc/[0-9]*/cmdline") or True, 0.1)

# ---------------------------------------------------------------- 6. G11: an orphaned arm of a crashed lane is killed
S3 = T + "/studies/s3"
fake_study(S3, rounds=3, sleep="25")
rc, out = lanes_sh(ENV_MINI, "start", "--study", S3, "--run", "orph", "--seed", "3", "--until", "now + 10 minutes", "--lanes", "2", "--set", "2", "--mem-gb", "1")
rd = ROOT + "/runs/orph"
check("orphan test: two lanes started", rc == 0, out)
armed = wait_for(lambda: all(os.path.exists(f"{rd}/lane{k}/arm.pid") for k in (1, 2)), 40)
a2 = int(open(rd + "/lane2/arm.pid").read()) if armed else 0
check("orphan test: lane 2 has an arm running", armed and a2 and os.path.exists(f"/proc/{a2}"), a2)
o2 = int(open(rd + "/lane2/orch.pid").read())
os.kill(o2, signal.SIGKILL)
check("orphan test: the watcher names the dead lane and kills its arm within 20 s",
      wait_for(lambda: os.path.exists(rd + "/watch.log") and "LANE DEAD: lane 2" in open(rd + "/watch.log").read() and "ORPHAN killed: lane 2 arm pid" in open(rd + "/watch.log").read() and not os.path.exists(f"/proc/{a2}"), 20),
      open(rd + "/watch.log").read() if os.path.exists(rd + "/watch.log") else "no watch.log")
o1 = int(open(rd + "/lane1/orch.pid").read())
check("orphan test: lane 1 is untouched and the crash marker exists", os.path.exists(f"/proc/{o1}") and os.path.exists(rd + "/lane2/CRASHED"))
lanes_sh(ENV_MINI, "stop", "orph")
check("orphan test: stop leaves nothing alive", wait_for(lambda: not any(os.path.exists(f"/proc/{p}") for p in (o1, o2)), 20))

# ---------------------------------------------------------------- 7. the LAPTOP profile on the laptop fixture: turbo on is fine, no package gate, lanes on 6,7 and 10,11
S4 = T + "/studies/s4"
fake_study(S4)
rc, out = lanes_sh(ENV_LAP, "start", "--study", S4, "--run", "lap1", "--seed", "5", "--until", "now + 10 minutes", "--lanes", "2", "--set", "2", "--mem-gb", "1")
plan = json.load(open(ROOT + "/runs/lap1/plan.json")) if os.path.exists(ROOT + "/runs/lap1/plan.json") else {}
check("laptop profile: two lanes on 6,7 and 10,11, the idle partners 4,5,8,9, harness 14,15", rc == 0 and plan.get("lanes") == {"1": [6, 7], "2": [10, 11]} and plan.get("idle_siblings") == [4, 5, 8, 9] and plan.get("harness_cpus") == [14, 15], (out, plan))
check("laptop profile: the run finishes with turbo ON (not halted)", wait_for(lambda: all(os.path.exists(f"{ROOT}/runs/lap1/lane{k}/state.json") and json.load(open(f"{ROOT}/runs/lap1/lane{k}/state.json"))["state"] == "ALLDONE" for k in (1, 2)), 60))
metas = [json.load(open(f)) for f in glob.glob(ROOT + "/runs/lap1/lane*/out/ab/*.meta")]
check("laptop profile: meta records no_turbo 0 and the gate disabled (gate_max_c 0, gate_ok true, no wait)", metas and all(m["no_turbo"] == "0" and m["gate_max_c"] == 0 and m["gate_ok"] is True and m["gate_wait_s"] < 1 for m in metas), metas[:1])
rc, out = lanes_sh(ENV_LAP, "start", "--study", S4, "--run", "lap2", "--seed", "5", "--until", "now + 10 minutes", "--lanes", "3", "--set", "2", "--mem-gb", "1")
check("laptop profile: three lanes are refused (the laptop has two compare lanes)", rc != 0 and not os.path.exists(ROOT + "/runs/lap2"), out)

# ---------------------------------------------------------------- 8. laptop_lanes.sh: the Stateloop coordination protocol (nothing is sent, nothing is queued)
LP = T + "/lproc"
write(LP + "/4242/status", "Name:\tchromium\nPPid:\t1\nCpus_allowed_list:\t10-11\n")
write(LP + "/2/status", "Name:\tkthreadd\nPPid:\t0\nCpus_allowed_list:\t0-15\n")
write(LP + "/77/status", "Name:\tkworker/11:1\nPPid:\t2\nCpus_allowed_list:\t11\n")
ENVL = dict(BASE, LANE_PROC=LP, AUDIT_HOLD=T + "/audit-hold", LANE_PROFILE=H + "/profiles/laptop.toml")
rc, out = sh(["bash", H + "/laptop_lanes.sh", "check-cores", "1"], ENVL)
check("laptop_lanes: a foreign process pinned to 10,11 makes check-cores exit 3 with the COORDINATION line (kernel threads ignored)", rc == 3 and "COORDINATION: cores 10,11 busy" in out and "pinned: 4242 chromium" in out and "kworker" not in out, out)
shutil.rmtree(LP + "/4242")
rc, out = sh(["bash", H + "/laptop_lanes.sh", "check-cores", "1"], ENVL)
check("laptop_lanes: with 10,11 free check-cores exits 0", rc == 0 and "COORDINATION: cores 10,11 free" in out, out)
write(LP + "/4242/status", "Name:\tchromium\nPPid:\t1\nCpus_allowed_list:\t10,11\n")
rc, out = sh(["bash", H + "/laptop_lanes.sh", "start", "--study", S4, "--run", "lapx", "--seed", "1", "--until", "now + 10 minutes"], dict(ENVL, LANE_COORD_WAIT_S="1", LANE_SYSROOT=LAPTOP + "/sys"))
check("laptop_lanes start is refused (exit 3) while the audits hold 10,11 and no run folder appears", rc == 3 and not os.path.exists(ROOT + "/runs/lapx"), out)
shutil.rmtree(LP + "/4242")
rc, out = sh(["bash", H + "/laptop_lanes.sh", "hold-status"], ENVL)
check("hold: no file, no active hold", "no active hold" in out, out)
sh(["bash", H + "/laptop_lanes.sh", "hold-on", "2"], ENVL)
rc, out = sh(["bash", H + "/laptop_lanes.sh", "hold-status"], ENVL)
until = int([x for x in open(T + "/audit-hold").read().split() if x.startswith("until=")][0][6:])
check("hold-on writes until=now+2 h and cpus=10,11; hold-status says active", "HOLD ACTIVE" in out and "cpus=10,11" in out and 7100 < until - time.time() < 7300, out)
sh(["bash", H + "/laptop_lanes.sh", "hold-off"], ENVL)
check("hold-off removes it", not os.path.exists(T + "/audit-hold"))
rc, out = sh(["bash", H + "/laptop_lanes.sh", "message", "--from", "2026-11-15 01:00", "--to", "2026-11-15 06:00"], ENVL)
check("message: a PROPOSAL (first line), names the window and PRECHECK_CPUS, and is only printed", out.startswith("PROPOSAL") and "2026-11-15 01:00 to 2026-11-15 06:00" in out and "PRECHECK_CPUS=14,15" in out and "audit-hold" in out, out[:200])
rc, out = sh(["bash", H + "/laptop_lanes.sh", "e4b-lines"], ENVL)
ls_ = [x for x in out.splitlines() if x and not x.startswith("#")]
check("e4b-lines: six queue lines L1..L6 on cores 14,15, L1 is MEASURE 1, L4 (it takes the timed lock) carries after=timed-deciding", len(ls_) == 6 and all("14,15" in x for x in ls_) and sum(x.split(" | ")[1] == "1" for x in ls_) == 1 and ls_[0].split(" | ")[1] == "1" and "after=timed-deciding" in ls_[3], out)
rc, out = sh(["bash", H + "/laptop_lanes.sh", "e3-line", "r1", "/x"], ENVL)
ls_ = [x for x in out.splitlines() if x and not x.startswith("#")]
check("e3-line: one MEASURE 1 line on cores 6,7,10,11, JOB_MEM_GB 8 (the heavy window opens at 01:00 KST), 4 GiB per lane, after=timed-deciding", len(ls_) == 1 and " | 1 | 10 | 8 | 6,7,10,11 | " in ls_[0] and "LANE_MEM_GB=4" in ls_[0] and ls_[0].endswith("after=timed-deciding"), out)
# ---------------------------------------------------------------- DECISIONS #353: the core request of a bulk job (the old light lane's cores 14,15 on the laptop)
rc, out = lanes_py(ENV_LAP, "job-cpus", "--class", "bulk")
check("job-cpus: a bulk job without a core request gets the whole bulk lane of the laptop (12-15)", rc == 0 and out.strip() == "12,13,14,15", out)
rc, out = lanes_py(ENV_LAP, "job-cpus", "--class", "bulk", "--cores", "14,15")
check("job-cpus: the core request 14,15 (dry runs and checks, CORES.md) is granted", rc == 0 and out.strip() == "14,15", out)
for cores in ("4,5", "14,15,16", "0-3"):
    rc, out = lanes_py(ENV_LAP, "job-cpus", "--class", "bulk", "--cores", cores)
    check(f"job-cpus: the core request {cores} (outside the bulk lane) is refused with exit 4", rc == 4 and "reason=cores-outside-lane" in out, (rc, out))
rc, out = lanes_py(ENV_LAP, "job-cpus", "--class", "bulk", "--cores", "x")
check("job-cpus: an unreadable core request is refused", rc == 4 and "reason=cores-unreadable" in out, (rc, out))
rc, out = lanes_py(ENV_LAP, "job-cpus", "--class", "bulk", "--cores", "")
check("job-cpus: an empty core request is refused", rc == 4 and "reason=cores-empty" in out, (rc, out))
rc, out = lanes_py(ENV_LAP, "job-cpus", "--class", "solo")
check("job-cpus: the laptop has no solo class", rc == 4 and "reason=class-absent" in out, (rc, out))
rc, out = lanes_py(ENV_MINI, "job-cpus", "--class", "solo")
check("job-cpus: a solo job on the mini gets all P threads 0-11", rc == 0 and out.strip() == ",".join(str(c) for c in range(12)), out)
rc, out = lanes_py(ENV_MINI, "job-cpus", "--class", "solo", "--cores", "0,2")
check("job-cpus: a solo job takes no core request (it owns the host)", rc == 4 and "reason=cores-not-requestable" in out, (rc, out))
rc, out = lanes_py(ENV_MINI, "job-cpus", "--class", "bulk", "--cores", "12,13")
check("job-cpus: the mini's bulk job may ask for 12,13", rc == 0 and out.strip() == "12,13", out)
rc, out = lanes_py(ENV_MINI, "job-cpus", "--class", "bulk", "--cores", "18")
check("job-cpus: the mini's sys core 18 is not in the bulk lane (refused)", rc == 4 and "reason=cores-outside-lane" in out, (rc, out))
for cls, why in (("sys", "class-not-requestable"), ("compare", "class-placed-by-the-lane-plan")):
    rc, out = lanes_py(ENV_MINI, "job-cpus", "--class", cls)
    check(f"job-cpus: class {cls} is not requestable ({why})", rc == 4 and f"reason={why}" in out, (rc, out))
rc, out = sh(["bash", H + "/laptop_lanes.sh", "e4b-lines"], dict(ENVL, E4B_CORES="4,5"))
check("e4b-lines: a core request outside the bulk lane stops the line generator (exit 4, no line printed)", rc == 4 and "core request refused" in out and "lane-qual-e4b" not in out, (rc, out))
for f in ("lanes.sh", "laptop_lanes.sh", "remote.sh"):
    check(f"bash -n {f}", subprocess.run(["bash", "-n", H + "/" + f]).returncode == 0)

for p in KIDS:
    try:
        os.kill(p.pid, signal.SIGKILL)
    except OSError:
        pass
left = [d for d in glob.glob("/proc/[0-9]*/cmdline") if "run_one.sh" in open(d, errors="ignore").read() and T in open(d, errors="ignore").read()]
check("no fake process is left at the end", not left, left)
print(f"\n{len(PASS)} passed, {len(FAIL)} failed")
sys.exit(1 if FAIL else 0)
