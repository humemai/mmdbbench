#!/usr/bin/env python3
"""REMOVE WHEN: the resource-profile standard (DECISIONS #240 point 11) is moved into tools/, or dropped.

test_resource_watch.py [--no-live]: unit tests of the watcher's discovery with synthetic process tables (part A, no process is started) and a
light live test with real synthetic processes pinned to core 14 (part B: the watcher runs with --cores 14, never on the timed cores 6,7, about
15 s, targets that sleep). Run it with `uv run --no-project python -I test_resource_watch.py`. Part B must not run while a MEASURE job uses cores 14,15.
Exit status 0 = all passed."""
import json, os, shutil, subprocess, sys, tempfile, time

H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, H)
import resource_watch as rw

fails = []


def check(name, ok, detail=""):
    print(f"{'ok  ' if ok else 'FAIL'} {name} {detail}", flush=True)
    if not ok:
        fails.append(name)


# ---------------- part A: discovery over synthetic tables
T = frozenset({6, 7})
ALL = frozenset(range(20))


def ent(ppid, cpus, kthread=False):
    return {"ppid": ppid, "cpus": frozenset(cpus), "kthread": kthread, "young": False}


def disc(table, comms, cmds=None, watched=(), skips=(), env=None, cwd="/"):
    cmds = cmds or {}
    return rw.discover(table, T, set(watched), lambda p: comms.get(p, "python"), lambda p: cmds.get(p, ["python", "x.py"]),
                       lambda p: cwd, lambda p: (env or {}).get(p, {}), list(skips))


roots, sk = disc({10: ent(1, {6, 7})}, {})
check("a python pinned to 6,7 is a root", roots == [10])
roots, sk = disc({10: ent(1, {6})}, {})
check("a process pinned to one timed core is a root (subset)", roots == [10])
roots, sk = disc({10: ent(1, ALL)}, {})
check("an unpinned process is not a root", roots == [] and sk == [])
roots, sk = disc({10: ent(1, {6, 7, 8})}, {})
check("a process pinned to 6,7,8 (not inside the pair) is not a root", roots == [])
roots, sk = disc({10: ent(1, {5})}, {})
check("a process pinned to other cores is not a root", roots == [])
roots, sk = disc({10: ent(2, {6}, kthread=True)}, {})
check("a per-core kernel thread (ksoftirqd/6) is not a root", roots == [] and sk == [])
roots, sk = disc({10: ent(1, {6, 7}), 11: ent(10, {6, 7})}, {10: "bash"})
check("a pinned shell is no root, its pinned child is", roots == [11] and sk == [(10, "shell or utility (bash)")], str((roots, sk)))
roots, sk = disc({10: ent(1, {6, 7}), 11: ent(10, {6, 7}), 12: ent(11, {6, 7})}, {10: "python", 11: "java", 12: "java"})
check("only the topmost pinned process of a tree is a root", roots == [10])
roots, sk = disc({10: ent(1, {6, 7}), 11: ent(10, {6, 7})}, {}, watched={10})
check("the child of a watched process is covered by its sidecar", roots == [] and 10 not in roots)
roots, sk = disc({10: ent(1, {6, 7}), 11: ent(10, {6, 7}), 12: ent(11, {6, 7})}, {}, watched={10})
check("a grandchild of a watched process is covered", roots == [])
roots, sk = disc({10: ent(1, {6, 7})}, {}, watched={10})
check("an already watched pid is not listed again", roots == [])
roots, sk = disc({10: ent(1, {6, 7})}, {}, watched=())
check("two unrelated pinned processes are two roots", disc({10: ent(1, {6, 7}), 20: ent(1, {6, 7})}, {})[0] == [10, 20])
for tag in ("night_guard.sh", "night_queue.sh", "measure_queue.sh", "quiet_build.sh", "laptop_noise.py", "resource_sidecar.py", "resource_watch.py", "with_sidecar.sh"):
    roots2, sk2 = rw.discover({10: ent(1, {6, 7})}, T, set(), lambda p: "python", lambda p: ["python", "/x/" + tag], lambda p: "/", lambda p: {}, [])
    check(f"the lane machinery ({tag}) is ignored", roots2 == [] and sk2 and sk2[0][1] == "lane or profile machinery")
for c in ("sleep", "cp", "taskset", "flock", "sha256sum", "rm"):
    roots, sk = disc({10: ent(1, {6, 7})}, {10: c})
    check(f"a pinned utility ({c}) is ignored", roots == [])
