"""Crash probe driver for ArcadeData/arcadedb PR 11521 (issue 11514), one arm (head or base) on one JDK.

Kills a JVM that runs a burst of DDL statements (CrashProbe.java, class built by run.sh/smoke.sh) at chosen points and checks
what reopens. Four kinds of kill, each run in a fresh copy of one database that was created and closed cleanly:

  control   no kill: the burst runs to the end, the database is checked (the harness must pass its own control)
  fsyncK    `strace -f -e inject=fsync:signal=KILL:when=K`: the process dies at its K-th fsync, for every K of one burst
            (open, the ten statements, close): this is the systematic one, it lands inside every flush of every schema write
  barrier   the burst blocks after statement k (stdin), the driver kills it there: between two statements
  close     the driver kills it a random time (0 to the measured close time) after it printed CLOSING: during close()

A kill -9 leaves the page cache intact, so no kill here can tear a file: the files a POWER FAILURE leaves are simulated on a
copy of the killed database by damaging schema.prev.json (length 0, same length of zeros, cut in half, deleted) before the reopen:
mode barrier-pl and close-pl. A last block times the open of a big schema (many properties) after a clean close and after a kill.

Every run appends one JSON line to OUT/<arm>-jdk<jdk>.jsonl. Standard library only; the java commands run nice 19 and taskset.
Usage: uv run --no-project --python 3.12 python -I crash_probe.py --arm head --lib DIR --jhome DIR --jdk 25 --cls DIR --work DIR --out DIR
"""
import argparse
import json
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import threading
import time

ap = argparse.ArgumentParser()
ap.add_argument("--arm", required=True, choices=["head", "base"])
ap.add_argument("--lib", required=True, help="arcadedb-lib directory of the arm")
ap.add_argument("--jhome", required=True)
ap.add_argument("--jdk", required=True)
ap.add_argument("--cls", required=True, help="directory with CrashProbe.class")
ap.add_argument("--work", required=True, help="scratch directory of this arm and JDK (databases, traces)")
ap.add_argument("--out", required=True)
ap.add_argument("--cpus", default="14,15")
ap.add_argument("--ksample", type=int, default=1, help="use every n-th fsync index of the sweep")
ap.add_argument("--barrier-reps", type=int, default=2)
ap.add_argument("--close-kills", type=int, default=20)
ap.add_argument("--props", type=int, default=5000, help="properties per type of the big schema (10 types)")
ap.add_argument("--bigruns", type=int, default=5)
ap.add_argument("--quick", action="store_true", help="smoke: a few kills of each kind, a small big schema")
ap.add_argument("--seed", type=int, default=11521)
a = ap.parse_args()

random.seed(a.seed)
CWD = os.path.join(a.work, "cwd")
os.makedirs(CWD, exist_ok=True)
os.makedirs(os.path.join(a.work, "tmp"), exist_ok=True)
os.makedirs(a.out, exist_ok=True)
OUTF = os.path.join(a.out, f"{a.arm}-jdk{a.jdk}.jsonl")
open(OUTF, "w").close()
MUTATIONS = ["empty", "zeros", "half", "missing"]
NSTMT = 10


def jvm_flags():
    fl = ["-Xmx1g", f"-Djava.io.tmpdir={os.path.join(a.work, 'tmp')}", "--enable-native-access=ALL-UNNAMED"]
    mods = subprocess.run([a.jhome + "/bin/java", "--list-modules"], capture_output=True, text=True).stdout
    if "jdk.incubator.vector" in mods:
        fl.append("--add-modules=jdk.incubator.vector")
    if a.jdk == "25":
        fl.append("-XX:+UseCompactObjectHeaders")
    return fl


FL = jvm_flags()


def jcmd(role, *extra):
    return [a.jhome + "/bin/java", *FL, "-cp", a.lib + "/*:" + a.cls, "CrashProbe", role, *[str(x) for x in extra]]


def wrap(cmd, strace=None):
    return ["nice", "-n", "19", "taskset", "-c", a.cpus] + (strace or []) + cmd


def run(cmd, timeout=600):
    return subprocess.run(wrap(cmd), stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout, cwd=CWD)


