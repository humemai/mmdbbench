#!/usr/bin/env python3
"""study.py PHASE OUTDIR: the rounds of tiervec#16. Every timed run is one fresh JVM of the harness (MergeGenerations): it builds the base,
runs the generations in one merge mode, and measures. PREREG.md has the question, the figures, and the rules; run_ab.sh checks the pins and
calls this file. Standard library only. INS_DRYRUN=1 replaces the JVM with a stand-in that writes made-up result files and GC logs (it tests
this file and report.py, it measures nothing); INS_DRY_FAULT=throttle|aa|fail injects one kind of failure into the stand-in.
Exit status: report.py's (0 read, 2 INVALID, 3 WEAK), 4 a run failed."""
import json
import os
import random
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import report  # noqa: E402  (the kit's own file, covered by SHA256SUMS)

# the Worker halts every timed lane when a command line matches one of these: refuse before starting such a process
FORBIDDEN = re.compile(r"runner\.py|q[VN][0-9]{2}\.sh")
DRY = os.environ.get("INS_DRYRUN") == "1"
FAULT = os.environ.get("INS_DRY_FAULT", "")
JVM_FLAGS = ["-Xms6g", "-Xmx6g", "-Xmn512m", "-XX:+UseG1GC", "-XX:+AlwaysPreTouch"]
THREADS = 2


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
    for d in sorted(Path("/sys/class/hwmon").glob("hwmon*")):
        try:
            if (d / "name").read_text().strip() == "coretemp":
                return int((d / "temp1_input").read_text()) // 1000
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


def delta(before, after):
    return None if before is None or after is None else after - before


def gate() -> tuple[int, float]:
    """Wait until the package is at most INS_GATE_C, at most 600 s; the run goes on after that and its start temperature is recorded."""
    limit = int(os.environ["INS_GATE_C"])
    start = time.monotonic()
    while not DRY and package_temp_c() > limit and time.monotonic() - start < 600:
        time.sleep(10)
    return package_temp_c(), time.monotonic() - start


def argv_of(cfg: dict, cell: str, arm: str, result: Path, gc_log: Path, label: str) -> list[str]:
    add, delete = report.CELLS[cell]
    jvm = [os.environ.get("INS_JVM", "java"), *JVM_FLAGS, f"-Xlog:gc:file={gc_log}:uptimemillis,level,tags", "--add-modules", "jdk.incubator.vector",
           "--enable-native-access=ALL-UNNAMED", "-cp", os.environ.get("INS_CLASSES", "classes"), "ai.humem.tiervec.MergeGenerations"]
    args = ["--data", f"{os.environ.get('INS_DATA_ROOT', 'data')}/real1m", "--base", str(cfg["base"]), "--add-pct", str(add), "--delete-pct", str(delete),
            "--generations", str(cfg["generations"]), "--merge-mode", report.MODE[arm], "--seed", "42", "--queries", str(cfg["queries"]), "--k", "10",
            "--ef", "100", "--efc", "200", "--m", "16", "--build-threads", str(THREADS), "--reps", str(cfg["reps"]), "--host-label", label,
            "--out", str(result)]
    return jvm + args


def check_result(cfg: dict, cell: str, arm: str, result: Path, gc_log: Path, cpus: str) -> list[str]:
    """Why a run does not count; empty when it does."""
    if not result.is_file():
        return ["no result file"]
    try:
        d = report.parse(result, gc_log)
    except (ValueError, KeyError) as e:
        return [f"cannot read the run: {e}"]
    mode = report.MODE[arm]
    add, delete = report.CELLS[cell]
    why = []
    if d["last"] != "GEN-END":
        why.append("no GEN-END")
    if not d["summary"].startswith("GEN-SUMMARY status=OK failures=0"):
        why.append("GEN-SUMMARY is not OK")
    if "kernels=vector" not in d["vector"]:
        why.append("the vector kernels were not in use")
    if f" cpusAllowedList={cpus} " not in d["cpu"]:
        why.append(f"the JVM did not run on the cores {cpus}")
    missing = [f for f in JVM_FLAGS if f not in d["jvm"]]
    if missing:
        why.append(f"the JVM did not get the flags {missing}")
    want = {"merge-mode": mode, "add-pct": str(add), "delete-pct": str(delete), "base": str(cfg["base"]), "generations": str(cfg["generations"])}
    got = {k: d["params"].get(k) for k in want}
    if got != want:
        why.append(f"the PARAMS line says {got}")
    if f"mergeMode={mode.upper()}" not in d["config"]:
        why.append("the CONFIG line does not have the merge mode of the arm")
    if len(d["gens"]) != cfg["generations"]:
        why.append(f"{len(d['gens'])} GEN lines")
    for gen in d["gens"]:
        expected = gen["added"] if mode == "insert" else gen["live"]
        if gen["built"] != expected:
            why.append(f"generation {gen['g']} built {gen['built']} rows, {mode} builds {expected}")
    if not d["truth"] or d["truth"].get("mismatchedQueries") != "0":
        why.append("the TRUTH-CHECK line is missing or has a mismatch")
    if not d["final"]:
        why.append("no SEARCH-FINAL line")
    return why