roots, sk = disc({10: ent(1, {6, 7})}, {}, cmds={10: []})
check("a process with no command line (zombie) is ignored", roots == [] and sk[0][0] == 10)
roots, sk = disc({10: ent(1, {6, 7})}, {}, skips=["exact-vs-graph-agent-memory-20261101"], cmds={10: ["python", "/h/repros/exact-vs-graph-agent-memory-20261101/am_exact.py", "run"]})
check("a skip pattern in the command line keeps a study out", roots == [] and sk == [(10, "skip pattern 'exact-vs-graph-agent-memory-20261101'")], str(sk))
roots, sk = disc({10: ent(1, {6, 7})}, {}, skips=["ab-jvm"], env={10: {"OUT": "ab-jvm"}})
check("a skip pattern in OUT keeps a study out", roots == [])
roots, sk = disc({10: ent(1, {6, 7})}, {}, skips=["other-study"])
check("a skip pattern that does not occur changes nothing", roots == [10])
roots, sk = rw.discover({10: ent(1, {6, 7}), 11: ent(1, {6, 7})}, T, set(), lambda p: "python", lambda p: ["python", "x"], lambda p: "/", lambda p: {}, [], own_pids={11})
check("the watcher's own pids are never roots", roots == [10])

# derivation of the output folder and database directory (tmp tree)
tmp = tempfile.mkdtemp(prefix="rwtest-", dir=os.path.expanduser("~/build-scratch"))
try:
    study = os.path.join(tmp, "repros", "study-x")
    os.makedirs(os.path.join(study, "ab-native"))
    work = os.path.join(tmp, "work", "db1")
    os.makedirs(work)
    open(os.path.join(work, "f"), "w").close()
    args = ["python", os.path.join(study, "am_exact.py"), "run", "u", "a", work]
    check("study folder from a /repros/<name>/ argument", rw.study_dir(args, "/") == study)
    check("study folder from the cwd", rw.study_dir(["python"], study + "/ab") == study)
    check("no study folder for a plain path", rw.study_dir(["python", "/tmp/x.py"], "/home") is None)
    f, sd, why = rw.derive_out(1, args, "/", {"OUT": "ab-native"}, tmp + "/root", 123, "2026-11-06")
    check("relative OUT inside the study: <OUT>/sc", f == os.path.join(study, "ab-native", "sc") and sd == study, f)
    f, sd, why = rw.derive_out(1, args, "/", {"OUT": os.path.join(study, "ab-native")}, tmp + "/root", 123, "2026-11-06")
    check("absolute OUT: <OUT>/sc", f == os.path.join(study, "ab-native", "sc"))
    f, sd, why = rw.derive_out(1, args, "/", {"OUT": "ab-missing"}, tmp + "/root", 123, "2026-11-06")
    check("OUT that does not exist: scratch folder", f == os.path.join(tmp, "root", "2026-11-06"), f)
    f, sd, why = rw.derive_out(1, args, "/", {}, tmp + "/root", 123, "2026-11-06")
    check("no OUT: scratch folder, never inside the study", f == os.path.join(tmp, "root", "2026-11-06"))
    d, note = rw.derive_dbdir(args, {}, 100)
    check("database directory = the last argument that is a directory", d == work, note)
    d, note = rw.derive_dbdir(["python", study], {}, 100)
    check("a source directory under /repros/ is never the database directory", d is None, note)
    d, note = rw.derive_dbdir(["python"], {"BENCH_WORK": work}, 100)
    check("BENCH_WORK is the fallback", d == work, note)
    for i in range(30):
        open(os.path.join(work, f"g{i}"), "w").close()
    d, note = rw.derive_dbdir(args, {}, 10)
    check("a directory with too many entries gets no disk walk", d is None and "skipped" in note, note)
    check("start epoch of this process is after boot and before now", rw.boot_time() < rw.start_epoch(os.getpid(), rw.boot_time()) <= time.time())

    # ---------------- part B: real processes pinned to core 14
    if "--no-live" not in sys.argv:
        PY = [sys.executable, "-I"]
        root = os.path.join(tmp, "profile-root")
        os.makedirs(root)
        open(os.path.join(root, "skip.txt"), "w").write("# test\nskipme-marker\n")

        def pin(cpu):
            return lambda: os.sched_setaffinity(0, {cpu})

        sleeper = "import time,sys; time.sleep(float(sys.argv[1]))"
        env_out = dict(os.environ, OUT="ab-native")
        t_launch = time.time()
        wproc = subprocess.Popen(PY + [os.path.join(H, "resource_watch.py"), "--cores", "14", "--cpu", "15", "--interval", "1", "--outroot", root, "--max-seconds", "16",
                                       "--max-files", "1000"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        time.sleep(2)
        procs = {}
        # A: python pinned to 14 with a pinned child, a study path, OUT set: one root, profile next to OUT, disk from the db argument
        arg_work = os.path.join(tmp, "work", "db1")
        shutil.rmtree(arg_work)
        os.makedirs(arg_work)
        open(os.path.join(arg_work, "data"), "wb").write(os.urandom(1 << 20))
        a_code = "import subprocess,sys,time; c=subprocess.Popen([sys.executable,'-c','import time; time.sleep(8)']); time.sleep(6); c.wait()"
        procs["A"] = subprocess.Popen(PY + ["-c", a_code, os.path.join(study, "am_exact.py"), arg_work], cwd=study, env=env_out, preexec_fn=pin(14))
        # B: a pinned bash whose pinned python child is the root; no OUT -> scratch folder
        procs["B"] = subprocess.Popen(["bash", "-c", sys.executable + " -I -c 'import time; time.sleep(5)' & wait"], preexec_fn=pin(14))
        # C: unpinned python: never watched
        procs["C"] = subprocess.Popen(PY + ["-c", sleeper, "5"])
        # D: pinned but matches the skip file: never watched
        procs["D"] = subprocess.Popen(PY + ["-c", sleeper + "  # skipme-marker", "5"], preexec_fn=pin(14))
        # E: a pinned utility
        procs["E"] = subprocess.Popen(["sleep", "5"], preexec_fn=pin(14))
        t_a0 = time.time()
        rcs = {k: p.wait() for k, p in procs.items()}
        t_a1 = time.time()
        out, err = wproc.communicate(timeout=60)
        check("the watched processes ended normally (never signalled)", all(rc == 0 for rc in rcs.values()), str(rcs))
        check("the watcher exited 0 after --max-seconds", wproc.returncode == 0, f"rc {wproc.returncode} err {err[-300:]!r}")
        reg = [json.loads(l) for l in open(os.path.join(root, "watch.jsonl")) if l.strip()]
        att = [r for r in reg if r["event"] == "attach"]
        ends = [r for r in reg if r["event"] == "end"]
        pids = {k: p.pid for k, p in procs.items()}
        a_att = [r for r in att if r["pid"] == pids["A"]]
        check("exactly one attach for the tree of A (the child is covered)", len(a_att) == 1 and sum(1 for r in att if r["pid"] != pids["B"]) == 2, str([(r["pid"], r["cmd"][-40:]) for r in att]))
        check("B: the shell was not a root, its python child was", any(r["cmd"].startswith(sys.executable) and "sleep(5)" in r["cmd"] and r["pid"] != pids["B"] for r in att) and all(r["pid"] != pids["B"] for r in att))
        check("C (unpinned), D (skip file) and E (utility) were not attached", all(r["pid"] not in (pids["C"], pids["D"], pids["E"]) for r in att) and len(att) == 2, str(len(att)))
        check("every attach has an end line", sorted(r["pid"] for r in att) == sorted(r["pid"] for r in ends))
        a_jl = a_att[0]["jsonl"]
        check("A's profile is next to its OUT: <OUT>/sc/", os.path.dirname(a_jl) == os.path.join(study, "ab-native", "sc"), a_jl)
        stem = a_jl[:-6]
        for ext in (".summary", ".csv", ".watch.json", ".err"):
            check(f"A wrote {ext}", os.path.exists(stem + ext))
        b_att = [r for r in att if r is not a_att[0]][0]
        check("B's profile went to the scratch folder <outroot>/<date>/", os.path.dirname(b_att["jsonl"]).startswith(root) and os.path.basename(os.path.dirname(b_att["jsonl"])).count("-") == 2, b_att["jsonl"])
        meta = json.load(open(stem + ".watch.json"))
        a_end = [r for r in ends if r["pid"] == pids["A"]][0]
        check("start and end epoch bracket the known run (A)", t_launch + 1 <= meta["start_epoch"] <= t_a0 + 1 and meta["start_epoch"] - 3 <= t_a0 and abs(a_end["end_epoch"] - t_a1) < 4, f"start {meta['start_epoch'] - t_a0:+.1f}s end {a_end['end_epoch'] - t_a1:+.1f}s")
        check("attach is within a few seconds of the start (late_s)", meta["late_s"] < 4, str(meta["late_s"]))
        check("watch.json carries the derived OUT, study folder and database directory", meta["OUT"] == "ab-native" and meta["study"] == study and meta["dbdir"] == arg_work, str((meta["OUT"], meta["study"], meta["dbdir"])))
        rows = [json.loads(l) for l in open(a_jl) if l.strip()]
        check("the sidecar saw the pinned child (n_proc 2) and the disk", max(r["n_proc"] for r in rows if r["type"] == "s") >= 2 and rows[-1]["type"] == "end" and rows[-1].get("disk_final_apparent_mib", 0) >= 0.9, str(rows[-1]))
        check("the sidecar ran on core 15", rows[0]["cpu"] == 15)
        summ = open(stem + ".summary").read()
        check("the summary is a SIDECAR line", summ.startswith("SIDECAR samples="), summ[:80])
        stop = [r for r in reg if r["event"] == "stop"]
        check("the registry has start and stop lines", reg[0]["event"] == "start" and len(stop) == 1)
        check("the watcher stayed under 1 percent of one core (16 s, 1 s poll, 5 targets)", stop and stop[0]["self_cpu_pct_of_core"] < 1.0, str(stop[0] if stop else None))
        print("info", out.strip())

        # ---- part C: --dry-list has no side effects, SIGTERM ends the sidecar cleanly and leaves the target alone, --once waits for its sidecar
        root2 = os.path.join(tmp, "root2")
        tgt = subprocess.Popen(PY + ["-c", sleeper, "9"], cwd=study, env=env_out, preexec_fn=pin(14))
        time.sleep(1)
        p = subprocess.run(PY + [os.path.join(H, "resource_watch.py"), "--cores", "14", "--dry-list", "--outroot", root2], capture_output=True, text=True)
        check("--dry-list names the pinned process and creates nothing", f"ATTACH pid={tgt.pid} " in p.stdout and not os.path.exists(root2) and not os.path.exists(os.path.join(study, "ab-native", "sc", "x")), p.stdout[-300:])
        w2 = subprocess.Popen(PY + [os.path.join(H, "resource_watch.py"), "--cores", "14", "--cpu", "15", "--interval", "1", "--outroot", root2], stdout=subprocess.PIPE, text=True)
        time.sleep(4)
        w2.terminate()
        out2, _ = w2.communicate(timeout=30)
        check("SIGTERM: the watcher exits 0, the target is still running", w2.returncode == 0 and tgt.poll() is None, f"rc {w2.returncode}")
        reg2 = [json.loads(l) for l in open(os.path.join(root2, "watch.jsonl")) if l.strip()]
        e2 = [r for r in reg2 if r["event"] == "end"]
        check("SIGTERM: the sidecar was finished and summarised (end row, summary)", len(e2) == 1 and os.path.exists(e2[0]["jsonl"][:-6] + ".summary") and json.loads(open(e2[0]["jsonl"]).read().splitlines()[-1])["type"] == "end")
        check("SIGTERM: the target was not signalled (still exits 0 by itself)", tgt.wait(timeout=30) == 0)
        tgt = subprocess.Popen(PY + ["-c", sleeper, "5"], preexec_fn=pin(14))
        time.sleep(0.5)
        t_once = time.time()
        p = subprocess.run(PY + [os.path.join(H, "resource_watch.py"), "--cores", "14", "--cpu", "15", "--once", "--outroot", root2], capture_output=True, text=True, timeout=60)
        check("--once attaches, waits for the sidecar to end, exits 0", p.returncode == 0 and time.time() - t_once >= 3 and tgt.wait(timeout=30) == 0, f"rc {p.returncode} after {time.time() - t_once:.1f}s")
        reg3 = [json.loads(l) for l in open(os.path.join(root2, "watch.jsonl")) if l.strip()]
        check("--once left an attach and an end line", sum(1 for r in reg3 if r["event"] == "end") == 2)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("TEST " + ("PASS" if not fails else "FAIL: " + ", ".join(fails)))
sys.exit(1 if fails else 0)