def record(rec):
    rec.update({"arm": a.arm, "jdk": a.jdk})
    with open(OUTF, "a") as f:
        f.write(json.dumps(rec) + "\n")
        f.flush()


def schema_version(path):
    try:
        m = re.search(r'"schemaVersion"\s*:\s*(\d+)', open(path, encoding="utf-8", errors="replace").read())
        return int(m.group(1)) if m else -1
    except OSError:
        return -2


def fresh(template, name):
    d = os.path.join(a.work, name)
    shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(template, d)
    return d


# ------------------------------------------------------------------ parsing the output of a check run
FILES_RE = re.compile(r"schema=(\w+) prev=(\w+) schemaV=(-?\d+) prevV=(-?\d+) lck=(\w+)")


def parse_files(s):
    m = FILES_RE.search(s or "")
    return None if not m else {"schema": m.group(1), "prev": m.group(2), "schemaV": int(m.group(3)), "prevV": int(m.group(4)),
                               "lck": m.group(5) == "true"}


def parse_check(out, err):
    r = {"engine": None, "open_ok": False, "open_fail": None, "files_before": None, "files_after_open": None,
         "files_after_close": None, "sv_ok": None, "fell_back": None, "sig_ok": None, "prefix_k": None, "check_ran": False,
         "check_error": None, "check_raw": [], "log_fallback": False, "log_rebuilt": False}
    for line in out.splitlines():
        p = line.split("\t")
        k = p[0]
        if k == "ENGINE":
            r["engine"] = p[1:]
        elif k == "FILES":
            r["files_" + p[1]] = parse_files(p[2])
        elif k == "SV_OK":
            r["sv_ok"] = p[1] == "true"
        elif k == "OPEN_OK":
            r["open_ok"] = True
            r["open_ms"] = float(p[1])
        elif k == "OPEN_FAIL":
            r["open_fail"] = p[1][:300]
        elif k == "FELL_BACK":
            r["fell_back"] = p[1]
        elif k == "SIG":
            r["sig_ok"] = "SIG_OK\ttrue" in line
            r["prefix_k"] = line.split("prefix_k\t")[1].split("\t")[0]
            r["sig"] = p[1]
        elif k == "CHECK":
            r["check_ran"] = True
            r["check_raw"].append(p[1][:400])
            for kv in p[1].split(";"):
                if "=" in kv:
                    key, val = kv.split("=", 1)
                    if "rror" in key and val.strip() not in ("0", "0.0", "[]", "", "null", "{}"):
                        r["check_error"] = True
            if r["check_error"] is None:
                r["check_error"] = False
        elif k == "CHECK_FAIL":
            r["check_ran"] = True
            r["check_error"] = True
            r["check_raw"].append(p[1][:300])
    text = (out or "") + (err or "")
    r["log_fallback"] = "previous version saved" in text or "is corrupt" in text
    r["log_rebuilt"] = "did not survive the crash" in text
    r["complete"] = bool(r["open_ok"] and r["sv_ok"] and r["sig_ok"] and r["check_ran"] and r["check_error"] is False
                         and r["fell_back"] != "true" and not r["log_fallback"])   # "unknown(...)" = no reflection answer: the log text decides
    return r


def check(d, v0, ends, mutate="none"):
    p = run(jcmd("check", "--dir", d, "--v0", v0, "--ends", ends, "--mutate", mutate))
    r = parse_check(p.stdout, p.stderr)
    r["check_rc"] = p.returncode
    if not r["open_ok"] and not r["open_fail"]:
        r["open_fail"] = "no OPEN line: " + (p.stderr or "")[-300:]
    return r


# ------------------------------------------------------------------ one burst, three ways to end it
def phase_of(lines):
    names = [x.split("\t")[0] for x in lines]
    if "CLOSED" in names:
        return "completed"
    if "CLOSING" in names:
        return "close"
    st = [x.split("\t") for x in lines if x.split("\t")[0] in ("BEGIN", "END", "WAIT")]
    if not st:
        return "before-first-statement" if "V0" in names else "open"
    k, i = st[-1][0], int(st[-1][1])
    return f"in-stmt-{i}" if k == "BEGIN" else f"after-stmt-{i}"