def one_run(cfg: dict, out: Path, cell: str, arm: str, name: str, label: str) -> dict:
    result, gc_log, meta_path = out / "runs" / f"{name}.txt", out / "runs" / f"{name}.gc.log", out / "runs" / f"{name}.meta.json"
    if meta_path.is_file():
        meta = json.loads(meta_path.read_text())
        if meta["rc"] == 0 and not meta["why"]:
            print(f"skip {name} (done)", flush=True)
            return meta
    result.unlink(missing_ok=True)
    gc_log.unlink(missing_ok=True)
    argv = argv_of(cfg, cell, arm, result, gc_log, label)
    for a in argv:
        if FORBIDDEN.search(a):
            raise SystemExit(f"refused: an argument matches a pattern that halts the timed lanes: {a}")
    temp, waited = gate()
    cpus = cpus_allowed()
    lane = expand(cpus)
    core0, pkg0, t0 = throttle(lane, "core"), throttle(lane, "package"), time.time()
    if DRY:
        rc = fake_run(cfg, cell, arm, name, result, gc_log, cpus, argv)
    else:
        with open(out / "runs" / f"{name}.log", "w") as log:
            try:
                rc = subprocess.run(argv, stdout=log, stderr=subprocess.STDOUT, timeout=cfg["timeout_s"]).returncode
            except subprocess.TimeoutExpired:
                rc = 124
    t1 = time.time()
    core, pkg = delta(core0, throttle(lane, "core")), delta(pkg0, throttle(lane, "package"))
    if DRY:
        # the stand-in has no sensors: zero throttling, unless a fault asks for it
        t1 = t0 + 100.0
        core, pkg = (5000 if FAULT == "throttle" and arm == "INS" and not name.endswith("r01") else 0), 0
    meta = {"cell": cell, "arm": arm, "name": name, "rc": rc, "t0": t0, "t1": t1, "pkg_c_start": temp, "gate_wait_s": round(waited, 1),
            "throttle_ms": core, "package_throttle_ms": pkg, "cpus": cpus, "why": check_result(cfg, cell, arm, result, gc_log, cpus), "argv": argv}
    meta_path.write_text(json.dumps(meta) + "\n")
    print(f"{time.strftime('%H:%M:%S')} {name} rc={rc} {t1 - t0:.0f}s temp={temp} throttle_ms={core} package_throttle_ms={pkg} {'; '.join(meta['why'])}", flush=True)
    return meta


def round_order(k: int) -> list[tuple[str, str]]:
    """The units of round k: the cells rotated by one per round, and the arms inside a cell rotated by one per round, so the arms of a pair
    run next to each other."""
    cells = list(report.CELLS)
    i = (k - 1) % len(cells)
    units = []
    for cell in cells[i:] + cells[:i]:
        arms = report.ARMS[cell]
        j = (k - 1) % len(arms)
        units += [(cell, a) for a in arms[j:] + arms[:j]]
    return units


