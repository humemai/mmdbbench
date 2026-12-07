#!/usr/bin/env python3
"""study.py PHASE OUTDIR: the rounds of tiervec#72. Every run is one fresh process of the harness Bench, on the JVM or as the native image;
run_ab.sh checks the pins, builds both, prepares the data, and calls this file. Standard library only. SQ_DRYRUN=1 replaces both runtimes with
standin/fake_vm.py, which writes made-up result files (it tests this file and report.py, it measures nothing); SQ_DRY_FAULT=throttle|fail|floor
injects one kind of fault. Exit status: report.py's (0 read, 3 WEAK), 4 a run failed."""
import json
import os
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
DRY = os.environ.get("SQ_DRYRUN") == "1"
FAULT = os.environ.get("SQ_DRY_FAULT", "")
HEAP = {"100k": "6g", "1m": "16g"}
BUILD_THREADS = 4
MAX_ROUNDS = 8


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


def throttle(cpus: list[int]):
    """([core throttle ms of every cpu], package throttle ms of the first); None when one of them cannot be read."""
    if DRY:
        return [0 for _ in cpus], 0
    try:
        base = "/sys/devices/system/cpu/cpu{}/thermal_throttle/{}_throttle_total_time_ms"
        return [int(Path(base.format(c, "core")).read_text()) for c in cpus], int(Path(base.format(cpus[0], "package")).read_text())
    except (OSError, ValueError):
        return None


def gate() -> tuple[int, float]:
    limit = int(os.environ["SQ_GATE_C"])
    start = time.monotonic()
    while not DRY and package_temp_c() > limit and time.monotonic() - start < 600:
        time.sleep(10)
    return package_temp_c(), time.monotonic() - start


def params_of(phase: str, ds: str, size: str, arm: str) -> dict:
    name, _ = report.DATASETS[ds][size]
    root = os.environ["SQ_SIFT_PREPPED"] if ds == "sift128" else os.environ["SQ_DBPEDIA_ROOT"]
    return {"data": f"{root}/{name}", "quant": report.ARMS[arm], "load": "rebuild", "shares": "", "ef-sweep": "", "targets": "0.95,0.99",
            "reps": "1" if phase == "smoke" else "5", "queries": "1000", "k": "10", "ef": "100", "efc": "200", "m": "16",
            "build-threads": str(BUILD_THREADS), "conc-seconds": "0", "seed": "42"}


def flags_of(size: str, runtime: str) -> list[str]:
    heap = [f"-Xms{HEAP[size]}", f"-Xmx{HEAP[size]}"]
    return heap + ["-XX:+UseG1GC"] if runtime == "jvm" else heap


def argv_of(phase: str, ds: str, size: str, runtime: str, arm: str, result: Path) -> list[str]:
    if DRY:
        head = [sys.executable, str(HERE / "standin" / "fake_vm.py"), runtime] + flags_of(size, runtime)
    elif runtime == "jvm":
        head = [os.environ["SQ_VM"]] + flags_of(size, runtime) + ["--add-modules", "jdk.incubator.vector", "--enable-native-access=ALL-UNNAMED",
                                                                  "-cp", os.environ["SQ_CLASSES"], "ai.humem.tiervec.Bench"]
    else:
        head = [os.environ["SQ_IMAGE"]] + flags_of(size, runtime)
    for key, value in params_of(phase, ds, size, arm).items():
        head += [f"--{key}", value]
    return head + ["--host-label", "mini", "--out", str(result)]


def check_result(phase: str, ds: str, size: str, runtime: str, arm: str, result: Path, cpus: str) -> list[str]:
    """Why a run does not count; empty when it does."""
    if not result.is_file():
        return ["no result file"]
    try:
        d = report.parse(result)
        why = []
        if d["last"] != "BENCH-END":
            why.append("no BENCH-END")
        if "status=OK failures=0" not in d.get("BENCH-SUMMARY", ""):
            why.append("BENCH-SUMMARY is not OK")
        if "kernels=vector" not in d.get("VECTORAPI", ""):
            why.append("the vector kernels were not in use")
        if f" cpusAllowedList={cpus} " not in d.get("CPU", ""):
            why.append(f"the run was not on the cpus {cpus}")
        if runtime == "jvm" and [f for f in flags_of(size, runtime) if f not in d.get("JVM", "")]:
            why.append("the JVM did not get its flags")
        want = params_of(phase, ds, size, arm)
        got = d.get("PARAMS", {})
        diff = {k: got.get(k) for k, v in want.items() if v and got.get(k) != v}
        if diff:
            why.append(f"the PARAMS line differs: {diff}")
        rows = str(report.DATASETS[ds][size][1])
        if d.get("BUILD", {}).get("size") != rows or d.get("DATA", {}).get("n") != rows:
            why.append("another row count")
        if sorted(d["matched"]) != list(report.TARGETS) or not d["search"] or "bytes" not in d or "afterBuild" not in d["mem"] or "end" not in d["mem"]:
            why.append("a SEARCH, MATCHED or MEMORY line is missing")
        return why
    except (ValueError, KeyError) as e:
        return [f"cannot read the run: {e}"]


