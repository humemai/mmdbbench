#!/usr/bin/env python3
"""study.py PHASE OUTDIR: the rounds of the jv771-pr866 study (README.md). Every timed run is one fresh JVM (build workloads) or one JMH run
(six forks) with the jar and provider of its arm; each JVM's PROV line is checked against the arm. run_ab.sh checks the pins and calls
this file. Standard library only. PHASE: smoke (one round at the smallest sizes), dry (the same, no temperature gate, no noise rule),
main (the study). Exit status: analyze.py's (0 every figure read, 3 a figure not read), 4 a run failed a check or did not finish."""
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import analyze as report  # noqa: E402  (the kit's own file, covered by SHA256SUMS)

# the mini's Worker halts every timed lane when a command line matches one of these: refuse before starting such a process
FORBIDDEN = ("runner.py",)
# arm: (jar key, forced provider). A = main Panama (the base), B = PR 866 native, C = main native (the gap of the first study), Z = A again
ARMS = {"A": ("main", "panama"), "B": ("pr", "native"), "C": ("main", "native"), "Z": ("main", "panama")}
# every order is followed by its reverse (ABBA), so each pair of arms runs equally often in both orders over two rounds
ORDERS = ("ABCZ", "ZCBA", "BZAC", "CAZB", "CBAZ", "ZABC", "AZBC", "CBZA", "BACZ", "ZCAB")
CLASSES = {"panama": ("PanamaVectorizationProvider", "ArrayVectorFloat"), "native": ("NativeVectorizationProvider", "MemorySegmentVectorFloat")}
SIZES = {  # phase: workload parameters; smoke and dry prove the set-up and measure nothing
    "main": {"b128": {"warm": 1, "passes": 2}, "b768": {"warm": 1, "passes": 2}, "jmh": "-f 1 -wi 3 -w 2s -i 5 -r 2s"},
    "smoke": {"b128": {"n": 5000, "queries": 200, "warm": 1, "passes": 1}, "b768": {"n": 2000, "queries": 100, "warm": 1, "passes": 1},
              "jmh": "-f 1 -wi 1 -w 1s -i 1 -r 1s"},
}
SIZES["dry"] = SIZES["smoke"]
# expected seconds of one unit (four runs) before the first one of its kind has finished, for the deadline rule only
EST_S = {"b128": 360, "jmh": 520, "b768": 200}
TIMEOUT_S = {"b128": 900, "jmh": 600, "b768": 900}
THREADS = 2


def env(name: str) -> str:
    return os.path.expandvars(os.environ[name])


def cpus_allowed() -> str:
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith("Cpus_allowed_list:"):
            return line.split(":", 1)[1].strip()
    raise SystemExit("cannot read Cpus_allowed_list")


def expand(cpu_list: str) -> list[int]:
    out: list[int] = []
    for part in cpu_list.split(","):
        a, _, b = part.partition("-")
        out.extend(range(int(a), int(b or a) + 1))
    return out


def package_temp_c() -> int:
    for z in sorted(Path("/sys/class/thermal").glob("thermal_zone*")):
        try:
            if (z / "type").read_text().strip() == "x86_pkg_temp":
                return int((z / "temp").read_text()) // 1000
        except OSError:
            continue
    return -1


def throttle(cpus: list[int], kind: str):
    """The summed throttle time (ms) of the cpus, kind core or package; None when any of them cannot be read."""
    total = 0
    for c in cpus:
        try:
            total += int(Path(f"/sys/devices/system/cpu/cpu{c}/thermal_throttle/{kind}_throttle_total_time_ms").read_text())
        except (OSError, ValueError):
            return None
    return total


def gate(phase: str) -> tuple[int, float]:
    """Settle for JV_SETTLE_S, then wait until the package is at most JV_GATE_C, JV_GATE_MAX_S in all; the run starts after that and the
    temperature is recorded. Every run starts after the same pause, so the two runs of a pair start from the same cooling state."""
    limit, cap = int(env("JV_GATE_C")), int(env("JV_GATE_MAX_S"))
    start = time.monotonic()
    if phase != "dry":
        time.sleep(int(env("JV_SETTLE_S")))
    while phase != "dry" and package_temp_c() > limit and time.monotonic() - start < cap:
        time.sleep(3)
    return package_temp_c(), time.monotonic() - start


