#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-aot-cache PR (humemai/arcadedb-embedded-python, branch jvm/aot-cache-opt-in) is merged and its matrix is in the PR body.
driver.py: robustness probes 1-6 of the opt-in AOT cache, run as one detached job (job.sh). Every child run (child.py) is a fresh process; its stdout+stderr go UNFILTERED to $OUT/runs/<label>.txt.
Stops nonzero after 3 consecutive runs with no `CHECK ok` and no RESULT line. Prints `PROBE <name> <variant> <checks...> PASS|FAIL` lines and `ALLDONE rc=<n>`. Cores: taskset 0-5 (set by job.sh), never 6,7."""
import json, os, random, shutil, subprocess, sys, time, zipfile, glob, signal
H = os.path.dirname(os.path.abspath(__file__)); OUT = os.environ["OUT"]; INST = os.environ["INST"]; PY = os.environ["PY"].split()  # the uv command line (project rule: uv only)
WORK = os.path.join(OUT, "work"); RUNS = os.path.join(OUT, "runs"); os.makedirs(RUNS, exist_ok=True); os.makedirs(WORK, exist_ok=True)
fails = 0; noresult = 0; nruns = 0; failed_probes = []
def stop(msg):
    print(f"STOP {msg}", flush=True); print("ALLDONE rc=1", flush=True); sys.exit(1)
def env_for(cache_home, inst=None, extra=None, jvm_log=None):
    e = dict(os.environ); e.pop("ARCADEDB_AOT_CACHE", None); e.pop("ARCADEDB_AOT", None)
    e.update(PYTHONPATH=(inst or INST), XDG_CACHE_HOME=cache_home, PROBE_WORK=WORK, ARCADEDB_AOT="1")
    e["ARCADEDB_JVM_ARGS"] = "-Xmx512m" + (f" -Xlog:aot=info:file={jvm_log}" if jvm_log else "")
    e.update(extra or {}); return e
def cmd_for(prefix=None): return (prefix or []) + PY + [os.path.join(H, "child.py")]
def start(label, env, prefix=None):
    out = open(os.path.join(RUNS, label + ".txt"), "wb"); jl = env["ARCADEDB_JVM_ARGS"]
    return subprocess.Popen(cmd_for(prefix), env=env, stdout=out, stderr=subprocess.STDOUT, cwd=WORK), out, label
def finish(h, expect_fail=False):
    global noresult, nruns
    p, out, label = h; rc = p.wait(); out.close(); nruns += 1
    txt = open(os.path.join(RUNS, label + ".txt"), "rb").read().decode("utf-8", "replace")
    ok = "CHECK ok" in txt and rc == 0; has_result = "RESULT " in txt
    if not expect_fail: noresult = 0 if has_result else noresult + 1
    if noresult >= 3: stop(f"3 consecutive runs without a result line (last: {label})")
    info = [l for l in txt.splitlines() if l.startswith("INFO aot_args")]
    return dict(label=label, rc=rc, ok=ok, checks=txt.count("CHECK ok"), trained=any("AOTCacheOutput" in l for l in info), used=any("-XX:AOTCache=" in l for l in info), aot_args=info[0][14:] if info else "")
def run(label, cache_home, jvm_log=True, **kw):
    expect_fail = kw.pop("expect_fail", False); prefix = kw.pop("prefix", None); inst = kw.pop("inst", None); extra = kw.pop("extra", None)
    jl = os.path.join(RUNS, label + ".aotlog") if jvm_log else None
    r = finish(start(label, env_for(cache_home, inst, extra, jl), prefix), expect_fail)
    r["mapped"] = bool(jl) and os.path.exists(jl) and "Opened AOT cache" in open(jl, errors="replace").read() and "Mapped static" in open(jl, errors="replace").read()
    return r
def aotdir(cache_home): return os.path.join(cache_home, "arcadedb", "aot")
def listing(d): return sorted(os.listdir(d)) if os.path.isdir(d) else []
def final_files(d): return [f for f in listing(d) if f.endswith(".aot")]
def leftovers(d): return [f for f in listing(d) if f.endswith((".tmp", ".lock", ".claim", ".part", ".config")) or ".tmp." in f or ".lock." in f]
def fresh(name):
    d = os.path.join(WORK, name)
    if os.path.isdir(d): shutil.rmtree(d)
    os.makedirs(d); return d
def report(probe, variant, checks):
    global fails
    ok = all(v for _, v in checks); fails += (not ok)
    if not ok: failed_probes.append(f"{probe}/{variant}")
    print(f"PROBE {probe} {variant} " + " ".join(f"{k}={'yes' if v else 'NO'}" for k, v in checks) + (" PASS" if ok else " FAIL"), flush=True)
def make_good(cache_home, tag):
    """train + promote + one use run; returns the three results"""
    a = run(f"{tag}.train", cache_home); b = run(f"{tag}.promote", cache_home); c = run(f"{tag}.use", cache_home); return a, b, c
def copy_inst(name):
    d = os.path.join(WORK, name)
    if os.path.isdir(d): shutil.rmtree(d)
    shutil.copytree(INST, d, symlinks=True); return d

# probe 1: first run trains, second promotes and uses, third uses; 10 fresh directories
for i in range(10):
    ch = fresh(f"p1-{i}"); a, b, c = make_good(ch, f"p1-{i}"); d = aotdir(ch)
    report("1-train-then-use", f"rep{i}", [("run1_ok", a["ok"]), ("run1_trained", a["trained"]), ("run2_ok", b["ok"]), ("run2_mapped", b["mapped"]), ("run3_ok", c["ok"]), ("run3_mapped", c["mapped"]), ("one_cache", len(final_files(d)) == 1), ("no_leftovers", not leftovers(d))])
# probe 2: 8 processes at once without a cache, 20 rounds
for i in range(20):
    ch = fresh(f"p2-{i}"); hs = [start(f"p2-{i}.c{k}", env_for(ch, jvm_log=os.path.join(RUNS, f"p2-{i}.c{k}.aotlog"))) for k in range(8)]
    rs = [finish(h) for h in hs]; d = aotdir(ch)
    a = run(f"p2-{i}.after1", ch); b = run(f"p2-{i}.after2", ch)
    report("2-race-8", f"round{i}", [("all8_ok", all(r["ok"] for r in rs)), ("trainers<=1", sum(r["trained"] for r in rs) <= 1), ("after1_ok", a["ok"]), ("after2_ok", b["ok"]), ("cache_mapped_by_after2", a["mapped"] or b["mapped"]), ("one_cache", len(final_files(d)) == 1), ("no_leftovers", not leftovers(d))])
# probe 3: corrupted cache
def corrupt(path, how):
    sz = os.path.getsize(path)
    if how == "truncate-half": os.truncate(path, sz // 2)
    elif how == "zero-length": os.truncate(path, 0)
    elif how == "random-middle-4k":
        with open(path, "r+b") as f: f.seek(sz // 2); f.write(os.urandom(4096))
    elif how == "random-whole": open(path, "wb").write(os.urandom(sz))
    elif how == "header-zeroed":
        with open(path, "r+b") as f: f.write(b"\0" * 4096)
    elif how == "meta-missing": os.unlink(path + ".json")
    elif how == "meta-garbage": open(path + ".json", "w").write("{not json")
for how in ["truncate-half", "zero-length", "random-middle-4k", "random-whole", "header-zeroed", "meta-missing", "meta-garbage"]:
    for rep in range(3):
        ch = fresh(f"p3-{how}-{rep}"); make_good(ch, f"p3-{how}-{rep}.good"); d = aotdir(ch); f = os.path.join(d, final_files(d)[0]); corrupt(f, how)
        r1 = run(f"p3-{how}-{rep}.r1", ch); r2 = run(f"p3-{how}-{rep}.r2", ch); r3 = run(f"p3-{how}-{rep}.r3", ch)
        report("3-corrupt", f"{how}.rep{rep}", [("r1_ok", r1["ok"]), ("r2_ok", r2["ok"]), ("r3_ok", r3["ok"]), ("r1_not_using_bad", not r1["mapped"]), ("healed_by_r3", r3["mapped"]), ("one_cache", len(final_files(d)) == 1), ("no_leftovers", not leftovers(d))])
# probe 4: stale cache after a jar change / package version change
def bump_mtime(inst):
    j = sorted(glob.glob(os.path.join(inst, "arcadedb_embedded", "jars", "*.jar")))[3]; st = os.stat(j); os.utime(j, ns=(st.st_atime_ns, st.st_mtime_ns + 10_000_000_000))
def rezip(inst):
    j = min(glob.glob(os.path.join(inst, "arcadedb_embedded", "jars", "slf4j*.jar")), key=os.path.getsize); tmp = j + ".new"
    with zipfile.ZipFile(j) as zi, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zo:
        for it in zi.infolist(): zo.writestr(it, zi.read(it.filename))
        zo.comment = b"probe: replaced"
    os.replace(tmp, j)
for variant in ["jar-touched", "jar-replaced", "version-changed", "jar-touched-fixed-path", "jar-replaced-fixed-path"]:
    for rep in range(3):
        ch = fresh(f"p4-{variant}-{rep}"); inst = copy_inst(f"p4-inst-{variant}-{rep}"); extra = {}
        if variant.endswith("fixed-path"): extra["ARCADEDB_AOT_CACHE"] = os.path.join(ch, "fixed", "my.aot")
        a, b, c = [run(f"p4-{variant}-{rep}.good{k}", ch, inst=inst, extra=extra) for k in range(3)]
        before = set(final_files(aotdir(ch))) if not extra else set(final_files(os.path.dirname(extra["ARCADEDB_AOT_CACHE"])))
        if variant.startswith("jar-touched"): bump_mtime(inst)
        elif variant.startswith("jar-replaced"): rezip(inst)
        else: extra = dict(extra, PROBE_FAKE_VERSION="99.0.0")
        r1 = run(f"p4-{variant}-{rep}.r1", ch, inst=inst, extra=extra); r2 = run(f"p4-{variant}-{rep}.r2", ch, inst=inst, extra=extra); r3 = run(f"p4-{variant}-{rep}.r3", ch, inst=inst, extra=extra)
        d = os.path.dirname(extra["ARCADEDB_AOT_CACHE"]) if "ARCADEDB_AOT_CACHE" in extra else aotdir(ch)
        report("4-stale", f"{variant}.rep{rep}", [("good_runs_ok", a["ok"] and b["ok"] and c["ok"]), ("good_cache_mapped", c["mapped"]), ("r1_ok", r1["ok"]), ("r1_not_using_old", not r1["mapped"]), ("r2_ok", r2["ok"]), ("r3_ok", r3["ok"]), ("retrained_and_used_by_r3", r3["mapped"]), ("no_leftovers", not leftovers(d))])
# probe 5: read-only dir, unusable location, full disk
for rep in range(3):
    ch = fresh(f"p5-ro-{rep}"); os.makedirs(aotdir(ch)); os.chmod(aotdir(ch), 0o555)
    rs = [run(f"p5-ro-{rep}.r{k}", ch) for k in range(3)]; os.chmod(aotdir(ch), 0o755)
    report("5-readonly-dir", f"rep{rep}", [("all_ok", all(r["ok"] for r in rs)), ("no_cache_written", not final_files(aotdir(ch)) and not leftovers(aotdir(ch)))])
    ch = fresh(f"p5-blocked-{rep}"); open(os.path.join(ch, "arcadedb"), "w").write("a file where the directory should be")
    rs = [run(f"p5-blocked-{rep}.r{k}", ch) for k in range(3)]
    report("5-path-blocked-by-file", f"rep{rep}", [("all_ok", all(r["ok"] for r in rs)), ("not_trained", not any(r["trained"] or r["used"] for r in rs))])
for size in ["1m", "20m"]:
    for rep in range(3):
        # one mount namespace, the same tmpfs for three runs in a row (the mount is gone when the namespace ends)
        ch = fresh(f"p5-full{size}-{rep}"); mnt = os.path.join(ch, "small"); os.makedirs(mnt)
        sh = f'mount -t tmpfs -o size={size} tmpfs "$0" && "$@"; "$@"; "$@"'; pre = ["unshare", "-rm", "sh", "-c", sh, mnt]
        ex = {"ARCADEDB_AOT_CACHE": os.path.join(mnt, "x.aot")}
        r = run(f"p5-full{size}-{rep}", ch, prefix=pre, extra=ex)
        report("5-full-disk-tmpfs-" + size, f"rep{rep}", [("3_of_3_checks_ok", r["checks"] == 3), ("trained_at_least_once", r["trained"])])
# probe 6: JVM without AOT support / AOT flags the JVM rejects / opt-in off
for rep in range(3):
    ch = fresh(f"p6-old-{rep}"); rs = [run(f"p6-old-{rep}.r{k}", ch, extra={"PROBE_FAKE_JRE_MAJOR": "24"}) for k in range(3)]
    report("6-jdk24-fake", f"rep{rep}", [("all_ok", all(r["ok"] for r in rs)), ("no_aot_flags", not any(r["trained"] or r["used"] for r in rs)), ("nothing_written", not listing(aotdir(ch)))])
    ch = fresh(f"p6-unreadable-{rep}"); rs = [run(f"p6-unreadable-{rep}.r{k}", ch, extra={"PROBE_FAKE_JRE_MAJOR": "none"}) for k in range(3)]
    report("6-jre-release-unreadable", f"rep{rep}", [("all_ok", all(r["ok"] for r in rs)), ("no_aot_flags", not any(r["trained"] or r["used"] for r in rs))])
    # a flag the JVM rejects cannot be retried in the same process (JPype): expected = a clean ArcadeDBError, no hang, no lock left behind. Not reachable with the JRE gate (JDK >= 25); documented limit.
    ch = fresh(f"p6-bad-{rep}"); r = run(f"p6-bad-{rep}.r0", ch, extra={"PROBE_BAD_AOT_FLAG": "1"}, expect_fail=True)
    txt = open(os.path.join(RUNS, f"p6-bad-{rep}.r0.txt"), errors="replace").read()
    report("6-jvm-rejects-aot-flag-(documented-limit)", f"rep{rep}", [("exits_nonzero_cleanly", r["rc"] == 1), ("ArcadeDBError_reported", "ArcadeDBError: Failed to start JVM" in txt), ("jvm_message_unfiltered", "Improperly specified VM option" in txt), ("lock_released", not [f for f in listing(aotdir(ch)) if f.endswith(".lock")])])
    ch = fresh(f"p6-off-{rep}"); e = env_for(ch, jvm_log=None); e.pop("ARCADEDB_AOT"); h = start(f"p6-off-{rep}.r0", e); r = finish(h)
    report("6-opt-in-off", f"rep{rep}", [("ok", r["ok"]), ("no_aot_flags", not r["trained"] and not r["used"]), ("no_dir", not os.path.exists(aotdir(ch)))])
# probe 7 (extra): trainer killed mid-run (SIGKILL of my own child) leaves a lock; the next runs recover
for rep in range(5):
    ch = fresh(f"p7-{rep}"); h = start(f"p7-{rep}.victim", env_for(ch, jvm_log=None)); time.sleep(0.9 + 0.1 * rep)
    try: h[0].send_signal(signal.SIGKILL)
    except ProcessLookupError: pass
    h[0].wait(); h[1].close()
    rs = [run(f"p7-{rep}.r{k}", ch) for k in range(4)]; d = aotdir(ch)
    report("7-trainer-killed", f"rep{rep}", [("all_ok", all(r["ok"] for r in rs)), ("healed", rs[-1]["mapped"] or rs[-2]["mapped"]), ("no_leftovers", not leftovers(d))])
print(f"SUMMARY runs={nruns} failed_probe_variants={fails} {','.join(failed_probes)[:300]}", flush=True)
print(f"ALLDONE rc={1 if fails else 0}", flush=True); sys.exit(1 if fails else 0)
