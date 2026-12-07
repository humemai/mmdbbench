"""Drive TpchMemPhases on the pin and main jar sets, both JDKs, arms interleaved run by run.

Each run: one container on cores 0-3, -m 6g --memory-swap 6g (8g in the refresh; see CAP_GIB), -Xms4g -Xmx4g, NMT summary,
GC log, a fresh database under ~/hunt-work. A host thread samples the container cgroup's memory.stat (anon, file)
and memory.current every 0.25 s, like the refresh's peak-anon sampler, into samples.tsv beside the run's output.
Records from harness.py (memory budget wait, clocks, temperature, throttling, PSI, swap-in) go to out/runs.jsonl.
Run the driver on cores 12-15.
Usage: python p2_drive.py <reps> <variant> [lib ...] [--jdks 25,21]
  variant: base | pretouch (-XX:+AlwaysPreTouch: the whole heap touched at start, so what differs is off-heap)
           | nosplit (-Darcadedb.queryParallelScanPagesPerUnit=0: main's single-bucket page-range split off)
"""
import json
import os
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from harness import GiB, run_measured  # noqa: E402

WORK = os.path.expanduser("~/hunt-work/p-slot-20261004/p2")
LIBS = {"oct": os.path.expanduser("~/build-scratch/hunt-schema/lib-oct"),
        "98a1": os.path.expanduser("~/build-scratch/hunt-schema/lib-98a1")}
JDKS = {"25": ("eclipse-temurin:25-jdk", ["-XX:+UseCompactObjectHeaders"]), "21": ("eclipse-temurin:21-jdk", [])}
OUT = os.path.join(HERE, "out")
# The bindings' JVM defaults (jvm.py) plus the lane's heap and durability flags (l1_tpc.py ArcadeTPC.connect).
BASE_JVM = ["-Darcadedb.txWalFlush=0", "--add-modules=jdk.incubator.vector",
            "-Djava.awt.headless=true", "--enable-native-access=ALL-UNNAMED", "-Dfile.encoding=UTF8",
            "--add-opens=java.base/java.util.concurrent.atomic=ALL-UNNAMED",
            "--add-opens=java.base/java.nio.channels.spi=ALL-UNNAMED", "--add-opens=java.base/java.lang=ALL-UNNAMED",
            "-Dpolyglot.engine.WarnInterpreterOnly=false", "-XX:NativeMemoryTracking=summary"]

# Scale knobs for a reduced exploration (defaults are the refresh's cell: 4 GB heap, 8 GB cap, all SF1 rows).
HEAP = os.environ.get("P2_HEAP", "4g")
# 6 GiB from 2026-10-04 18:16 KST (coordinator: the laptop's swap is full; the refresh's tpch1 peak anon was 4,667
# MiB, so 6g does not constrain it; a run that hits the cap is reported and the campaign stops, never raised).
CAP_GIB = int(os.environ.get("P2_CAP_GIB", "6"))
DATA = os.environ.get("P2_DATA", "data")
TAG = os.environ.get("P2_TAG", "")
VARIANTS = {"base": [], "pretouch": ["-XX:+AlwaysPreTouch"], "nosplit": ["-Darcadedb.queryParallelScanPagesPerUnit=0"]}
args = sys.argv[1:]
jdks = ("25", "21")
if "--jdks" in args:
    i = args.index("--jdks")
    jdks = tuple(args[i + 1].split(","))
    del args[i:i + 2]
reps = int(args[0])
# args[1]: one variant (then libs follow, default oct and 98a1) or a comma list of variant:lib arms
if ":" in args[1]:
    arms = [tuple(a.split(":")) for a in args[1].split(",")]
else:
    arms = [(args[1], lib) for lib in (args[2:] or ["oct", "98a1"])]
variant = "+".join(sorted({v for v, _ in arms}))
libs = [l for _, l in arms]
os.makedirs(OUT, exist_ok=True)
logf = open(os.path.join(OUT, "drive.log"), "a")


def log(msg):
    print(msg, flush=True)
    logf.write(msg + "\n")
    logf.flush()


def own_stall(rec):
    """The container's own memory stall: cg_psi_some_us of the last SNAP line (cumulative since it started)."""
    last = None
    with open(rec["log"]) as f:
        for line in f:
            if line.startswith("SNAP "):
                last = json.loads(line[5:])
    return None if last is None else last.get("cg_psi_some_us")


def sampler(cidfile, path, stop):
    cid = None
    while not stop.is_set() and cid is None:
        try:
            with open(cidfile) as f:
                cid = f.read().strip() or None
        except OSError:
            pass
        time.sleep(0.05)
    if cid is None:
        return
    cg = f"/sys/fs/cgroup/system.slice/docker-{cid}.scope"
    events = None
    with open(path, "w") as out:
        out.write("epoch_ms\tanon\tfile\tcurrent\n")
        seen = False
        while not stop.is_set():
            try:
                with open(cg + "/memory.stat") as f:
                    st = dict(line.split() for line in f)
                with open(cg + "/memory.current") as f:
                    cur = f.read().strip()
                with open(cg + "/memory.events") as f:
                    events = f.read()
                out.write(f"{int(time.time() * 1000)}\t{st['anon']}\t{st['file']}\t{cur}\n")
                seen = True
            except OSError:
                if seen:
                    break
            time.sleep(0.25)
    if events is not None:
        with open(os.path.join(os.path.dirname(path), "memory.events.txt"), "w") as f:
            f.write(events)