def ends_of(lines):
    return sum(1 for x in lines if x.startswith("END\t"))


def burst_plain(d):
    p = subprocess.Popen(wrap(jcmd("burst", "--dir", d)), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, text=True, cwd=CWD)
    lines, tclose = [], None
    for line in p.stdout:
        lines.append(line.rstrip("\n"))
        if line.startswith("CLOSING"):
            tclose = time.monotonic()
    p.wait()
    return lines, (time.monotonic() - tclose) if tclose else None, p.returncode


def burst_barrier(d, k):
    p = subprocess.Popen(wrap(jcmd("burst", "--dir", d, "--barrier", k)), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, text=True, cwd=CWD)
    lines = []
    for line in p.stdout:
        lines.append(line.rstrip("\n"))
        if line.startswith(f"WAIT\t{k}"):
            os.kill(p.pid, signal.SIGKILL)
            break
    p.wait()
    return lines, p.returncode


def burst_close_kill(d, tclose):
    p = subprocess.Popen(wrap(jcmd("burst", "--dir", d)), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, text=True, cwd=CWD)
    lines, timer, delay = [], None, None

    def kill():
        if p.poll() is None:
            try:
                os.kill(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass

    for line in p.stdout:
        lines.append(line.rstrip("\n"))
        if line.startswith("CLOSING") and timer is None:
            delay = random.uniform(0, tclose * 1.2)
            timer = threading.Timer(delay, kill)
            timer.start()
    p.wait()
    if timer:
        timer.cancel()
    return lines, delay, p.returncode


def burst_strace(d, k, tag):
    trace = os.path.join(a.work, f"trace-{tag}.txt")
    st = ["strace", "-f", "-y", "-e", "trace=fsync"]
    if k is not None:
        st += ["-e", f"inject=fsync:signal=KILL:when={k}"]
    st += ["-o", trace]
    p = subprocess.run(wrap(jcmd("burst", "--dir", d), strace=st), stdin=subprocess.DEVNULL, capture_output=True, text=True,
                       timeout=900, cwd=CWD)
    txt = open(trace, errors="replace").read() if os.path.exists(trace) else ""
    fs = [ln for ln in txt.splitlines() if "fsync(" in ln]
    target = None
    if fs:
        m = re.search(r"fsync\(\d+<([^>]*)>", fs[-1])
        target = os.path.basename(m.group(1)) if m else fs[-1][-80:]
    return [x for x in p.stdout.splitlines() if x.strip()], len(fs), "killed by SIGKILL" in txt, target


# ------------------------------------------------------------------ the sequence
def make_template(name, props=0):
    t = os.path.join(a.work, name)
    shutil.rmtree(t, ignore_errors=True)
    p = run(jcmd("setup", "--dir", t, "--props", props))
    if "SETUP_OK" not in p.stdout:
        print("setup failed:", p.stdout[-500:], p.stderr[-500:], file=sys.stderr)
        sys.exit(2)
    return t, schema_version(os.path.join(t, "schema.json")), p.stdout


def main():
    T, v0, setup_out = make_template("template")
    eng = [x for x in setup_out.splitlines() if x.startswith("ENGINE")][0].split("\t")
    has_pr = "has_pr11521=true" in eng
    print(f"[{a.arm} jdk{a.jdk}] engine {eng[1:]}; v0={v0}", flush=True)
    record({"mode": "identity", "engine": eng[1:], "has_pr": has_pr})
    if has_pr != (a.arm == "head"):
        print(f"arm identity mismatch: arm {a.arm} but has_pr11521={has_pr}", file=sys.stderr)
        sys.exit(4)

    # control: no kill, and the close time
    d = fresh(T, "run")
    lines, tclose, rc = burst_plain(d)
    ctl = check(d, v0, ends_of(lines))
    ctl.update({"mode": "control", "phase": phase_of(lines), "ends": ends_of(lines), "v0": v0, "tclose_s": tclose, "rc": rc})
    record(ctl)
    print(f"control: phase {ctl['phase']} complete {ctl['complete']} close {tclose}", flush=True)
    if not ctl["complete"] or ctl["phase"] != "completed":
        print("control run failed: the harness is not trustworthy, stopping", file=sys.stderr)
        sys.exit(5)
    tclose = tclose or 0.1

    # fsync count of one burst (strace, no injection) = the length of the sweep
    d = fresh(T, "run")
    lines, nfsync, _, _ = burst_strace(d, None, "cal")
    record({"mode": "calibration", "fsync_calls": nfsync, "phase": phase_of(lines)})
    ks = list(range(1, nfsync + 1, max(1, a.ksample)))
    if a.quick:
        ks = sorted(set([1, max(1, nfsync // 2), nfsync]))
    print(f"fsync calls in one burst: {nfsync}; sweep {len(ks)} points", flush=True)

    # fsyncK: dies at the K-th fsync (open, statements, close)
    for k in ks:
        d = fresh(T, "run")
        lines, n, killed, target = burst_strace(d, k, f"k{k}")
        r = check(d, v0, ends_of(lines))
        r.update({"mode": "fsyncK", "K": k, "phase": phase_of(lines), "ends": ends_of(lines), "v0": v0, "killed": killed,
                  "kill_target": target})
        record(r)

    # barrier and close: as-is, and with the copy damaged the way a power failure can (simulated on a copy of the killed database)
    nb = 1 if a.quick else a.barrier_reps
    cases = [("barrier", k, rep) for k in ([0, 5] if a.quick else range(NSTMT)) for rep in range(nb)]
    cases += [("close", None, rep) for rep in range(2 if a.quick else a.close_kills)]
    for i, (mode, k, rep) in enumerate(cases):
        d = fresh(T, "run")
        if mode == "barrier":
            lines, rc = burst_barrier(d, k)
            extra = {"K": k, "rep": rep}
        else:
            lines, delay, rc = burst_close_kill(d, tclose)
            extra = {"rep": rep, "delay_s": delay}
        ends = ends_of(lines)
        copy = d + ".pl"
        shutil.rmtree(copy, ignore_errors=True)
        shutil.copytree(d, copy)
        r = check(d, v0, ends)
        r.update({"mode": mode, "phase": phase_of(lines), "ends": ends, "v0": v0, "rc": rc, "killed": rc == -signal.SIGKILL})
        r.update(extra)
        record(r)
        mut = MUTATIONS[i % len(MUTATIONS)]
        r2 = check(copy, v0, ends, mutate=mut)
        r2.update({"mode": mode + "-pl", "mutate": mut, "phase": phase_of(lines), "ends": ends, "v0": v0, "rc": rc,
                   "killed": rc == -signal.SIGKILL})
        r2.update(extra)
        record(r2)
        shutil.rmtree(copy, ignore_errors=True)

    # big schema: the cost of an open, after a clean close and after a kill
    BT, _, big_out = make_template("template-big", 200 if a.quick else a.props)
    size = int(re.search(r"schemaBytes\t(\d+)", big_out).group(1)) if "schemaBytes" in big_out else -1
    for rep in range(1 if a.quick else a.bigruns):
        for kind in ("clean", "crash"):
            d = fresh(BT, "runbig")
            if kind == "crash":
                p = subprocess.Popen(wrap(jcmd("hold", "--dir", d)), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, text=True, cwd=CWD)
                for line in p.stdout:
                    if line.startswith("READY"):
                        os.kill(p.pid, signal.SIGKILL)
                        break
                p.wait()
            q = run(jcmd("bigopen", "--dir", d))
            m = re.search(r"BIGOPEN\t([\d.]+)\t([\d.]+)", q.stdout)
            record({"mode": "bigopen-" + kind, "rep": rep, "schema_bytes": size, "open_ms": float(m.group(1)) if m else None,
                    "close_ms": float(m.group(2)) if m else None, "log_rebuilt": "did not survive" in (q.stdout + q.stderr)})
    shutil.rmtree(os.path.join(a.work, "run"), ignore_errors=True)
    shutil.rmtree(os.path.join(a.work, "runbig"), ignore_errors=True)
    print("done", OUTF, flush=True)


main()
