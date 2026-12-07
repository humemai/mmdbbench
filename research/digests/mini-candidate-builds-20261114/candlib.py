#!/usr/bin/env python3
"""candlib.py: helpers of cand.sh (the mini candidate-build kit, README.md here). Run as `python3 -I candlib.py SUBCOMMAND ...`.
REMOVE WHEN: the post4 candidates are released (or the mini stops being shared). Written 2026-11-14, PREPARED, NEVER RUN ON THE MINI.

Subcommands
  guard                 refuse unless the host is idle for BULK work: the lane kit's own guard (lanes.py guard(), reused as it is: campaign stages, runner.py, post3 and
                        cratedb drivers, go-file waiters, any docker container that is not ours) PLUS a running compare lane (lanes.py run|watch|noise) and the kill switch files
  admit / release       slot and memory admission (one cpuset per slot, MemAvailable floor, reserved memory of the running stages)
  watch                 the supervisor of one job: guard, kill switch, dead-man deadline, memory floor; kills the job's process group and its cand-* containers
  wheel                 zipfile replacement of unzip (the mini has no unzip): --list, --read, --extract, --engine-bn, --bridge-classes
  first-error           print the first compile error of a build log, clearly
  junit                 counts and failing test names of junit XML files and of a parity TSV
  plan                  what the branch changes: bridge Java, native Java, changed test files
  matrix                the linux-x86_64 leg of the branch's own scripts/select_native_matrix.py (the values CI builds the native image with)
  record / finish       RESULT.json of a job; SUMMARY.txt and failing-tests.txt
  table                 the summary table over job directories (queue order)
Environment (all optional): CAND_ROOT (~/cand-builds), CAND_HOME, CAND_PROC_ROOT, CAND_LANES_PY (the pinned copy of lanes.py beside this file), CAND_AB_LANES (~/ab-lanes).
The lane kit's own overrides (LANE_DOCKER_PS, LANE_GUARD_PROC_ROOT, LANE_HOME) pass through to its guard."""
import argparse
import fcntl
import glob
import importlib.util
import io
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
import zipfile

KIT = os.path.dirname(os.path.abspath(__file__))
HOME = os.environ.get("CAND_HOME") or os.path.expanduser("~")
CB = os.environ.get("CAND_ROOT") or os.path.join(HOME, "cand-builds")
PROC = os.environ.get("CAND_PROC_ROOT", "/proc")
GPROC = os.environ.get("LANE_GUARD_PROC_ROOT") or PROC     # the lane kit's guard may be pointed at a fake process tree (dry run only)
LANES_PY = os.environ.get("CAND_LANES_PY") or os.path.join(KIT, "lanes.py")
AB_LANES = os.environ.get("CAND_AB_LANES") or os.path.join(HOME, "ab-lanes")
STOP_FLOOR_GB = float(os.environ.get("CAND_STOP_FLOOR_GB", "6"))   # the watcher stops the job below this MemAvailable (the lane kit stops at 4)
GRACE_S = float(os.environ.get("CAND_GRACE_S", "1800"))            # a stage begun before the deadline may finish; the watcher kills at deadline + grace
POLL_S = float(os.environ.get("CAND_WATCH_POLL_S", "5"))


def rd(path, default=None):
    try:
        with open(path) as fh:
            return fh.read().strip()
    except OSError:
        return default


def jwrite(path, obj):
    tmp = path + ".new"
    with open(tmp, "w") as fh:
        json.dump(obj, fh, indent=1, sort_keys=True)
    os.replace(tmp, path)


def pid_alive(pid, root=None):
    st = rd(f"{root or PROC}/{pid}/stat")
    if not st:
        return False
    try:
        return st[st.rindex(")") + 2:].split()[0] not in ("Z", "X")
    except (ValueError, IndexError):
        return False


