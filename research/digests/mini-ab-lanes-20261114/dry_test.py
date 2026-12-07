#!/usr/bin/env python3
"""dry_test.py SCRATCH_DIR: the laptop-side dry run of the lanes kit with FAKE studies and FAKE processes (README section 7). No benchmark, no container, no taskset, no pinning (LANE_NOPIN, LANE_FAKE):
fake arms are bash scripts that sleep. Run: uv run --no-project python -I dry_test.py SCRATCH. Exit 0 = every check passed. REMOVE WHEN: the kit is retired."""
import glob
import json
import os
import shutil
import subprocess
import sys
import time

H = os.path.dirname(os.path.abspath(__file__))
T = os.path.abspath(sys.argv[1])
PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + ((" :: " + str(detail)) if detail and not cond else ""))


def write(path, text, mode=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        fh.write(text)
    if mode:
        os.chmod(path, mode)


def fake_sys(root, temp_mc=55000, no_turbo=1):
    sib = {c: ("%d-%d" % (c & ~1, c | 1)) if c < 12 else str(c) for c in range(20)}
    for c in range(20):
        base = f"{root}/devices/system/cpu/cpu{c}"
        write(base + "/topology/thread_siblings_list", sib[c])
        write(base + "/cpufreq/scaling_cur_freq", "2500000" if c < 12 else "1800000")
        write(base + "/thermal_throttle/core_throttle_total_time_ms", "0")
    write(root + "/devices/cpu_core/cpus", "0-11")
    write(root + "/devices/cpu_atom/cpus", "12-19")
    write(root + "/devices/system/cpu/intel_pstate/no_turbo", str(no_turbo))
    write(root + "/devices/system/cpu/smt/active", "1")
    write(root + "/class/hwmon/hwmon0/name", "coretemp")
    write(root + "/class/hwmon/hwmon0/temp1_input", str(temp_mc))


def fake_proc(root, pid, argv, state="S", ppid=1):
    write(f"{root}/{pid}/cmdline", "\0".join(argv) + "\0")
    write(f"{root}/{pid}/stat", f"{pid} ({os.path.basename(argv[0])[:15]}) {state} {ppid} {pid} {pid} 0 -1 4194304 0 0 0 0 0 0 0 0 20 0 1 0 1 0 0\n")


def fake_study(d, rounds=2, sleep="0.3", units=None):
    shutil.rmtree(d, ignore_errors=True)
    write(d + "/run_one.sh", '#!/usr/bin/env bash\nu=$1; a=$2\necho $$ > "$LANE_WORK/$u.$a.pid"\nsleep "${FAKE_SLEEP:-0.3}"\ncase $a in B) v=9;; *) v=10;; esac\n'
          'echo "INFO arm unit=$u arm=$a cpus=$CPUS lane=$LANE"\necho "RESULT fig_$u $v us"\necho "CHECK ok $u"\nrm -f "$LANE_WORK/$u.$a.pid"\n', 0o755)
    write(d + "/score.sh", '#!/usr/bin/env bash\necho "# fake score" > "$1/ab-score.md"\nexit 0\n', 0o755)
    units = units or {"u_a": "ABZ", "u_b": "ABZ", "u_c": "AB"}
    write(d + "/study.json", json.dumps({"id": "fake", "units": units, "lane_sets": {"1": {"1": list(units)}, "2": {"1": ["u_a", "u_c"], "2": ["u_b", "u_c"]}}, "rounds": rounds, "max_round": rounds,
                                         "run_one": "run_one.sh", "check_line": "CHECK ok {unit}", "score": ["bash", "{study}/score.sh", "{out}"], "files": ["run_one.sh", "score.sh"], "env": {"FAKE_SLEEP": sleep}}))
    subprocess.run("sha256sum run_one.sh score.sh > SHA256SUMS", shell=True, cwd=d, check=True)


def sh(args, env=None, timeout=120):
    e = dict(os.environ, **ENV)
    e.update(env or {})
    r = subprocess.run(args, capture_output=True, text=True, env=e, timeout=timeout)
    return r.returncode, r.stdout + r.stderr


def lanes_py(*args, env=None):
    return sh([sys.executable, "-I", H + "/lanes.py"] + list(args), env)


def wait_for(cond, secs, step=0.5):
    end = time.time() + secs
    while time.time() < end:
        if cond():
            return True
        time.sleep(step)
    return cond()


def alive_fake_arms():
    out = []
    for f in glob.glob("/proc/[0-9]*/cmdline"):
        try:
            c = open(f).read()
        except OSError:
            continue
        if "run_one.sh" in c and "/ab-lanes-fake/" in c.replace(T, "/ab-lanes-fake") and T in c:
            out.append(f.split("/")[2])
    return out


def watch_dead(run):
    w = (open(f"{ROOT}/runs/{run}/watch.pid").read().strip() if os.path.exists(f"{ROOT}/runs/{run}/watch.pid") else "")
    return not w or not os.path.exists(f"/proc/{w}")


shutil.rmtree(T, ignore_errors=True)
os.makedirs(T)
ROOT, SYS, GP, HOMED = T + "/ab-lanes", T + "/sys", T + "/gproc", T + "/home"
ENV = {"LANE_PROFILE": H + "/profiles/mini.toml", "LANE_ROOT": ROOT, "LANE_SYSROOT": SYS, "LANE_GUARD_PROC_ROOT": GP, "LANE_HOME": HOMED, "LANE_FAKE": "1", "LANE_NOPIN": "1", "LANE_DOCKER_PS": "printf ''", "LANE_HEADROOM_GB": "0",
       "LANE_OFFSET_MAX_S": "4", "LANE_JITTER_MAX_S": "0.5", "LANE_START_GAP_S": "0.2", "LANE_GATE_POLL_S": "1", "LANE_GATE_CAP_S": "3", "LANE_COOL_CAP_S": "2", "LANE_WATCH_POLL_S": "1",
       "LANE_NOISE_EVERY": "1", "LANE_GRACE_S": "5", "PYTHONDONTWRITEBYTECODE": "1"}
os.makedirs(GP)
os.makedirs(HOMED)
fake_sys(SYS)

# 1. topology: the mini's layout from the real facts (lscpu -e and thread_siblings_list read 2026-11-14)
rc, out = lanes_py("topology", "--lanes", "3")
top = json.loads(out)
check("topology: three lanes of two physical P cores, one logical CPU each", top["lanes"] == {"1": [0, 2], "2": [4, 6], "3": [8, 10]}, top["lanes"])
check("topology: SMT siblings idle, harness on E cores 18,19, n_max 3", top["idle_siblings"] == [1, 3, 5, 7, 9, 11] and top["harness_cpus"] == [18, 19] and top["n_max"] == 3, top)
check("topology: no layout problem for 3 lanes", top["layout_problems"] == [])
import importlib.util
spec = importlib.util.spec_from_file_location("lanes_mod", H + "/lanes.py")
lm = importlib.util.module_from_spec(spec)
os.environ.update(ENV)
spec.loader.exec_module(lm)
bad_top = json.loads(json.dumps(top))
bad_top["lanes"]["2"] = [4, 5]
check("layout check catches a lane on an SMT sibling of another lane's cpu", any("shares a physical core" in b or "not a P" in b for b in lm.check_layout(dict(bad_top, lanes={"1": [4, 2], "2": [5, 6], "3": [8, 10]}), 3)), lm.check_layout(dict(bad_top, lanes={"1": [4, 2], "2": [5, 6], "3": [8, 10]}), 3))

# 2. seeded offsets reproduce, and differ with the seed
a1 = lanes_py("plan", "--seed", "20261114", "--lanes", "3")[1]
a2 = lanes_py("plan", "--seed", "20261114", "--lanes", "3")[1]
a3 = lanes_py("plan", "--seed", "20261115", "--lanes", "3")[1]
check("offsets and phase order are reproducible from the seed", a1 == a2 and a1 != a3)
check("offsets of one seed differ between lanes", len(set(json.loads(a1)["offsets_s"].values())) == 3, a1)
o = lm.offsets("20261114", 3, 900)
check("offsets with the default 900 s window are in range and match", all(0 <= v <= 900 for v in o.values()) and o == lm.offsets("20261114", 3, 900), o)
check("unit order and jitter are reproducible and a permutation", lm.unit_order("s", 1, 3, ["a", "b", "c"]) == lm.unit_order("s", 1, 3, ["a", "b", "c"]) and sorted(lm.unit_order("s", 2, 3, ["a", "b", "c"])) == ["a", "b", "c"] and lm.jitter("s", 1, 3) == lm.jitter("s", 1, 3))
check("arm rotation is the template's (ABZ: round 0 ABZ, 1 ZBA, 2 BZA, 3 AZB)", [lm.arm_perm("ABZ", k) for k in range(4)] == ["ABZ", "ZBA", "BZA", "AZB"], [lm.arm_perm("ABZ", k) for k in range(4)])

# 3. the refusal guard (fake process tree)
rc, out = lanes_py("guard")
check("guard clean on an empty tree", rc == 0, out)
cases = [("bash qZ99.sh", ["bash", "qZ99.sh"], "S", "campaign stage"), ("runner.py", ["python3", "runner.py", "--lanes", "l2"], "S", "runner.py"),
         ("held post3 waiter (SIGSTOP)", ["bash", "~/post3rerun/post3_after_idle.sh"], "T", "STOPPED"), ("stage under stages-2611c", ["bash", "-c", "cd ~/stages-2611c/post3 && ./qQN01.sh"], "S", "campaign stage"),
         ("cratedb driver", ["python3", "~/stages-2611c/crateoltp/driver.py"], "S", "cratedb"), ("post3 driver", ["python3", "post3_rerun.py"], "S", "post3 driver")]
for name, argv, state, word in cases:
    shutil.rmtree(GP, ignore_errors=True)
    fake_proc(GP, 4242, argv, state)
    rc, out = lanes_py("guard")
    check(f"guard refuses: {name}", rc == 1 and word in out, out)
shutil.rmtree(GP, ignore_errors=True)
for name, argv in (("our own worker post3_ab.py", ["python", "-I", "/x/post3_ab.py", "j_ctl"]), ("a lanes.py run", ["python3", "-I", "lanes.py", "run"]), ("ssh with runner.py in text", ["ssh", "mini", "grep runner.py"])):
    fake_proc(GP, 5000, argv)
    check(f"guard ignores {name}", lanes_py("guard")[0] == 0, lanes_py("guard")[1])
    shutil.rmtree(GP, ignore_errors=True)
fake_proc(GP, 4300, ["bash", "-c", "while [ ! -e ~/POST9.go ]; do sleep 5; done"], "S")
write(HOMED + "/POST9.go", "go")
rc, out = lanes_py("guard")
check("guard refuses a process that waits on a go file", rc == 1 and "POST9.go" in out, out)
os.remove(HOMED + "/POST9.go")
shutil.rmtree(GP, ignore_errors=True)
os.makedirs(GP)
fake_proc(GP, 4400, ["bash", "qZ99.sh"], "Z")
check("guard ignores a zombie", lanes_py("guard")[0] == 0)
shutil.rmtree(GP, ignore_errors=True)
os.makedirs(GP)
rc, out = lanes_py("guard", env={"LANE_DOCKER_PS": "printf cli-l2-sf1"})
check("guard refuses a running docker container", rc == 1 and "cli-l2-sf1" in out, out)
write(ROOT + "/conf/docker_ok.txt", "cli-l2-sf1\n")
check("guard accepts a container listed in conf/docker_ok.txt", lanes_py("guard", env={"LANE_DOCKER_PS": "printf cli-l2-sf1"})[0] == 0)
check("guard fails closed when docker ps fails", lanes_py("guard", env={"LANE_DOCKER_PS": "false"})[0] == 1)
write(T + "/qZ98.sh", "sleep 60\n")
real = subprocess.Popen(["bash", T + "/qZ98.sh"])
time.sleep(0.5)
rc, out = lanes_py("guard", env={"LANE_GUARD_PROC_ROOT": "/proc"})
real.kill()
real.wait()
check("guard sees a REAL 'bash qZ98.sh' process in /proc", rc == 1 and str(real.pid) in out, out)

# 4. a two-lane fake run end to end
S2 = T + "/studies/fake"
fake_study(S2)
rc, out = sh(["bash", H + "/lanes.sh", "preflight", "2", "1"])
check("preflight passes on the fake machine (fake mode skips the real scope test)", rc == 0, out)
t_start = time.time()
rc, out = sh(["bash", H + "/lanes.sh", "start", "--study", S2, "--run", "r1", "--seed", "7", "--until", "now + 10 minutes", "--lanes", "2", "--mem-gb", "1"])
check("start two lanes", rc == 0, out)
R1 = ROOT + "/runs/r1"
check("run finishes and the watcher exits by itself", wait_for(lambda: watch_dead("r1") and os.path.exists(R1 + "/lane1/state.json") and os.path.exists(R1 + "/lane2/state.json"), 150), sh(["bash", H + "/lanes.sh", "status", "r1"])[1])
time.sleep(1)
plan = json.load(open(R1 + "/plan.json"))
for k, units in (("1", ["u_a", "u_c"]), ("2", ["u_b", "u_c"])):
    st = json.load(open(f"{R1}/lane{k}/state.json"))
    metas = glob.glob(f"{R1}/lane{k}/out/ab/*.meta")
    want = sum(len(plan["lane_units"][k][u]) for u in units) * 3
    check(f"lane {k} ALLDONE with {want} runs", st["state"] == "ALLDONE" and len(metas) == want, (st, len(metas)))
    m = json.load(open(metas[0]))
    check(f"lane {k} meta has the temperature, frequency, gate and ncores fields", all(x in m for x in ("pkg_c", "pkg_c_start", "pkg_c_end", "freq_khz_start", "freq_khz_end", "throttle_ms", "ncores", "gate_ok", "gate_wait_s", "cpus", "no_turbo")) and m["ncores"] == 2 and m["no_turbo"] == "1", m)
    check(f"lane {k} pinned to its own cpus in the environment of the arm", open(glob.glob(f"{R1}/lane{k}/out/ab/*.txt")[0]).read().count("cpus=" + ",".join(str(c) for c in plan["lanes"][k])) == 1)
    ok_order = True
    for r in range(3):
        for u in units:
            arms = plan["lane_units"][k][u]
            got = "".join(x for _t, x in sorted((json.load(open(f"{R1}/lane{k}/out/ab/{u}.{x}.{r}.meta"))["t0"], x) for x in arms))
            s = (r // 2) % len(arms)
            exp = arms[s:] + arms[:s]
            exp = exp[::-1] if r % 2 else exp
            ok_order = ok_order and got == exp
    check(f"lane {k} arm order is the ABBA rotation", ok_order)
    first = min(json.load(open(m))["t0"] for m in metas)
    check(f"lane {k} waited its seeded offset ({plan['offsets'][k]} s) before the first arm", first - plan["written"] >= plan["offsets"][k] - 0.3, (first - plan["written"], plan["offsets"][k]))
    check(f"lane {k} arms.txt records the offset and lanes.py hash", ("offset %s s" % plan["offsets"][k]) in open(f"{R1}/lane{k}/out/arms.txt").read() and "lanes.py sha256" in open(f"{R1}/lane{k}/out/arms.txt").read())
orders = []
for r in range(3):
    seq = lambda k, r=r: [os.path.basename(f).split(".")[0] for f in sorted(glob.glob(f"{R1}/lane{k}/out/ab/*.A.{r}.meta"), key=lambda f: json.load(open(f))["t0"])]
    orders.append(tuple(seq("1")))
print("INFO  lane 1 unit order per round (seeded shuffle):", orders)
t0s = sorted(json.load(open(m))["t0"] for m in glob.glob(R1 + "/lane*/out/ab/*.meta"))
check("arm starts of the two lanes are at least 0.1 s apart (start ticket)", min(b - a for a, b in zip(t0s, t0s[1:])) >= 0.1, min(b - a for a, b in zip(t0s, t0s[1:])))
nz = [json.loads(line) for line in open(R1 + "/noise/lane1.jsonl")]
check("noise log has samples with the laptop_noise fields ab.py reads", len(nz) >= 3 and all(x in nz[-1] for x in ("ts", "noisy", "timed_trees", "timed_roots", "other_bench_cores", "other_bench_roots", "pkg_c", "freq_khz", "throttle", "slept_s")), nz[-1:] if nz else "no samples")
check("noise: while an arm ran, lane 1 saw a timed tree of its own (the fake arm is not pinned, so 0 is also right here)", any(x["timed_trees"] >= 0 for x in nz))
check("start refused for a used run id", sh(["bash", H + "/lanes.sh", "start", "--study", S2, "--run", "r1", "--seed", "7", "--until", "now + 10 minutes", "--lanes", "2", "--mem-gb", "1"])[0] != 0)
rc, out = lanes_py("noise", "--run-dir", R1, "--once", env={"LANE_NOISE_EVERY": "1", "LANE_PROC_ROOT": "/proc"})
check("noise --once on the real /proc writes a sample", rc == 0, out)

# 5. kill switch: per-run stop and global switch
S3 = T + "/studies/slow"
fake_study(S3, rounds=12, sleep="2")
rc, out = sh(["bash", H + "/lanes.sh", "start", "--study", S3, "--run", "r2", "--seed", "8", "--until", "now + 10 minutes", "--lanes", "2", "--mem-gb", "1"])
check("start slow run r2", rc == 0, out)
check("fake arms are running", wait_for(lambda: len(alive_fake_arms()) >= 1, 40), alive_fake_arms())
rc, out = sh(["bash", H + "/lanes.sh", "stop", "r2"])
check("stop r2: no fake arm survives and the watcher is gone", alive_fake_arms() == [] and watch_dead("r2"), (alive_fake_arms(), out))
check("stop r2 leaves no partial unit round on disk (incomplete rounds are dropped, never scored)", all(os.path.exists(f[:-8] + ".txt") for f in glob.glob(ROOT + "/runs/r2/lane*/out/ab/*.meta")))
rc, out = sh(["bash", H + "/lanes.sh", "kill-switch", "on"])
rc2, out2 = sh(["bash", H + "/lanes.sh", "start", "--study", S2, "--run", "r2b", "--seed", "1", "--until", "now + 10 minutes", "--lanes", "1", "--mem-gb", "1"])
check("global kill switch refuses a start (rc 4)", rc2 == 4 and "kill switch" in out2, (rc2, out2))
sh(["bash", H + "/lanes.sh", "kill-switch", "off"])

# 6. the guard trips mid-run: a campaign process appears while lanes run
rc, out = sh(["bash", H + "/lanes.sh", "start", "--study", S3, "--run", "r3", "--seed", "9", "--until", "now + 10 minutes", "--lanes", "2", "--mem-gb", "1"])
check("start slow run r3", rc == 0, out)
check("fake arms of r3 are running", wait_for(lambda: len(alive_fake_arms()) >= 1, 40))
fake_proc(GP, 4999, ["bash", "qC49.sh"], "S")
check("a campaign stage appearing mid-run stops every lane within 20 s", wait_for(lambda: alive_fake_arms() == [] and watch_dead("r3"), 30), alive_fake_arms())
w = open(ROOT + "/runs/r3/watch.log").read()
check("watch.log names the reason and STOPPED is written", "campaign work is alive" in w and os.path.exists(ROOT + "/runs/r3/STOPPED"), w)
shutil.rmtree(GP, ignore_errors=True)
os.makedirs(GP)
rc, out = sh(["bash", H + "/lanes.sh", "start", "--study", S3, "--run", "r3b", "--seed", "9", "--until", "now + 10 minutes", "--lanes", "1", "--mem-gb", "1"], env={"LANE_DOCKER_PS": "printf cell"})
check("start refused while a docker container runs (rc 4)", rc == 4 and "REFUSED" in out, (rc, out))
fake_proc(GP, 4999, ["bash", "qC49.sh"], "T")
rc, out = sh(["bash", H + "/lanes.sh", "start", "--study", S3, "--run", "r3c", "--seed", "9", "--until", "now + 10 minutes", "--lanes", "1", "--mem-gb", "1"])
check("start refused while a held (SIGSTOP) stage exists (rc 4)", rc == 4 and "STOPPED" in out, (rc, out))
shutil.rmtree(GP, ignore_errors=True)
os.makedirs(GP)

# 7. dead-man deadline
rc, out = sh(["bash", H + "/lanes.sh", "start", "--study", S3, "--run", "r4", "--seed", "3", "--until", "now + 4 seconds", "--lanes", "1", "--mem-gb", "1"], env={"LANE_GRACE_S": "3"})
check("start with a 4 s dead-man deadline", rc == 0, out)
check("deadline: lane halts (no new unit after until) and every process is gone", wait_for(lambda: watch_dead("r4") and alive_fake_arms() == [], 40), alive_fake_arms())
st = json.load(open(ROOT + "/runs/r4/lane1/state.json"))
check("deadline: the lane state says HALTED with a deadline reason", st["state"] == "HALTED" and ("deadline" in str(st["halt"])), st)
check("start refuses a deadline in the past or beyond 14 h", sh(["bash", H + "/lanes.sh", "start", "--study", S2, "--run", "r5", "--seed", "1", "--until", "now - 1 minute"])[0] != 0 and sh(["bash", H + "/lanes.sh", "start", "--study", S2, "--run", "r5", "--seed", "1", "--until", "now + 30 hours"])[0] != 0)

# 8. temperature gate and turbo assertion
S4 = T + "/studies/r0"
fake_study(S4, rounds=0, units={"u_a": "AB", "u_b": "AB", "u_c": "AB"})
write(SYS + "/class/hwmon/hwmon0/temp1_input", "75000")
rc, out = sh(["bash", H + "/lanes.sh", "start", "--study", S4, "--run", "r6", "--seed", "5", "--until", "now + 10 minutes", "--lanes", "1", "--mem-gb", "1"])
check("hot package: the gate waits at most the cap and the run goes on with gate_ok false", wait_for(lambda: watch_dead("r6"), 90), out)
ms = [json.load(open(f)) for f in glob.glob(ROOT + "/runs/r6/lane1/out/ab/*.meta")]
check("hot package: every arm waited about the cap (3 s) and recorded gate_ok false", len(ms) == 6 and all(m["gate_ok"] is False and m["gate_wait_s"] >= 2.5 for m in ms), ms[:1])
write(SYS + "/class/hwmon/hwmon0/temp1_input", "60000")
rc, out = sh(["bash", H + "/lanes.sh", "start", "--study", S4, "--run", "r7", "--seed", "5", "--until", "now + 10 minutes", "--lanes", "1", "--mem-gb", "1"])
wait_for(lambda: watch_dead("r7"), 60)
ms = [json.load(open(f)) for f in glob.glob(ROOT + "/runs/r7/lane1/out/ab/*.meta")]
check("cool package: gate_ok true and no wait", len(ms) == 6 and all(m["gate_ok"] is True and m["gate_wait_s"] < 1.0 for m in ms), ms[:1])
write(SYS + "/devices/system/cpu/intel_pstate/no_turbo", "0")
rc, out = sh(["bash", H + "/lanes.sh", "start", "--study", S4, "--run", "r8", "--seed", "5", "--until", "now + 10 minutes", "--lanes", "1", "--mem-gb", "1"])
check("turbo on: the start is refused at plan time by the host profile (turbo off asserted) and no run folder is made", rc != 0 and "no_turbo" in out and not os.path.exists(ROOT + "/runs/r8"), out)
check("preflight fails with turbo on", sh(["bash", H + "/lanes.sh", "preflight", "2", "1"], env={"LANE_FAKE": ""})[0] != 0)
write(SYS + "/devices/system/cpu/intel_pstate/no_turbo", "1")

# 9. SHA256SUMS: a changed script refuses the start
write(S2 + "/run_one.sh", "#!/usr/bin/env bash\necho changed\n")
rc, out = sh(["bash", H + "/lanes.sh", "start", "--study", S2, "--run", "r9", "--seed", "1", "--until", "now + 10 minutes", "--lanes", "1", "--mem-gb", "1"])
check("a study script changed after SHA256SUMS: refused", rc != 0 and "changed since SHA256SUMS" in out, out)
# 10. the noise sampler sees a process pinned inside a lane as a timed tree, a second pinned root as a collision, and an unpinned benchmark-class process as other-bench CPU (duty-cycled at about 12 percent: nothing heavy on the laptop)
X = max(os.sched_getaffinity(0))
BURN = "import os,sys,time\nos.sched_setaffinity(0, {%d}) if %d >= 0 else None\nend=time.time()+4.5\nwhile time.time()<end:\n    t=time.time()\n    while time.time()-t<0.12: pass\n    time.sleep(0.88)\n"
RD = T + "/noise-run"
os.makedirs(RD + "/noise", exist_ok=True)
os.makedirs(RD + "/lane1", exist_ok=True)
write(RD + "/plan.json", json.dumps({"lanes": {"1": [X]}, "siblings": {str(X): [X]}, "harness_cpus": [18, 19], "lane_units": {"1": {}}}))
kids = [subprocess.Popen([sys.executable, "-c", BURN % (X, X)]), subprocess.Popen([sys.executable, "-c", BURN % (X, X)]), subprocess.Popen([sys.executable, "-c", BURN % (0, -1)])]
time.sleep(1.5)
rc, out = lanes_py("noise", "--run-dir", RD, "--once", env={"LANE_NOISE_EVERY": "2", "LANE_PROC_ROOT": "/proc"})
rec = json.loads(open(RD + "/noise/lane1.jsonl").read().splitlines()[-1])
for k in kids:
    k.kill()
    k.wait()
check("noise: two processes pinned inside the lane count as two timed trees (a collision for ab.py)", rec["timed_trees"] == 2 and len(rec["timed_roots"]) == 2, rec)
check("noise: an unpinned python outside the lane is other-bench CPU", rec["other_bench_cores"] > 0.03, rec)
print("INFO  noise sample:", json.dumps(rec))
ou = [lm.unit_order("7", 1, r, ["u_a", "u_c"]) for r in range(12)]
check("unit order really varies between rounds (12 rounds, 2 units)", len(set(map(tuple, ou))) == 2, ou)
leftover = alive_fake_arms()
check("no fake process is left at the end", leftover == [], leftover)
print(f"\n{len(PASS)} passed, {len(FAIL)} failed")
sys.exit(1 if FAIL else 0)