def command(phase: str, wl: str, arm: str, out: Path, name: str) -> tuple[list[str], dict]:
    w = Path(env("JV_W"))
    jar_key, provider = ARMS[arm]
    jar = w / "dist" / env("JV_JAR_MAIN" if jar_key == "main" else "JV_JAR_PR")
    cp = ":".join([str(w / "classes" / jar_key), str(jar), *sorted(str(p) for p in (w / "dist" / "deps").glob("*.jar"))])
    java = str(w / "jdk25" / "bin" / "java")
    tmp = out / "tmp"
    vec = ["--add-modules=jdk.incubator.vector", "--enable-native-access=ALL-UNNAMED", f"-Djvector.vectorization_provider={provider}",
           f"-Djava.io.tmpdir={tmp}"]
    want = {"jar": jar.name, "provider": provider}
    if wl == "jmh":
        # default object headers, as in the 2026-10-22 and 2026-11-03 JMH runs
        argv = [java, "-Xmx1g", f"-Djava.io.tmpdir={tmp}", "-cp", cp, "org.openjdk.jmh.Main", "NativeDistanceBenchmark",
                *SIZES[phase]["jmh"].split(), "-rf", "json", "-rff", str(out / "runs" / f"{name}.json"), "-jvmArgs", " ".join(["-Xmx1g", *vec])]
        return argv, want
    dim = 128 if wl == "b128" else 768
    s = SIZES[phase][wl]
    n = s.get("n", int(env(f"JV_N{dim}")))
    nq = s.get("queries", int(env(f"JV_Q{dim}")))
    ngt = min(int(env("JV_NGT")), nq)
    stem = w / "data" / ("sift128" if dim == 128 else "c768")
    # compact object headers, as in the JvRepro runs of datastax/jvector#771
    argv = [java, "-Xmx2g", "-XX:+UseCompactObjectHeaders", *vec, f"-Djv.dim={dim}", f"-Djv.queries={nq}", f"-Djv.gt={ngt}", "-cp", cp, "JvBench",
            str(n), f"{stem}.base.fvecs", f"{stem}.query.fvecs", f"{stem}.gt.ivecs", str(s["warm"]), str(s["passes"]), str(THREADS)]
    want["n"] = n
    return argv, want


def check_prov(lines: list[str], want: dict, ncpus: int, expected: int) -> list[str]:
    """Every PROV line of a run against its arm: provider, vector class, jar, mapped library and its sum, Highway tier, JDK, cpus."""
    # JMH prints the line of a fork's setup behind its "# Warmup Iteration 1: " prefix
    got = [ln[ln.index("PROV ") :] for ln in lines if "PROV " in ln]
    why = [] if len(got) == expected else [f"{len(got)} PROV lines, {expected} wanted"]
    provider, vector = CLASSES[want["provider"]]
    for ln in got:
        f = dict(t.split("=", 1) for t in ln.split()[1:])
        pairs = [("provider", provider), ("vector", vector), ("property", want["provider"]), ("jar", want["jar"]), ("java", env("JV_RUNTIME")),
                 ("cpus", str(ncpus))]
        why += [f"{k}={f.get(k)} wanted {v}" for k, v in pairs if f.get(k) != v]
        if want["provider"] == "panama":
            if f.get("libs") != "none" or f.get("isa") != "none":
                why.append(f"a Panama run mapped {f.get('libs')} isa {f.get('isa')}")
        else:
            sha = env("JV_LIB_MAIN_SHA256" if want["jar"] == env("JV_JAR_MAIN") else "JV_LIB_PR_SHA256")
            libs = f.get("libs", "none").split(",")
            if len(libs) != 1 or not libs[0].endswith("@" + sha) or "/libjvector-x86_64" not in libs[0]:
                why.append(f"native run mapped {libs}, wanted one libjvector-x86_64 with sha256 {sha}")
            if "avx2" not in f.get("isa", "").lower():
                why.append(f"Highway tier {f.get('isa')}, wanted avx2")
    return sorted(set(why))