# ---------------------------------------------------------------- guard (the lane kit's function, reused)
def load_lanes():
    if not os.path.isfile(LANES_PY):
        raise SystemExit(f"candlib: {LANES_PY} is missing: the guard is the lane kit's lanes.py, copied beside this file (cand_remote.sh deploy does it)")
    os.environ.setdefault("LANE_ROOT", CB)             # conf/docker_ok.txt of the guard is looked up under our root
    os.environ.setdefault("LANE_DOCKER_PS", os.path.join(KIT, "docker_ps_filtered.sh"))
    spec = importlib.util.spec_from_file_location("lanes", LANES_PY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def compare_lane_procs():
    """A compare lane is any lanes.py run|watch|noise process (the lane kit's own guard skips every process that names lanes.py: those are its workers)."""
    out = []
    for d in os.listdir(GPROC):
        if not d.isdigit() or int(d) == os.getpid():
            continue
        raw = rd(f"{GPROC}/{d}/cmdline", "")
        if not raw or not pid_alive(d, GPROC):
            continue
        argv = [a for a in raw.split("\0") if a]
        for i, a in enumerate(argv):
            if os.path.basename(a) == "lanes.py" and "lanes.py" not in os.path.basename(argv[0]):
                if any(x in ("run", "watch", "noise") for x in argv[i + 1:i + 2]):
                    out.append(f"pid {d}: compare lane process ({' '.join(argv)[:120]})")
                break
    return out


def kit_guard(own_job=None):
    """Reasons why no BULK job may run now ([] = the host is idle)."""
    why = []
    lanes = load_lanes()
    why += lanes.guard()
    why += compare_lane_procs()
    for f in (os.path.join(CB, "STOP"), os.path.join(AB_LANES, "STOP")):
        if os.path.exists(f):
            why.append(f"kill switch file {f} exists")
    return why


def cmd_guard(a):
    why = kit_guard()
    if why:
        print("REFUSED: the host is not idle for bulk work")
        for w in why:
            print("  " + w)
        return 1
    print("guard: clean (no solo cell, no compare lane, no campaign process, no foreign container, no kill switch)")
    return 0


# ---------------------------------------------------------------- admission: slots and memory
def mem_available_gb():
    for line in (rd(PROC + "/meminfo", "") or "").splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) / 1048576.0
    return 0.0


def slot_dir():
    d = os.path.join(CB, ".slots")
    os.makedirs(d, exist_ok=True)
    return d


class Lock:
    def __init__(self, path):
        self.path = path

    def __enter__(self):
        self.fh = open(self.path, "w")
        fcntl.flock(self.fh, fcntl.LOCK_EX)

    def __exit__(self, *a):
        fcntl.flock(self.fh, fcntl.LOCK_UN)
        self.fh.close()


def live_slots():
    out = {}
    for f in glob.glob(os.path.join(slot_dir(), "*.json")):
        try:
            e = json.load(open(f))
        except (OSError, ValueError):
            continue
        if pid_alive(e.get("pid", 0)):
            out[f] = e
        else:
            os.remove(f)                    # a dead job's reservation
    return out


def cmd_admit(a):
    slots = a.slots.split()
    with Lock(os.path.join(CB, ".admit.lock")):
        live = live_slots()
        used = {e["cpus"] for e in live.values()}
        free = [s for s in slots if s not in used]
        if not free:
            print(f"no free slot: {len(slots)} slot(s) {slots} all busy ({', '.join(e['job'] for e in live.values())})", file=sys.stderr)
            return 1
        reserved = sum(e["mem_gb"] for e in live.values())
        avail = mem_available_gb()
        need = a.mem_gb + a.floor_gb + reserved
        if avail < need:
            print(f"memory: MemAvailable {avail:.1f} GiB < {need:.1f} GiB (this stage {a.mem_gb} + floor {a.floor_gb} + reserved by running stages {reserved})", file=sys.stderr)
            return 1
        jwrite(os.path.join(slot_dir(), a.job + ".json"), {"job": a.job, "pid": a.pid, "mem_gb": a.mem_gb, "cpus": free[0], "t": time.time(), "stage": a.stage})
        print(free[0])
        return 0


def cmd_release(a):
    f = os.path.join(slot_dir(), a.job + ".json")
    if os.path.exists(f):
        os.remove(f)
    return 0


# ---------------------------------------------------------------- watch (the supervisor of one job)
def session_pids(sid):
    """Every process of the job's session. `timeout` puts its command in a NEW process group, so killing the job's group would leave the build or the test run alive (found in the
    dry run); the session id survives that, because only setsid changes it."""
    out = []
    for d in os.listdir(PROC):
        st = rd(f"{PROC}/{d}/stat") if d.isdigit() else None
        if not st:
            continue
        try:
            rest = st[st.rindex(")") + 2:].split()
        except ValueError:
            continue
        if int(rest[3]) == sid and rest[0] not in ("Z", "X"):
            out.append(int(d))
    return out