def fake_run(cfg: dict, cell: str, arm: str, name: str, result: Path, gc_log: Path, cpus: str, argv: list[str]) -> int:
    """Dry run only: a result file and a GC log in the formats of the harness with made-up figures."""
    add, delete = report.CELLS[cell]
    mode = report.MODE[arm]
    r = random.Random(name)
    if FAULT == "fail" and name == "a10d00.INS.r02":
        return 1
    n_add = cfg["base"] * add // 100
    p50 = 800.0 * r.uniform(0.995, 1.005) * (1.2 if FAULT == "aa" and arm == "REBaa" else 1.0)
    lines = ["GEN-RESULT format=1 harness=ai.humem.tiervec.MergeGenerations",
             f'CPU model="dry" cpusAllowedList={cpus} availableProcessors=2',
             f"JVM maxHeapMiB=6144 collectors=dry args=[{', '.join(a for a in argv if a.startswith('-X'))}]",
             "VECTORAPI module=true kernels=vector lanes=8 scalarProperty=null",
             f"PARAMS add-pct={add} base={cfg['base']} delete-pct={delete} generations={cfg['generations']} merge-mode={mode}",
             f"DATA rows={cfg['base'] + cfg['generations'] * n_add} base={cfg['base']} addPerGeneration={n_add} queries={cfg['queries']} dim=768 orderCrc={add:08x} first1000Crc=0000abcd loadSeconds=1.0",
             f"CONFIG Config[dry mergeMode={mode.upper()}]",
             f"BASE rows={cfg['base']} seconds=80.0 segments=1"]
    log = ["[5ms][info][gc] Using G1"]
    live, clock, number = cfg["base"], 100000, 0
    for g in range(1, cfg["generations"] + 1):
        deleted = round(live * delete / 100)
        live = live - deleted + n_add
        merge_s = (100.0 if mode == "rebuild" else 20.0) * r.uniform(0.99, 1.01)
        before, start = clock, clock + 400
        end = start + int(merge_s * 1000)
        after = end + 400
        peak = (2000 if mode == "rebuild" else 1900) + 10 * g + r.randint(-3, 3)
        for at, kind, high in ((before + 390, "Pause Full (System.gc())", 900), (start + 100, "Pause Young (Normal) (G1 Evacuation Pause)", peak - 200),
                               (end - 100, "Pause Young (Concurrent Start) (G1 Humongous Allocation)", peak), (after - 5, "Pause Full (System.gc())", peak - 100)):
            log.append(f"[{at}ms][info][gc] GC({number}) {kind} {high}M->{high // 2}M(6144M) 10.000ms")
            number += 1
        recall = 0.98 + r.uniform(-0.001, 0.001)
        lines.append(f"GEN g={g} deleted={deleted} added={n_add} live={live} rowsBefore={live + deleted} built={n_add if mode == 'insert' else live} sealSeconds=1.000"
                     f" mergeSeconds={merge_s:.3f} uptimeGcBeforeMs={before} uptimeStartMs={start} uptimeEndMs={end} uptimeGcAfterMs={after} gcCount=2 gcMillis=20"
                     f" bytesHeld=1000 recall={recall:.5f} recallMin=0.50")
        clock = after + 5000
    lines += [f"TRUTH-CHECK mismatchedQueries=0 rescans=0 queries={cfg['queries']}",
              f"SEARCH-FINAL k=10 ef=100 live={live} segments=1 recall=0.98000 p50us={p50:.1f} p99us={2 * p50:.1f} meanUs={1.1 * p50:.1f} samples=5000",
              "MEMORY end rssPeakMB=7000", "GEN-SUMMARY status=OK failures=0 wallSeconds=1", "GEN-END"]
    result.write_text("\n".join(lines) + "\n")
    gc_log.write_text("\n".join(log) + "\n")
    return 0


def main() -> int:
    phase, out = sys.argv[1], Path(sys.argv[2]).resolve()
    cfg = report.PHASES[phase]
    (out / "runs").mkdir(parents=True, exist_ok=True)
    label = f"mini-i9-12900HK-{os.environ.get('HUMEM_HOST_LANE', 'dry')}"

    def round_(k: int) -> None:
        for cell, arm in round_order(k):
            meta = one_run(cfg, out, cell, arm, f"{cell}.{arm}.r{k:02d}", label)
            if meta["rc"] != 0 or meta["why"]:
                print(f"STOP: run {meta['name']} failed: rc={meta['rc']} {meta['why']}", flush=True)
                code, text = report.analyse(out, phase)
                (out / "analysis.txt").write_text(text + f"STOPPED: run {meta['name']} failed (report nothing)\n")
                raise SystemExit(4)

    k = 1
    while k <= cfg["planned"]:
        round_(k)
        k += 1
    while report.fewest_clean_pairs(out) < cfg["minc"] and k <= cfg["cap"]:
        round_(k)
        k += 1

    code, text = report.analyse(out, phase)
    (out / "analysis.txt").write_text(text)
    print(text, flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