def run_jvm(argv: list[str], result: Path, errors: Path, timeout_s: int) -> tuple[int, int]:
    """(exit code, max RSS in KiB of the largest process) of one run; 124 when it ran past timeout_s and was killed."""
    killed = threading.Event()
    clean_env = {k: v for k, v in os.environ.items() if k not in ("JVECTOR_MAX_ISA", "JAVA_TOOL_OPTIONS", "JDK_JAVA_OPTIONS", "_JAVA_OPTIONS")}
    with open(result, "w") as o, open(errors, "w") as e:
        p = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=o, stderr=e, env=clean_env, cwd=result.parent.parent / "tmp",
                             start_new_session=True)

        def kill() -> None:
            killed.set()
            try:
                os.killpg(p.pid, 9)
            except ProcessLookupError:
                pass

        timer = threading.Timer(timeout_s, kill)
        timer.start()
        try:
            _, status, usage = os.wait4(p.pid, 0)
        finally:
            timer.cancel()
        p.returncode = os.waitstatus_to_exitcode(status)
    return (124 if killed.is_set() else p.returncode), usage.ru_maxrss


def one_run(out: Path, phase: str, rnd: int, wl: str, arm: str) -> dict:
    name = f"r{rnd:02d}.{wl}.{arm}"
    result, errors, meta_path = out / "runs" / f"{name}.txt", out / "runs" / f"{name}.stderr", out / "runs" / f"{name}.meta.json"
    argv, want = command(phase, wl, arm, out, name)
    for a in argv:
        if any(x in a for x in FORBIDDEN):
            raise SystemExit(f"refused: an argument matches a pattern that halts the timed lanes: {a}")
    cpus = cpus_allowed()
    lane = expand(cpus)
    temp, waited = gate(phase)
    core0, pkg0, t0 = throttle(lane, "core"), throttle(lane[:1], "package"), time.time()
    rc, rss = run_jvm(argv, result, errors, TIMEOUT_S[wl])
    t1 = time.time()
    core1, pkg1 = throttle(lane, "core"), throttle(lane[:1], "package")
    core = None if core0 is None or core1 is None else core1 - core0
    pkg = None if pkg0 is None or pkg1 is None else pkg1 - pkg0
    text = result.read_text(errors="replace")
    lines = text.splitlines()
    why = check_prov(lines, want, len(lane), 6 if wl == "jmh" else 1)
    values: dict = {}
    try:
        if wl == "jmh":
            rows = json.loads((out / "runs" / f"{name}.json").read_text())
            for r in rows:
                values[f"{r['benchmark'].rsplit('.', 1)[1]}-{r['params']['dim']}"] = r["primaryMetric"]["score"]
            if sorted(values) != sorted(report.JMH_FIGURES) or not all(v > 0 for v in values.values()):
                why.append(f"JMH results are {sorted(values)}")
        else:
            tag = {ln.split()[0]: dict(t.split("=", 1) for t in ln.split()[1:]) for ln in lines if ln.startswith(("BUILD ", "SEARCH "))}
            values = {"build_s": float(tag["BUILD"]["seconds"]), "p50_us": float(tag["SEARCH"]["p50_us"]), "qps": float(tag["SEARCH"]["qps_mt"]),
                      "mean_us": float(tag["SEARCH"]["mean_us"]), "p99_us": float(tag["SEARCH"]["p99_us"]), "recall": float(tag["SEARCH"]["recall"])}
            if int(tag["BUILD"]["nodes"]) != want["n"] or "DONE" not in lines or not min(values["build_s"], values["p50_us"], values["qps"]) > 0:
                why.append("the BUILD, SEARCH or DONE line has an impossible value or is missing")
    except (OSError, KeyError, ValueError) as x:
        why.append(f"cannot read the run: {type(x).__name__} {x}")
    meta = {"name": name, "round": rnd, "wl": wl, "arm": arm, "rc": rc, "t0": t0, "t1": t1, "pkg_c": temp,
            "gate_waited_s": round(waited, 1), "throttle_ms": core, "package_throttle_ms": pkg, "max_rss_kb": rss, "cpus": cpus,
            "values": values, "why": why, "prov": [ln for ln in lines if ln.startswith("PROV ")][:1], "argv": argv}
    meta_path.write_text(json.dumps(meta) + "\n")
    took = "" if phase != "main" else f" {t1 - t0:.0f}s"  # the smoke and the dry run show no time of one arm
    print(f"{time.strftime('%H:%M:%S')} {name} rc={rc}{took} temp={temp} waited={waited:.0f}s throttle_ms={core} package_throttle_ms={pkg} "
          f"rss_mb={rss // 1024} {'; '.join(why)}", flush=True)
    return meta