def kill_session(sid, sig):
    for p in session_pids(sid):
        try:
            os.kill(p, sig)
        except (ProcessLookupError, PermissionError):
            pass


def rm_quiet(path):
    try:
        os.remove(path)
    except OSError:
        pass


def rm_containers(tag):
    try:
        r = subprocess.run(["docker", "ps", "-aq", "--filter", f"name=cand-{tag}"], capture_output=True, text=True, timeout=30)
        ids = r.stdout.split()
        if ids:
            subprocess.run(["docker", "rm", "-f", *ids], capture_output=True, text=True, timeout=120)
        return ids
    except (OSError, subprocess.TimeoutExpired):
        return []


def cmd_watch(a):
    jd = a.job_dir
    tag = a.tag
    jpid = int(rd(os.path.join(jd, "job.pid"), "0") or 0)
    with open(os.path.join(jd, "watch.pid"), "w") as fh:
        fh.write(str(os.getpid()))
    wl = open(os.path.join(jd, "watch.log"), "a", buffering=1)
    reason = None
    t0 = time.time()
    while True:
        if jpid and time.time() > t0 + 5 and not session_pids(jpid):
            wl.write(f"{time.strftime('%F %T')} the job has exited\n")
            rm_quiet(os.path.join(jd, "watch.pid"))
            return 0
        why = kit_guard()
        if why:
            reason = "host is not idle: " + "; ".join(why)[:500]
        elif os.path.exists(os.path.join(jd, "STOP")):
            reason = "job kill switch file"
        elif time.time() > a.until + GRACE_S:
            reason = "dead-man deadline + grace"
        elif mem_available_gb() < STOP_FLOOR_GB:
            reason = f"MemAvailable below {STOP_FLOOR_GB} GiB"
        if reason:
            wl.write(f"{time.strftime('%F %T')} STOP: {reason}\n")
            if jpid:
                kill_session(jpid, signal.SIGTERM)
                end = time.time() + 10
                while time.time() < end and session_pids(jpid):
                    time.sleep(0.5)
                kill_session(jpid, signal.SIGKILL)
            gone = rm_containers(tag)
            time.sleep(1)
            left = bool(session_pids(jpid)) if jpid else False
            with open(os.path.join(jd, "STOPPED"), "w") as fh:
                fh.write(f"{time.strftime('%F %T')} {reason}\ncontainers removed: {gone}\njob still alive: {left}\n")
            for f in glob.glob(os.path.join(slot_dir(), tag + "*.json")):
                os.remove(f)
            wl.write(f"{time.strftime('%F %T')} killed; job still alive: {left}\n")
            res_f = os.path.join(jd, "RESULT.json")
            cur = json.load(open(res_f)) if os.path.exists(res_f) else {}
            cur["stopped"] = f"{time.strftime('%F %T')} {reason}"[:300]
            jwrite(res_f, cur)
            rm_quiet(os.path.join(jd, "watch.pid"))
            return 20
        time.sleep(POLL_S)


# ---------------------------------------------------------------- wheels without unzip
def bridge_member(z):
    names = [n for n in z.namelist() if re.fullmatch(r"arcadedb/jars/arcadedb-python-bridge[^/]*\.jar", n)]
    if len(names) != 1:
        raise SystemExit(f"not exactly one bridge jar in the wheel: {names}")
    return names[0]


def cmd_wheel(a):
    with zipfile.ZipFile(a.wheel) as z:
        if a.list:
            print("\n".join(z.namelist()))
        elif a.read:
            sys.stdout.buffer.write(z.read(a.read))
        elif a.extract:
            for m in a.members:
                z.extract(m, a.extract)
        elif a.engine_bn:
            data = z.read(a.engine_bn)
            with zipfile.ZipFile(io.BytesIO(data)) as j:
                props = j.read("com/arcadedb/arcadedb.properties").decode("utf-8", "replace")
            m = re.search(r"^buildNumber\s*=\s*(\S+)", props, re.M)
            print(m.group(1) if m else "")
        elif a.bridge_classes is not None:     # CLASS... : the top-level classes of changed Java files must be in the bridge jar
            br = bridge_member(z)
            with zipfile.ZipFile(io.BytesIO(z.read(br))) as j:
                have = set(j.namelist())
            print(br)
            missing = [c for c in a.bridge_classes if c + ".class" not in have]
            for c in missing:
                print("MISSING " + c)
            return 1 if missing else 0
    return 0