def one_run(phase: str, out: Path, cell: tuple, rnd: int, arm: str) -> dict:
    ds, size, runtime = cell
    name = f"{ds}-{size}-{runtime}-r{rnd}-{arm}"
    result, meta_path = out / "runs" / f"{name}.txt", out / "runs" / f"{name}.meta.json"
    if meta_path.is_file():
        meta = json.loads(meta_path.read_text())
        if meta["rc"] == 0 and not meta["why"]:
            print(f"skip {name} (done)", flush=True)
            return meta
    result.unlink(missing_ok=True)
    argv = argv_of(phase, ds, size, runtime, arm, result)
    for a in argv:
        if FORBIDDEN.search(a):
            raise SystemExit(f"refused: an argument matches a pattern that halts the timed lanes: {a}")
    temp, waited = gate()
    cpus = cpus_allowed()
    lane = expand(cpus)
    before, start = throttle(lane), time.monotonic()
    with open(out / "runs" / f"{name}.log", "w") as log:
        rc = subprocess.run(argv, stdout=log, stderr=subprocess.STDOUT, timeout=7200, check=False).returncode
    wall = time.monotonic() - start
    after = throttle(lane)
    clean = bool(before and after) and max(b - a for a, b in zip(before[0] + [before[1]], after[0] + [after[1]])) <= 10 * wall
    if DRY and FAULT == "throttle" and arm == "sq8" and ds == "sift128" and rnd <= 3:
        clean = False
    why = check_result(phase, ds, size, runtime, arm, result, cpus)
    meta = {"name": name, "dataset": ds, "size": size, "runtime": runtime, "round": rnd, "arm": arm, "rc": rc, "why": why, "clean": clean,
            "wall_s": wall, "start_temp_c": temp, "waited_s": waited, "argv": argv}
    meta_path.write_text(json.dumps(meta, indent=1) + "\n")
    print(f"{name} rc {rc} clean {clean} wall {wall:.0f} s {why or ''}", flush=True)
    return meta


def main(phase: str, out: Path) -> int:
    (out / "runs").mkdir(parents=True, exist_ok=True)
    (out / "phase.txt").write_text(phase + "\n")
    cells = report.cells_of(phase)
    clean_pairs = {c: 0 for c in cells}
    last = 1 if phase == "smoke" else MAX_ROUNDS
    for rnd in range(1, last + 1):
        todo = [c for c in cells if rnd <= report.PAIRS or clean_pairs[c] < report.PAIRS]
        if not todo:
            break
        k = (rnd - 1) % len(todo)
        for cell in todo[k:] + todo[:k]:
            arms = list(report.ARMS) if rnd % 2 else list(report.ARMS)[::-1]
            metas = {}
            for arm in arms:
                metas[arm] = one_run(phase, out, cell, rnd, arm)
                if metas[arm]["rc"] != 0 or metas[arm]["why"]:
                    report.main(out)
                    return 4
            data = [report.parse(out / "runs" / f"{m['name']}.txt")["DATA"].get("checksumFirst1000AndQuery0") for m in metas.values()]
            if len(set(data)) != 1:
                print(f"the two arms of {cell} round {rnd} did not see the same rows: {data}", flush=True)
                return 4
            clean_pairs[cell] += all(m["clean"] for m in metas.values())
    return report.main(out)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("smoke", "main100k", "main1m"):
        sys.exit("usage: study.py smoke|main100k|main1m OUTDIR")
    sys.exit(main(sys.argv[1], Path(sys.argv[2])))