def stop(out: Path, text: str) -> None:
    print(f"STOP: {text}", flush=True)
    (out / "analysis.txt").write_text(f"STOPPED: {text} (report nothing)\n")
    raise SystemExit(4)


def run_unit(out: Path, phase: str, rnd: int, wl: str, limit: float, est: dict) -> None:
    name = f"r{rnd:02d}.{wl}"
    marker = out / "units" / f"{name}.done"
    if marker.is_file():
        print(f"skip unit {name} (done)", flush=True)
        return
    if time.time() + est[wl] > limit:
        print(f"unit {name} not started: expected {est[wl]:.0f}s, {max(0, limit - time.time()):.0f}s left before the deadline", flush=True)
        return
    # a unit runs in one piece: the runs of an unfinished one are removed and it starts again
    for old in (out / "runs").glob(f"{name}.*"):
        old.unlink()
    order = ORDERS[(rnd - 1 + 2 * report.WLS.index(wl)) % len(ORDERS)]
    print(f"unit {name} order {order}", flush=True)
    began = time.time()
    runs = []
    for arm in order:
        meta = one_run(out, phase, rnd, wl, arm)
        if meta["rc"] != 0 or meta["why"]:
            stop(out, f"run {meta['name']} failed: rc={meta['rc']} {meta['why']}")
        runs.append(meta["name"])
    est[wl] = time.time() - began
    marker.write_text(json.dumps({"round": rnd, "wl": wl, "order": order, "runs": runs, "seconds": est[wl]}) + "\n")


def main(argv: list[str]) -> int:
    phase, out = argv[0], Path(argv[1]).resolve()
    for d in ("runs", "units", "tmp"):
        (out / d).mkdir(parents=True, exist_ok=True)
    limit = time.time() + float(env("JV_DEADLINE_H")) * 3600
    if os.environ.get("NIGHT_DEADLINE"):
        limit = min(limit, float(os.environ["NIGHT_DEADLINE"]) - 600)
    est = dict(EST_S)
    for marker in sorted((out / "units").glob("*.done")):
        u = json.loads(marker.read_text())
        est[u["wl"]] = u["seconds"]
    if phase != "main":
        est = {k: 60 for k in est}
    rounds, maxr = (int(env("JV_ROUNDS")), int(env("JV_MAXR"))) if phase == "main" else (1, 1)
    first = 0 if phase == "main" else 1
    for rnd in range(first, rounds + 1):
        for wl in report.WLS:
            run_unit(out, phase, rnd, wl, limit, est)
    rnd = rounds
    while rnd < maxr:
        short = report.short_workloads(out, phase)
        if not short:
            break
        print(f"fewer than {env('JV_WANT')} clean pairs in {', '.join(short)}: two more rounds of those", flush=True)
        for extra in (rnd + 1, rnd + 2):
            for wl in short:
                if extra <= maxr:
                    run_unit(out, phase, extra, wl, limit, est)
        rnd += 2
    return report.write(out, phase)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