# ---------------------------------------------------------------- the first compile error
ERR_RX = [r"COMPILATION ERROR", r"\.java:\[?\d+[:,]\d*\]?.*error", r"\.java:\d+: error:", r"\[ERROR\].*\.java", r"error: ", r"\[ERROR\]", r"Error:", r"ERROR:", r"Exception in thread", r"FAILED"]


def cmd_first_error(a):
    try:
        lines = open(a.log, errors="replace").read().splitlines()
    except OSError as e:
        print(f"first-error: cannot read {a.log}: {e}")
        return 1
    for rx in ERR_RX:
        for i, ln in enumerate(lines):
            if re.search(rx, ln):
                lo, hi = max(0, i - 2), min(len(lines), i + a.max)
                print(f"FIRST ERROR (pattern /{rx}/, line {i + 1} of {a.log}):")
                for j in range(lo, hi):
                    print(f"  {j + 1:6d}  {lines[j][:220]}")
                return 0
    print(f"no error pattern in {a.log}; last {a.max} lines:")
    for j in range(max(0, len(lines) - a.max), len(lines)):
        print(f"  {j + 1:6d}  {lines[j][:220]}")
    return 0


# ---------------------------------------------------------------- test results
def junit_one(path, acc):
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError) as e:
        acc["unparsable"].append(f"{path}: {e}")
        return
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    for s in suites:
        for k in ("tests", "failures", "errors", "skipped"):
            acc[k] += int(s.get(k, 0) or 0)
        for tc in s.iter("testcase"):
            bad = tc.find("failure")
            kind = "failure"
            if bad is None:
                bad = tc.find("error")
                kind = "error"
            if bad is not None:
                msg = (bad.get("message") or (bad.text or "")).strip().splitlines()
                acc["failing"].append(f"{tc.get('classname', '')}::{tc.get('name', '')}")
                acc["first_msg"] = acc["first_msg"] or f"{kind}: {msg[0][:200] if msg else ''}"


def cmd_junit(a):
    acc = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0, "failing": [], "first_msg": "", "unparsable": [], "files": 0}
    paths = []
    for p in a.paths:
        paths += sorted(glob.glob(os.path.join(p, "*.xml"))) if os.path.isdir(p) else [p]
    for p in paths:
        acc["files"] += 1
        junit_one(p, acc)
    if a.tsv and os.path.exists(a.tsv):             # parity table: TOTAL row and files with a status
        rows = [ln.rstrip("\n").split("\t") for ln in open(a.tsv)]
        acc["parity_bad"] = [f"{r[0]}({r[7]})" for r in rows[1:] if len(r) > 7 and r[0] != "TOTAL" and r[7]]
        for r in rows:
            if r and r[0] == "TOTAL" and len(r) > 6:
                acc["parity_total"] = dict(zip(("passed", "failed", "error", "notyet", "na_jvm", "skipped"), r[1:7]))
    acc["failing"] = acc["failing"][:200]
    json.dump(acc, sys.stdout, indent=1, sort_keys=True)
    print()
    return 0


# ---------------------------------------------------------------- plan and matrix
def git(repo, *args):
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"candlib: git {' '.join(args)} failed: {r.stderr.strip()[:300]}")
    return r.stdout


def cmd_plan(a):
    changed = [ln for ln in git(a.repo, "diff", "--name-only", "--diff-filter=AMRC", f"{a.base}..{a.commit}").splitlines() if ln]
    native_java = [f for f in changed if re.match(r"native/(src/|pom\.xml$|scripts/|mvnw)", f)]
    bridge_java = [f for f in changed if f.startswith("src/java/") and f.endswith(".java")]
    classes = [re.sub(r"^src/java/", "", f)[:-5] for f in bridge_java]
    tests = [os.path.basename(f) for f in changed if re.fullmatch(r"tests/test_[^/]*\.py", f)]
    out = {"changed": len(changed), "native_java": native_java, "bridge_java": bridge_java, "bridge_classes": classes, "changed_tests": tests,
           "native_build_needed": bool(native_java), "commits": int(git(a.repo, "rev-list", "--count", f"{a.base}..{a.commit}").strip())}
    json.dump(out, sys.stdout, indent=1, sort_keys=True)
    print()
    return 0