log(f"=== start {time.strftime('%Y-%m-%dT%H:%M:%S')} reps={reps} arms={arms} jdks={jdks} "
    f"heap={HEAP} cap={CAP_GIB}g data={DATA} tag={TAG!r}")
for rep in range(reps):
    for jdk in jdks:
        order = arms if rep % 2 == 0 else arms[::-1]
        for variant, lib in order:
            prior = []
            if os.path.exists(os.path.join(OUT, "runs.jsonl")):
                prior = [r for r in map(json.loads, open(os.path.join(OUT, "runs.jsonl")))
                         if (r["variant"], r["lib"], r["jdk"], r["rep"], r.get("tag", "")) == (variant, lib, jdk, rep, TAG)]
            if any(r["clean"] for r in prior) or len(prior) >= 3:
                log(f"skip {variant}-{lib}-jdk{jdk}-r{rep}: {len(prior)} attempt(s) already recorded")
                continue
            for attempt in range(len(prior), 3):
                label = f"{TAG}{variant}-{lib}-jdk{jdk}-r{rep}" + (f"-a{attempt}" if attempt else "")
                rundir = os.path.join(WORK, "runs", label)
                outdir = os.path.join(OUT, label)
                os.makedirs(rundir, exist_ok=True)
                os.makedirs(outdir, exist_ok=True)
                cidfile = os.path.join(rundir, "cid")
                if os.path.exists(cidfile):
                    os.remove(cidfile)
                image, extra = JDKS[jdk]
                jvm = [f"-Xms{HEAP}", f"-Xmx{HEAP}"] + BASE_JVM + extra + VARIANTS[variant] + \
                    ["-Xlog:gc*:file=/o/gc.log:uptime,level,tags"]
                cmd = ["docker", "run", "--rm", "--cidfile", cidfile, "--cpuset-cpus", "0-3", "-m", f"{CAP_GIB}g",
                       "--memory-swap", f"{CAP_GIB}g", "--user", f"{os.getuid()}:{os.getgid()}", "-e", "HOME=/r",
                       "-v", f"{LIBS[lib]}:/jars:ro", "-v", f"{WORK}/cls:/cls:ro", "-v", f"{WORK}/{DATA}:/data:ro",
                       "-v", f"{rundir}:/r", "-v", f"{outdir}:/o", "-w", "/r", image,
                       "java", *jvm, "-cp", "/jars/*:/cls", "TpchMemPhases", "/r/db", "/data", "/o", "5"]
                stop = threading.Event()
                th = threading.Thread(target=sampler, args=(cidfile, os.path.join(outdir, "samples.tsv"), stop),
                                      daemon=True)
                th.start()
                rec = run_measured(cmd, CAP_GIB * GiB, label, os.path.join(outdir, "stdout.log"), log=log, tries=1,
                                   timeout=3 * 3600, own_stall=own_stall)[0]
                stop.set()
                th.join()
                rec["attempt"] = attempt
                with open(os.path.join(OUT, "runs.jsonl"), "a") as f:
                    f.write(json.dumps({"rep": rep, "jdk": jdk, "lib": lib, "variant": variant, "tag": TAG, "heap": HEAP,
                                        "cap_gib": CAP_GIB, "cmd": cmd, **rec}) + "\n")
                os.system(f"rm -rf {rundir}/db")
                # THE CAP RULE: an OOM, or anon within 5% of the cap, ends the campaign (never raise the cap).
                ev = {}
                evp = os.path.join(outdir, "memory.events.txt")
                if os.path.exists(evp):
                    ev = dict((k, int(v)) for k, v in (line.split() for line in open(evp)))
                peak_anon = 0
                sp = os.path.join(outdir, "samples.tsv")
                if os.path.exists(sp):
                    with open(sp) as f:
                        next(f, None)
                        peak_anon = max((int(line.split()[1]) for line in f), default=0)
                log(f"{label} memory.events {ev} peak anon {peak_anon / 1048576:.0f} MiB of a {CAP_GIB} GiB cap")
                if ev.get("oom", 0) or ev.get("oom_kill", 0) or peak_anon >= 0.95 * CAP_GIB * GiB:
                    log(f"CAP HIT on {label}: stopping, the cap is not raised")
                    sys.exit(3)
                if rec["clean"] or rec["rc"] != 0:
                    break
log(f"=== done {time.strftime('%Y-%m-%dT%H:%M:%S')}")
