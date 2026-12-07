#!/usr/bin/env python3
"""dry_test.py: the laptop dry run of the kit. NO real docker, NO build, NO benchmark, NO pinning: a fake `docker`, a fake `uv`/`uvx`/`taskset` on PATH, a fake origin repository, a fake
process table for the guard (LANE_GUARD_PROC_ROOT) and a scratch root under the session scratchpad. It proves: the guard refuses beside a fake solo stage, a compare lane, a foreign container,
a failing `docker ps` and the kill switch files, and ignores our own cand-* containers; no job directory is created by a refused start; a job fetches, makes its worktree, builds the (fake)
JVM wheel with the checks, runs the changed-file and full stages, and records them; a compile error is printed first and clearly; the kill switch file and a solo stage that appears mid-run
each stop a running job within seconds (process group gone, container removed, STOPPED written); admission refuses a busy slot and too little memory; the queue runs in file order and
prints the table. NOT tested here: the real docker build, the native image path (copied from the laptop's build_candidate.sh, only `bash -n` checked), systemd-run scopes, taskset, the mini.
Run: uv run --no-project --python 3.12 --with packaging python -I dry_test.py"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

KIT = os.path.dirname(os.path.abspath(__file__))
SCRATCH = "/tmp/claude-1000/-home-tk-repos-humemai/abf075fb-1ac0-4818-b275-508b780acf16/scratchpad"
T = tempfile.mkdtemp(prefix="cand-dry-", dir=SCRATCH)
FAILS = []
N = 0


def check(name, cond, detail=""):
    global N
    N += 1
    print(("PASS  " if cond else "FAIL  ") + name + ("" if cond else f"   [{detail}]"))
    if not cond:
        FAILS.append(name)


def w(path, text, mode=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        fh.write(text)
    if mode:
        os.chmod(path, mode)


def git(cwd, *a):
    r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", cwd, *a], capture_output=True, text=True)
    assert r.returncode == 0, (a, r.stderr)
    return r.stdout.strip()


ENG = "a" * 40
BIN, FP, HOME, CB = f"{T}/bin", f"{T}/fakeproc", f"{T}/home", f"{T}/cb"
CONT, DLOG = f"{T}/containers.txt", f"{T}/docker.log"
for d in (BIN, FP, HOME):
    os.makedirs(d, exist_ok=True)
w(CONT, "")
w(DLOG, "")

# ---- fakes on PATH
w(BIN + "/docker", '''#!/usr/bin/env bash
echo "$*" >> "$FAKE_DOCKER_LOG"
[ "${FAKE_DOCKER_FAIL:-}" != 1 ] || exit 1
case "$1" in
ps) if [ "${2:-}" = "-aq" ]; then pre=${4#name=}; grep "^${pre}" "$FAKE_CONTAINERS" || true; else cat "$FAKE_CONTAINERS"; fi ;;
rm) shift; shift; for n in "$@"; do grep -vx "$n" "$FAKE_CONTAINERS" > "$FAKE_CONTAINERS.new" || true; mv "$FAKE_CONTAINERS.new" "$FAKE_CONTAINERS"; done ;;
image) if [ "${3:-}" = "--format" ]; then echo "$CAND_IMAGE_DIGEST"; fi ;;
build) sleep "${FAKE_BUILD_SLEEP:-1}"; if [ "${FAKE_BUILD_FAIL:-}" = 1 ]; then echo "[INFO] compiling 3 source files" >&2; echo "[ERROR] /build/src/Foo.java:[12,5] cannot find symbol" >&2; echo "[ERROR]   symbol: method nope()" >&2; exit 1; fi ;;
esac
exit 0
''', 0o755)
w(BIN + "/uv", f'''#!{sys.executable}
import os, sys
a = sys.argv[1:]
if a[:2] == ["python", "find"]: sys.exit(0)
if a[:1] == ["--version"]: print("uv 0.12.3 (fake)"); sys.exit(0)
i = a.index("python"); cmd = a[i + 1:]
if cmd[:2] == ["-m", "pytest"]:
    xml = next(x.split("=", 1)[1] for x in cmd if x.startswith("--junitxml="))
    bad = os.environ.get("FAKE_PYTEST_FAIL", "")
    body = "".join(f'<testcase classname="tests.test_fake" name="test_{{k}}"/>' for k in range(4))
    body += (f'<testcase classname="tests.test_fake" name="{{bad}}"><failure message="assert 1 == 2">trace</failure></testcase>' if bad else '<testcase classname="tests.test_fake" name="test_4"/>')
    open(xml, "w").write(f'<testsuite tests="5" failures="{{1 if bad else 0}}" errors="0" skipped="0">{{body}}</testsuite>')
    sys.exit(1 if bad else 0)
os.execv("{sys.executable}", ["{sys.executable}"] + cmd)
''', 0o755)
w(BIN + "/uvx", "#!/usr/bin/env bash\necho \"uvx $*\"\nexit 0\n", 0o755)
w(BIN + "/taskset", "#!/usr/bin/env bash\nshift 2\nexec \"$@\"\n", 0o755)

# ---- the fake origin: base = the tag, then branches
O = f"{T}/ArcadeData/arcadedb-python"
os.makedirs(O)
git(O, "init", "-q", "-b", "main")
w(O + "/scripts/build.sh", '''#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker build \\
        --pull \\
        --build-arg ARCADEDB_TAG="${ARCADEDB_TAG:-}" \\
        .
mkdir -p dist
"$CAND_PY" - <<'PYEOF'
import io, os, zipfile
ver, bn = os.environ["BUILD_VERSION"], os.environ["FAKE_ENGINE_BN"]
def jar(e):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for k, v in e.items(): z.writestr(k, v)
    return b.getvalue()
cl = {"com/arcadedb/python/Base.class": "x"}
if os.path.exists("src/java/com/arcadedb/python/Foo.java"): cl["com/arcadedb/python/Foo.class"] = "x"
with zipfile.ZipFile(f"dist/arcadedb_jvm-{ver}-py3-none-manylinux_2_28_x86_64.whl", "w") as z:
    z.writestr("arcadedb/jars/arcadedb-engine-26.11.1.jar", jar({"com/arcadedb/arcadedb.properties": f"buildNumber = {bn}\\n"}))
    z.writestr("arcadedb/jars/arcadedb-python-bridge-1.jar", jar(cl))
    z.writestr("arcadedb/jre/release", 'JAVA_VERSION="25.0.5"\\n')
PYEOF
''', 0o755)
w(O + "/scripts/check_test_skips.py", "import sys\nsys.exit(0)\n")
w(O + "/native/wheel/parity_wheel.py", "# stub\n")
w(O + "/tests/conftest.py", 'collect_ignore = []\nBACKEND = "jvm"\nif BACKEND != "native":\n    collect_ignore.append("test_native_only.py")\nNATIVE_NOT_APPLICABLE = {"test_jvm_only.py": "jvm"}\n')
w(O + "/tests/test_base.py", "def test_base():\n    pass\n")
w(O + "/docs/index.md", "# docs\n")
w(O + "/src/java/com/arcadedb/python/Base.java", "class Base {}\n")
git(O, "add", ".")
git(O, "commit", "-q", "-m", "base")
git(O, "tag", "26.11.1.post3")
BASE = git(O, "rev-parse", "HEAD")
for br in ("perf/388-fake", "perf/388-fake2", "perf/388-fake3"):
    git(O, "checkout", "-q", "-b", br, BASE)
    w(O + "/src/java/com/arcadedb/python/Foo.java", f"class Foo {{ /* {br} */ }}\n")
    w(O + "/tests/test_fake.py", "def test_fake():\n    pass\n")
    git(O, "add", ".")
    git(O, "commit", "-q", "-m", f"change on {br}")
SHA = {b: git(O, "rev-parse", b) for b in ("perf/388-fake", "perf/388-fake2", "perf/388-fake3")}
git(O, "checkout", "-q", "main")
subprocess.run(["git", "clone", "-q", O, f"{T}/live"], check=True, capture_output=True)


def env(**kw):
    e = dict(os.environ)
    e.update({"PATH": BIN + ":" + os.environ["PATH"], "HOME": HOME, "CAND_HOME": HOME, "LANE_HOME": HOME, "CAND_ROOT": CB, "CAND_REPO": f"{T}/live", "CAND_PY": sys.executable,
              "CAND_NOSCOPE": "1", "CAND_CPU_SLOTS": "0", "CAND_FLOOR_GB": "1", "CAND_WATCH_POLL_S": "1", "LANE_GUARD_PROC_ROOT": FP, "CAND_BASE_SHA": BASE, "CAND_ENGINE_SHA": ENG,
              "CAND_IMAGE_DIGEST": "sha256:fake", "FAKE_DOCKER_LOG": DLOG, "FAKE_CONTAINERS": CONT, "FAKE_ENGINE_BN": ENG, "FAKE_BUILD_SLEEP": "1",
              "CAND_UNTIL": time.strftime("%Y-%m-%d %H:%M", time.localtime(time.time() + 3600))})
    for k in ("FAKE_PYTEST_FAIL", "FAKE_BUILD_FAIL", "FAKE_DOCKER_FAIL", "CAND_SESSION"):
        e.pop(k, None)
    e.update(kw)
    return e


def cand(*args, timeout=180, **kw):
    r = subprocess.run(["bash", f"{KIT}/cand.sh", *args], env=env(**kw), capture_output=True, text=True, timeout=timeout)
    return r.returncode, r.stdout + r.stderr


def fake_proc(pid, argv, state="S", ppid=1):
    d = f"{FP}/{pid}"
    os.makedirs(d, exist_ok=True)
    open(d + "/cmdline", "wb").write(b"\0".join(a.encode() for a in argv) + b"\0")
    open(d + "/stat", "w").write(f"{pid} (bash) {state} {ppid} " + " ".join(["0"] * 40) + "\n")


def drop_proc(pid):
    shutil.rmtree(f"{FP}/{pid}", ignore_errors=True)


def real_procs_with(text):
    out = []
    for d in os.listdir("/proc"):
        try:
            c = open(f"/proc/{d}/cmdline", "rb").read().replace(b"\0", b" ").decode(errors="replace")
            st = open(f"/proc/{d}/stat").read().rsplit(")", 1)[1].split()[0]
        except OSError:
            continue
        if text in c and st not in ("Z", "X") and int(d) != os.getpid():
            out.append((d, c[:100]))
    return out


try:
    # ---------------- 1. the guard
    rc, out = cand("guard")
    check("guard is clean on an idle host", rc == 0 and "guard: clean" in out, out)
    w(CONT, "cand-something-native\n")
    rc, out = cand("guard")
    check("guard ignores this kit's own cand-* containers", rc == 0, out)
    w(CONT, "cli-l1tpc_arcadedb_embedded_oltp_tpch10_r3\n")
    rc, out = cand("guard")
    check("guard refuses beside a campaign cell container", rc == 1 and "docker container" in out, out)
    w(CONT, "")
    fake_proc(4242, ["bash", "qZ99.sh"])
    rc, out = cand("guard")
    check("guard refuses beside a fake solo stage (bash qZ99.sh)", rc == 1 and "campaign stage" in out, out)
    rc, out = cand("build", "perf/388-fake")
    check("build REFUSES to start beside the solo stage (exit 4) and creates no job directory", rc == 4 and not os.path.exists(CB + "/perf"), f"{rc} {out[-300:]}")
    drop_proc(4242)
    fake_proc(4300, ["python3", "-I", "~/ab-lanes/lanes.py", "run", "--run-dir", "/r", "--lane", "1"])
    rc, out = cand("guard")
    check("guard refuses beside a compare lane (lanes.py run)", rc == 1 and "compare lane" in out, out)
    drop_proc(4300)
    fake_proc(4301, ["python3", "-I", "~/ab-lanes/lanes.py", "guard"])
    check("guard does not count a lanes.py guard call as a lane", cand("guard")[0] == 0)
    drop_proc(4301)
    rc, out = cand("guard", FAKE_DOCKER_FAIL="1")
    check("guard fails closed when docker ps fails", rc == 1 and "fails closed" in out, out)
    w(CB + "/STOP", "")
    check("guard refuses while the kill switch file exists", cand("guard")[0] == 1)
    os.remove(CB + "/STOP")
    w(HOME + "/ab-lanes/STOP", "")
    check("guard refuses while the lane kit's kill switch exists", cand("guard")[0] == 1)
    os.remove(HOME + "/ab-lanes/STOP")
    rc, out = cand("build", "perf/388-fake", CAND_UNTIL="")
    check("build refuses without the dead-man deadline", rc != 0 and "CAND_UNTIL" in out, out)

    # ---------------- 2. admission
    ENV = env()
    adm = lambda job, mem, slots="0": subprocess.run([sys.executable, "-I", f"{KIT}/candlib.py", "admit", "--job", job, "--pid", str(os.getpid()), "--mem-gb", str(mem), "--floor-gb", "1", "--slots", slots],
                                                     env=ENV, capture_output=True, text=True)
    a1 = adm("j1", 1)
    check("admission gives the free slot", a1.returncode == 0 and a1.stdout.strip() == "0", a1.stderr)
    a2 = adm("j2", 1)
    check("admission refuses when every slot is busy", a2.returncode == 1 and "no free slot" in a2.stderr, a2.stderr)
    a3 = adm("j3", 1, "0 1")
    check("a second slot admits a second job", a3.returncode == 0 and a3.stdout.strip() == "1", a3.stderr)
    subprocess.run([sys.executable, "-I", f"{KIT}/candlib.py", "release", "--job", "j1"], env=ENV)
    subprocess.run([sys.executable, "-I", f"{KIT}/candlib.py", "release", "--job", "j3"], env=ENV)
    a4 = adm("j4", 100000)
    check("admission refuses when MemAvailable is below the reserve plus the floor", a4.returncode == 1 and "memory" in a4.stderr, a4.stderr)
    shutil.rmtree(CB + "/.slots", ignore_errors=True)

    # ---------------- 3. a green job and a red job on the fake branch
    rc, out = cand("run", "perf/388-fake", CAND_SIDE="jvm")
    jd = f"{CB}/perf/388-fake/{SHA['perf/388-fake'][:10]}"
    res = json.load(open(jd + "/RESULT.json")) if os.path.exists(jd + "/RESULT.json") else {}
    check("run: exit 0, JVM wheel built, worktree and plan made", rc == 0 and res.get("jvm", {}).get("state") == "built" and os.path.isdir(jd + "/wt/.git") or os.path.isfile(jd + "/wt/.git"), out[-800:])
    check("run: the bridge jar was checked for the changed Java class (none missing)", "bridge" in open(jd + "/logs/jvm-bridge-classes.txt").read() and "MISSING" not in open(jd + "/logs/jvm-bridge-classes.txt").read(), open(jd + "/logs/jvm-bridge-classes.txt").read())
    check("run: native not built because no Java changed under native/", "no native Java change" in res.get("native", {}).get("state", ""), str(res.get("native")))
    t = res.get("tests", {})
    check("run: changed and full JVM stages ran green, native stages skipped with a reason",
          t.get("jvm-changed-py312", {}).get("rc") == 0 and t.get("jvm-full-py312", {}).get("rc") == 0 and "skipped_stage" in t.get("native-changed", {}) and os.path.exists(jd + "/tests.pass"), json.dumps(t)[:500])
    check("run: the changed-file selection is on record", "JVM changed: test_fake.py" in open(jd + "/test-logs/SUMMARY.txt").read(), open(jd + "/test-logs/SUMMARY.txt").read()[:300])
    r2, o2 = cand("test", "perf/388-fake", "changed", CAND_SIDE="jvm", FAKE_PYTEST_FAIL="test_bad")
    res = json.load(open(jd + "/RESULT.json"))
    check("test with a failing test: exit 1, no tests.pass, the failing name and message are recorded",
          r2 == 1 and not os.path.exists(jd + "/tests.pass") and "test_bad" in open(jd + "/failing-tests.txt").read() and "assert 1 == 2" in json.dumps(res), o2[-600:])
    rc, tab = cand("status")
    check("status prints the table row with the first failure", "perf/388-fake" in tab and "test_bad" in tab, tab)

    # ---------------- 4. a compile error is printed first and clearly
    rc, out = cand("build", "perf/388-fake2", FAKE_BUILD_FAIL="1")
    jd2 = f"{CB}/perf/388-fake2/{SHA['perf/388-fake2'][:10]}"
    check("build failure: exit 1, the first compile error is printed (file, line, message) and kept in FIRST_ERROR.txt",
          rc == 1 and "FIRST ERROR" in out and "Foo.java:[12,5] cannot find symbol" in out and "Foo.java" in open(jd2 + "/FIRST_ERROR.txt").read(), out[-800:])
    shutil.rmtree(jd2 + "/work", ignore_errors=True)

    # ---------------- 5. the kill switch file stops a running job
    tag2 = f"perf_388-fake2-{SHA['perf/388-fake2'][:10]}"
    w(CONT, f"cand-{tag2}-native\n")
    if os.path.exists(jd2 + "/stages.log"):
        os.remove(jd2 + "/stages.log")
    p = subprocess.Popen(["bash", f"{KIT}/cand.sh", "build", "perf/388-fake2"], env=env(FAKE_BUILD_SLEEP="90"), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    t0 = time.time()
    while time.time() - t0 < 40 and not (os.path.exists(jd2 + "/stages.log") and "jvm-build start" in open(jd2 + "/stages.log").read()):
        time.sleep(0.5)
    check("a job is running its JVM build stage", os.path.exists(jd2 + "/job.pid") and bool(real_procs_with("sleep")), "")
    w(CB + "/STOP", "")
    t1 = time.time()
    try:
        p.wait(timeout=40)
    except subprocess.TimeoutExpired:
        p.kill()
    took = time.time() - t1
    os.remove(CB + "/STOP")
    for _ in range(20):
        if os.path.exists(jd2 + "/STOPPED") and not os.path.exists(jd2 + "/watch.pid") or time.time() - t1 > 20:
            break
        time.sleep(0.5)
    left = [x for x in real_procs_with(T) if "pytest" not in x[1] and "dry_test" not in x[1]]
    check(f"kill switch file stops the job in {took:.1f} s, nothing of it is left", p.poll() is not None and took < 30 and not [x for x in left if "build.sh" in x[1] or "sleep 90" in x[1]], str(left))
    check("STOPPED names the kill switch and the job's container was removed", os.path.exists(jd2 + "/STOPPED") and "kill switch" in open(jd2 + "/STOPPED").read() and f"cand-{tag2}-native" not in open(CONT).read(),
          open(jd2 + "/STOPPED").read() if os.path.exists(jd2 + "/STOPPED") else "no STOPPED")
    check("RESULT.json records that the job was stopped", "stopped" in json.load(open(jd2 + "/RESULT.json")))

    # ---------------- 6. a solo stage that appears mid-run stops the job
    jd3 = f"{CB}/perf/388-fake3/{SHA['perf/388-fake3'][:10]}"
    p = subprocess.Popen(["bash", f"{KIT}/cand.sh", "build", "perf/388-fake3"], env=env(FAKE_BUILD_SLEEP="90"), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    t0 = time.time()
    while time.time() - t0 < 40 and not (os.path.exists(jd3 + "/stages.log") and "jvm-build start" in open(jd3 + "/stages.log").read()):
        time.sleep(0.5)
    fake_proc(4999, ["bash", "qC49.sh"])
    t1 = time.time()
    try:
        p.wait(timeout=40)
    except subprocess.TimeoutExpired:
        p.kill()
    took = time.time() - t1
    for _ in range(20):
        if os.path.exists(jd3 + "/STOPPED"):
            break
        time.sleep(0.5)
    drop_proc(4999)
    check(f"a solo stage appearing mid-run stops the job in {took:.1f} s and STOPPED names it", p.poll() is not None and took < 30 and os.path.exists(jd3 + "/STOPPED") and "campaign stage" in open(jd3 + "/STOPPED").read(),
          open(jd3 + "/STOPPED").read() if os.path.exists(jd3 + "/STOPPED") else "no STOPPED")
    sl = [x for x in real_procs_with("sleep 90") if x[1].strip() == "sleep 90"]
    check("no build process (the fake docker build's `sleep 90`) of the stopped jobs is left", not sl, str(sl))

    # ---------------- 7. the queue: file order, a missing branch, the table
    shutil.rmtree(CB + "/perf/388-fake3", ignore_errors=True)
    shutil.rmtree(CB + "/perf/388-fake2", ignore_errors=True)
    shutil.rmtree(CB + "/perf/388-fake", ignore_errors=True)
    subprocess.run(["git", "-C", f"{T}/live", "worktree", "prune"], capture_output=True)
    q = f"{T}/queue.txt"
    w(q, "# order\nperf/388-fake3 | jvm | first\nperf/388-nobranch | jvm | missing\nperf/388-fake2 | native | third\n")
    rc, out = cand("queue", q)
    rows = [ln for ln in out.splitlines() if ln.startswith("| perf/")]
    check("queue: three rows in file order, the built one with passed tests, the missing one NOT RUN or failed, no exception",
          rc == 0 and len(rows) == 3 and rows[0].startswith("| perf/388-fake3") and rows[2].startswith("| perf/388-fake2") and "built" in rows[0] and "NOT RUN" in rows[1], out[-1500:])
    ql = [ln for ln in out.splitlines() if "queue item" in ln]
    check("queue logged the items in order", len(ql) >= 4 and "perf/388-fake3" in ql[0], str(ql))

    # ---------------- 8. helpers
    r = subprocess.run([sys.executable, "-I", f"{KIT}/candlib.py", "first-error", f"{T}/x.log"], capture_output=True, text=True)
    w(f"{T}/x.log", "ok line\n[INFO] compiling\n/x/Bar.java:42: error: ';' expected\n  foo()\nmore\n")
    r = subprocess.run([sys.executable, "-I", f"{KIT}/candlib.py", "first-error", f"{T}/x.log"], capture_output=True, text=True)
    check("first-error points at the javac line", "Bar.java:42: error:" in r.stdout and "line 3" in r.stdout, r.stdout)
    check("status and clean run without an exception", cand("status")[0] == 0 and cand("clean", "perf/388-fake3")[0] == 0)
finally:
    for _ in range(30):                      # a watcher exits up to a few seconds after its job
        left = [x for x in real_procs_with(T) if "dry_test" not in x[1] and "pytest" not in x[1]]
        if not left:
            break
        time.sleep(0.5)
    check("no process of the dry run is left", not left, str(left))
    shutil.rmtree(T, ignore_errors=True)
    print(f"\n{N - len(FAILS)} passed, {len(FAILS)} failed")
    sys.exit(1 if FAILS else 0)