def cmd_matrix(a):
    src = a.src
    r = subprocess.run([sys.executable, "-I", os.path.join(src, "scripts", "select_native_matrix.py"), "pull_request"], capture_output=True, text=True, cwd=src)
    if r.returncode != 0:
        raise SystemExit(f"candlib: select_native_matrix.py failed: {r.stderr[-300:]}")
    build = next(ln for ln in r.stdout.splitlines() if ln.startswith("build="))
    leg = next(x for x in json.loads(build[len("build="):]) if x["key"] == "linux-x86_64")
    txt = open(os.path.join(src, "scripts", "select_native_matrix.py")).read()
    gv = re.search(r'^GRAALVM_VERSION\s*=\s*"([^"]+)"', txt, re.M)
    wf = open(os.path.join(src, ".github", "workflows", "test-native.yml")).read()
    gb = re.search(r"^\s*GRAALVM_BASE:\s*(\S+)", wf, re.M)
    vals = {"MX_CONTAINER": leg["container"], "MX_XMX": leg["xmx"], "MX_NI_EXTRA": leg["ni_extra"], "MX_ASSET": leg["graalvm_asset"], "MX_SHA256": leg["graalvm_sha256"],
            "MX_BUILD_MIN": str(leg["build_minutes"]), "MX_TEST_MIN": str(leg["test_minutes"]), "MX_PLAT_RE": leg["plat_re"],
            "MX_GRAALVM_VERSION": gv.group(1) if gv else "", "MX_GRAALVM_BASE": gb.group(1) if gb else ""}
    for k, v in vals.items():
        print(f"{k}={shlex.quote(v)}")
    return 0


# ---------------------------------------------------------------- RESULT.json, SUMMARY, table
def set_path(d, dotted, val):
    parts = dotted.split(".")
    for p in parts[:-1]:
        d = d.setdefault(p, {})
    d[parts[-1]] = val


def cmd_record(a):
    f = os.path.join(a.dir, "RESULT.json")
    cur = {}
    if os.path.exists(f):
        cur = json.load(open(f))
    for kv in a.kv:
        k, _, v = kv.partition("=")
        if v.startswith("@"):
            val = json.load(open(v[1:]))
        else:
            try:
                val = json.loads(v)
            except ValueError:
                val = v
        set_path(cur, k, val)
    cur["updated"] = time.strftime("%F %T")
    jwrite(f, cur)
    return 0


def stage_counts(st):
    t = st.get("tests", 0)
    bad = st.get("failures", 0) + st.get("errors", 0)
    pt = st.get("parity_total")
    if pt:                                           # the parity table counts per test, per file
        return int(pt.get("passed", 0)), int(pt.get("failed", 0)) + int(pt.get("error", 0)) + len(st.get("parity_bad", []))
    return max(t - bad - st.get("skipped", 0), 0), bad


def totals(res):
    p = f = 0
    first = ""
    for name, st in sorted((res.get("tests") or {}).items()):
        if not isinstance(st, dict) or st.get("skipped_stage"):
            continue
        a, b = stage_counts(st)
        p += a
        f += b
        if not first and (st.get("failing") or st.get("rc") not in (0, None)):
            first = (st.get("failing") or [f"{name}: pytest rc {st.get('rc')}, no failing test parsed"])[0] + (f" [{name}]" if st.get("failing") else "")
    return p, f, first


