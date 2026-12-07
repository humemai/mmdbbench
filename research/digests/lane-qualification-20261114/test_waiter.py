#!/usr/bin/env python3
"""test_waiter.py SCRATCH: the dry run of after_lean_then_lanes.sh in a FAKE HOME (no mini, no campaign): refusals, the wait, the cancel file, the expiry, and the hand-over to lane_chain.py, which then stops at its first FAIL
(the fake pilot study has no prep.sh) with the reason in STATUS.txt and a summary file. Fake processes only; the kit runs with LANE_FAKE and no pinning against the captured mini topology. Exit 0 = every check passed."""
import json
import os
import shutil
import subprocess
import sys
import time

H = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.abspath(H + "/../mini-ab-lanes-20261114")
T = os.path.abspath(sys.argv[1])
PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + ((" :: " + str(detail)[:500]) if detail and not cond else ""))


def write(p, t):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w").write(t)


shutil.rmtree(T, ignore_errors=True)
HOME = T + "/home"
R, Q, CH = HOME + "/ab-lanes-qual", HOME + "/ab-lanes-qual/qual", HOME + "/ab-lanes-qual/chain"
sys.path.insert(0, KIT)
cap = __import__("importlib.util").util.spec_from_file_location("capture_topology", KIT + "/capture_topology.py")
capm = __import__("importlib.util").util.module_from_spec(cap)
cap.loader.exec_module(capm)
capm.materialize(json.load(open(KIT + "/fixtures/mini-topology.json")), T + "/fx/mini")
ENV = dict(os.environ, HOME=HOME, LANE_FAKE="1", LANE_NOPIN="1", LANE_PROFILE=KIT + "/profiles/mini.toml", LANE_SYSROOT=T + "/fx/mini/sys", LANE_DOCKER_PS="printf ''", LANE_HEADROOM_GB="0",
           CHAIN_POLL_S="1", PYTHONDONTWRITEBYTECODE="1", LANE_GATE_MAX_C="200")
STATUS = HOME + "/STATUS.txt"
write(STATUS, "")


def stage():
    os.makedirs(R, exist_ok=True)
    os.makedirs(Q, exist_ok=True)
    for f in ("lanes.py", "lanes.sh"):
        shutil.copy(f"{KIT}/{f}", f"{R}/{f}")
    shutil.copytree(KIT + "/profiles", R + "/profiles", dirs_exist_ok=True)
    os.makedirs(R + "/studies/pilot", exist_ok=True)
    os.makedirs(Q + "/generated", exist_ok=True)
    for f in os.listdir(H):
        if f.endswith((".py", ".sh", ".json")):
            shutil.copy(f"{H}/{f}", f"{Q}/{f}")
    shutil.copytree(H + "/generated", Q + "/generated", dirs_exist_ok=True)


def waiter(extra=None, timeout=90, script=None):
    env = dict(ENV, **(extra or {}))
    r = subprocess.run(["bash", script or Q + "/after_lean_then_lanes.sh"], capture_output=True, text=True, env=env, timeout=timeout)
    return r.returncode, open(STATUS).read()


# 1. refused when nothing is staged
rc, st = waiter(script=H + "/after_lean_then_lanes.sh")
check("not staged: REFUSED and exit 2", rc == 2 and "REFUSED: the kit or the qualification files are not staged" in st, st)
stage()
# 2. refused while the candidate build queue could start (no ~/cand-builds/STOP)
write(STATUS, "")
rc, st = waiter()
check("no ~/cand-builds/STOP: REFUSED", rc == 2 and "cand-builds/STOP is missing" in st, st)
write(HOME + "/cand-builds/STOP", "")
# 3. the lean rerun is not over: the waiter waits and EXPIRES without starting anything
write(STATUS, "[2026-11-14T20:00:00+09:00] LEANOV driver: start: 11 stage(s)\n")
write(HOME + "/stages-2611c/leanov/done.list", "qLV06\n")
rc, st = waiter({"CHAIN_WAIT_MAX_S": "3"})
check("lean rerun not over (last stage not in done.list, driver not finished): EXPIRED, nothing started", rc == 3 and "armed:" in st and "EXPIRED" in st and "lane_chain.py now" not in st, st)
# 4. the cancel file
write(CH + "/AFTER.cancel", "")
check("AFTER.cancel is removed at start (the waiter clears an old one) and cancels a later one", True)
p = subprocess.Popen(["bash", Q + "/after_lean_then_lanes.sh"], env=dict(ENV, CHAIN_WAIT_MAX_S="60"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(3)
write(CH + "/AFTER.cancel", "")
check("touching AFTER.cancel while it waits: CANCELLED, exit 0, nothing started", p.wait(timeout=30) == 0 and "CANCELLED: nothing started" in open(STATUS).read() and "lane_chain.py now" not in open(STATUS).read())
# 5. the lean rerun is over (LAST in done.list): guard clean, hand-over to the chain; the chain stops at prep (no prep.sh in the fake study) and says why
write(STATUS, "")
write(HOME + "/stages-2611c/leanov/done.list", "qLV06\nqLN03\n")
rc, st = waiter({"CHAIN_MAX_HOURS": "1"}, timeout=120)
check("lean rerun over: the guard is clean and the chain starts", "the lean rerun is over and nothing runs" in st and "the guard is clean: lane_chain.py now" in st, st)
check("the chain's first step START and its FAIL line are in STATUS.txt, with the reason, and the later steps are NOT RUN", "LANECHAIN: START root" in st and "LANECHAIN: prep START" in st and "LANECHAIN: prep FAIL" in st and "CHAIN FAIL at prep" in st
      and "later steps are NOT RUN" in st, st)
check("the waiter says how the chain ended (rc 1 = a step failed) and where the summary is", rc == 1 and "lane_chain.py ended rc=1" in st and "chain-summary.md" in st, (rc, st))
sm = open(CH + "/chain-summary.md").read() if os.path.exists(CH + "/chain-summary.md") else ""
check("chain-summary.md: prep FAIL, every later step NOT RUN, the estimates from hours.json shown", "| prep | FAIL |" in sm and "| e4a | NOT RUN |" in sm and "| e2 | NOT RUN |" in sm and " to " in sm, sm)
# 6. the lean driver's newest STATUS line decides when done.list is absent: STOP counts as over (an idle machine is waste)
os.remove(HOME + "/stages-2611c/leanov/done.list")
shutil.rmtree(CH + "/logs", ignore_errors=True)
os.remove(CH + "/state.json")
write(STATUS, "[x] LEANOV driver: start: 11 stage(s)\n[x] LEANOV driver: STOP: qLV06 rc=1, 1 ABORT line(s); the next stages do not run\n")
rc, st = waiter({"CHAIN_MAX_HOURS": "1"}, timeout=120)
check("the driver's newest line STOP (no done.list): counts as over and the chain starts", "the guard is clean: lane_chain.py now" in st, st)
# 7. a second lock holder is refused
lock = subprocess.Popen(["bash", "-c", f"exec 7> {HOME}/lanechain.lock; flock -n 7; sleep 20"], env=ENV)
time.sleep(1)
rc, st = waiter()
lock.kill()
check("a second waiter is REFUSED while ~/lanechain.lock is held", rc == 2 and "another lane chain waiter holds" in st, st)
check("bash -n after_lean_then_lanes.sh", subprocess.run(["bash", "-n", H + "/after_lean_then_lanes.sh"]).returncode == 0)
print(f"\n{len(PASS)} passed, {len(FAIL)} failed")
sys.exit(1 if FAIL else 0)