def cmd_finish(a):
    res = json.load(open(os.path.join(a.dir, "RESULT.json")))
    p, f, first = totals(res)
    lines = [f"branch {res.get('branch')}  sha {res.get('sha')}  version {res.get('version')}  side {res.get('side')}",
             f"jvm wheel: {res.get('jvm', {}).get('state', 'not built')}  native wheel: {res.get('native', {}).get('state', 'not built')}",
             f"tests: {p} passed, {f} failed; first failure: {first or '-'}"]
    for name, st in sorted((res.get("tests") or {}).items()):
        lines.append(f"  {name}: " + ("SKIPPED: " + st["skipped_stage"] if st.get("skipped_stage") else f"rc {st.get('rc')} counts {stage_counts(st)}"))
    open(os.path.join(a.dir, "SUMMARY.txt"), "w").write("\n".join(lines) + "\n")
    names = []
    for name, st in sorted((res.get("tests") or {}).items()):
        names += [f"{name}\t{n}" for n in (st.get("failing") or []) if isinstance(st, dict)]
    open(os.path.join(a.dir, "failing-tests.txt"), "w").write("\n".join(names) + ("\n" if names else ""))
    print("\n".join(lines))
    return 0


def cmd_table(a):
    found = {}
    for f in glob.glob(os.path.join(CB, "**", "RESULT.json"), recursive=True):
        try:
            r = json.load(open(f))
        except (OSError, ValueError):
            continue
        b = r.get("branch")
        if b and (b not in found or os.path.getmtime(f) > found[b][0]):
            found[b] = (os.path.getmtime(f), r)
    order = [ln.split("|")[0].split("@")[0].strip() for ln in open(a.order).read().splitlines() if ln.strip() and not ln.lstrip().startswith("#")] if a.order else sorted(found)
    rows = ["| branch | sha10 | jvm wheel | native wheel | tests passed | tests failed | first failure |", "|---|---|---|---|---|---|---|"]
    for b in order:
        if b not in found:
            rows.append(f"| {b} | - | not run | not run | - | - | NOT RUN (see the queue log) |")
            continue
        r = found[b][1]
        p, f, first = totals(r)
        jv, nv = r.get("jvm", {}).get("state", "not built"), r.get("native", {}).get("state", "not built")
        err = r.get("first_error", "")
        ff = first or (("BUILD: " + err[:120]) if err else "-")
        if r.get("stopped"):
            ff = "STOPPED: " + str(r["stopped"])[:100]
        rows.append(f"| {b} | {str(r.get('sha', ''))[:10]} | {jv} | {nv} | {p} | {f} | {ff.replace('|', '/')} |")
    print("\n".join(rows))
    return 0


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("guard")
    p = sp.add_parser("admit")
    p.add_argument("--job", required=True)
    p.add_argument("--pid", type=int, required=True)
    p.add_argument("--mem-gb", type=float, required=True)
    p.add_argument("--floor-gb", type=float, default=12.0)
    p.add_argument("--slots", required=True)
    p.add_argument("--stage", default="")
    p = sp.add_parser("release")
    p.add_argument("--job", required=True)
    p = sp.add_parser("watch")
    p.add_argument("--job-dir", required=True)
    p.add_argument("--tag", required=True)
    p.add_argument("--until", type=float, required=True)
    p = sp.add_parser("wheel")
    p.add_argument("wheel")
    p.add_argument("--list", action="store_true")
    p.add_argument("--read")
    p.add_argument("--extract")
    p.add_argument("members", nargs="*")
    p.add_argument("--engine-bn")
    p.add_argument("--bridge-classes", nargs="*", default=None)
    p = sp.add_parser("first-error")
    p.add_argument("log")
    p.add_argument("--max", type=int, default=25)
    p = sp.add_parser("junit")
    p.add_argument("paths", nargs="*")
    p.add_argument("--tsv")
    p = sp.add_parser("plan")
    p.add_argument("--repo", required=True)
    p.add_argument("--base", required=True)
    p.add_argument("--commit", required=True)
    p = sp.add_parser("matrix")
    p.add_argument("src")
    p = sp.add_parser("record")
    p.add_argument("dir")
    p.add_argument("kv", nargs="+")
    p = sp.add_parser("finish")
    p.add_argument("dir")
    p = sp.add_parser("table")
    p.add_argument("--order")
    a = ap.parse_args()
    fn = {"guard": cmd_guard, "admit": cmd_admit, "release": cmd_release, "watch": cmd_watch, "wheel": cmd_wheel, "first-error": cmd_first_error, "junit": cmd_junit,
          "plan": cmd_plan, "matrix": cmd_matrix, "record": cmd_record, "finish": cmd_finish, "table": cmd_table}[a.cmd]
    return fn(a)


if __name__ == "__main__":
    sys.exit(main())
