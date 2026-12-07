#!/usr/bin/env python3
"""study.py PHASE PKG OUTDIR: the runs of humemai/mmdbbench#105 (PHASE smoke | main, PKG native | jvm). Every run is one fresh process of am.py on a
fresh copy of a prebuilt database. smoke: build the databases, run every arm once at the real size, print the projected hours. main: rounds 0 to
AM_ROUND_END, then AM_ROUND_STEP more while report.py says WEAK, up to AM_ROUND_CAP. Standard library only. run_ab.sh checks pins, data, and host.
AM_DRYRUN=1: smoke runs the real am.py on the stand-in package of standin/ with a tiny made-up data set; main writes made-up result files
(AM_DRY_FAULT = aa | throttle | fail | miss). It tests the kit and measures nothing."""
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
import report  # noqa: E402  (the kit's own file, covered by SHA256SUMS)

# the Worker halts timed lanes when a command line matches one of these: no argument of ours may
FORBIDDEN = re.compile(r"runner\.py|q[VN][0-9]{2}\.sh")
E = os.environ
DRY = E.get("AM_DRYRUN") == "1"
FAULT = E.get("AM_DRY_FAULT", "")
MBR = {"def": 0, "inf": 1000000000}


def variant(arm):
    return "inf" if arm == "explicit" else "def"


def expand(cpu_list):
    out = []
    for part in cpu_list.split(","):
        a, _, b = part.partition("-")
        out.extend(range(int(a), int(b or a) + 1))
    return out


def lane_cpus():
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith("Cpus_allowed_list:"):
            return expand(line.split(":", 1)[1].strip())
    raise SystemExit("cannot read Cpus_allowed_list")


def package_temp_c():
    for d in sorted(Path("/sys/class/hwmon").glob("hwmon*")):
        try:
            if (d / "name").read_text().strip() == "coretemp":
                return int((d / "temp1_input").read_text()) // 1000
        except OSError:
            continue
    return -1


def throttle(cpus):
    """([core throttle ms of every lane cpu], package throttle ms); None when one counter cannot be read."""
    base = "/sys/devices/system/cpu/cpu{}/thermal_throttle/{}_throttle_total_time_ms"
    try:
        return [int(Path(base.format(c, "core")).read_text()) for c in cpus], int(Path(base.format(cpus[0], "package")).read_text())
    except (OSError, ValueError):
        return None


def gate():
    limit, start = int(E["AM_GATE_C"]), time.monotonic()
    while not DRY and package_temp_c() > limit and time.monotonic() - start < 600:
        time.sleep(10)
    return package_temp_c(), round(time.monotonic() - start, 1)


def am(args, out_file, extra_env, timeout):
    """One fresh process of am.py with the wheel under test (dry: the stand-in package, and no wheel at all in the environment)."""
    env = dict(E, **extra_env)
    if DRY:
        cmd = ["uv", "run", "--no-project", "--python", "3.12", "--with", "numpy", "python", "-B", str(HERE / "am.py"), *args]
        env["PYTHONPATH"] = str(HERE / "standin")
    else:
        cmd = ["uv", "run", "--no-project", "--offline", "--python", "3.12", "--with", E["AM_WHEELFILE"], "--with", f"numpy=={E['AM_NUMPY']}",
               "python", "-I", "-B", str(HERE / "am.py"), *args]
    for a in cmd[-len(args):]:
        if FORBIDDEN.search(a):
            raise SystemExit(f"refused: an argument matches a pattern that halts the timed lanes: {a}")
    with open(out_file, "w") as f:
        try:
            return subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, env=env, timeout=timeout, check=False).returncode
        except subprocess.TimeoutExpired:
            return 124


def prep(out):
    """Build the prebuilt databases of this package (untimed). Smoke only."""
    prep_dir = Path(E["AM_PREP"])
    shutil.rmtree(prep_dir / "db", ignore_errors=True)
    (prep_dir / "db").mkdir(parents=True)
    if DRY:
        subprocess.run(["uv", "run", "--no-project", "--python", "3.12", "--with", "numpy", "python", "-B", str(HERE / "standin" / "mkdata.py"),
                        E["AM_DATA768"], E["AM_DATA1536M"]], check=True)
        rc = am(["data", str(prep_dir), E["AM_UNIT"][1:], str(int(E["AM_T"]) + int(E["AM_EXT"])), "20"], out / "data.txt", {}, 600)
        if rc:
            raise SystemExit(f"data stage failed rc {rc}")
    for v in sorted({variant(a) for a in E["AM_ARMS"].split()}):
        log = out / f"build-{v}.txt"
        rc = am(["build", str(prep_dir / "db" / v), E["AM_UNIT"][1:], str(MBR[v])], log, {}, 3600)
        if rc or "CHECK ok build" not in log.read_text(errors="replace"):
            print(log.read_text(errors="replace")[-2000:])
            raise SystemExit(f"build of the {v} database failed rc {rc}")


def made_up(arm, k, text_file):
    """Dry main phase: a result file with made-up figures."""
    rng = random.Random(f"{arm}/{k}")
    base = {"default": 1.0, "defaa": 1.0, "cap2": 0.9, "cap6": 0.8, "ratio-low": 1.05, "explicit": 0.7}[arm]
    if FAULT == "aa" and arm == "defaa":
        base = 1.2
    lines = [f"RESULT {n} {base * v * (1 + rng.uniform(-0.01, 0.01)):.6g} ms" for n, v in
             (("q_p50_ms", 2.0), ("q_p95_ms", 4.0), ("q_p99_ms", 6.0), ("turn_p99_ms", 20.0), ("ins_p99_ms", 3.0), ("loop_wall_s", 600.0), ("cpu_s", 900.0))]
    miss = 3 if FAULT == "miss" and arm == "ratio-low" else 0
    lines += [f"RESULT ryw_miss {miss} turns", "RESULT short_reads 0 queries", "RESULT recall10 0.99 frac", "RESULT rebuilds 1 count"]
    rc = 1 if FAULT == "fail" and arm == "explicit" and k == 3 else 0
    lines.append(f"CHECK FAIL made up {arm}" if rc else f"CHECK ok {E['AM_UNIT']}.{arm}")
    text_file.write_text("\n".join(lines) + "\n")
    return rc


def one_run(out, phase, arm, k):
    name = f"{E['AM_UNIT']}.{arm}.{k}"
    txt, meta_path = out / "runs" / f"{name}.txt", out / "runs" / f"{name}.meta.json"
    if meta_path.is_file():
        meta = json.loads(meta_path.read_text())
        if meta["rc"] == 0:
            print(f"skip {name} (done)", flush=True)
            return meta
    temp, waited = gate()
    cpus = lane_cpus()
    work = Path(E["AM_BASE"]) / "work" / name
    shutil.rmtree(work, ignore_errors=True)
    fake = DRY and phase == "main"
    if not fake:
        shutil.copytree(Path(E["AM_PREP"]) / "db" / variant(arm), work)
    before, start = throttle(cpus), time.monotonic()
    rc = made_up(arm, k, txt) if fake else am(["run", E["AM_UNIT"], arm, str(work)], txt, {}, int(E["AM_WALLCAP"]) + 1800)
    wall = time.monotonic() - start
    after = throttle(cpus)
    shutil.rmtree(work, ignore_errors=True)
    if DRY:
        wall = 600.0 if fake else wall
        core, pkg = (60000, 0) if FAULT == "throttle" and arm == "cap6" else (0, 0)
    elif before is None or after is None:
        core, pkg = None, None
    else:
        core, pkg = max(b - a for a, b in zip(before[0], after[0])), after[1] - before[1]
    limit = float(E["AM_THROTTLE_LIMIT"]) * wall * 1000
    clean = core is not None and core <= limit and pkg <= limit
    meta = {"arm": arm, "round": k, "rc": rc, "wall_s": round(wall, 2), "core_throttle_ms_max": core, "package_throttle_ms": pkg, "clean": clean,
            "start_temp_c": temp, "gate_wait_s": waited, "cpus": cpus}
    meta_path.write_text(json.dumps(meta) + "\n")
    print(f"run {name} rc {rc} wall {wall:.0f}s clean {clean} temp {temp}", flush=True)
    return meta


def order(arms, k):
    shift = (k // 2) % len(arms)
    rot = arms[shift:] + arms[:shift]
    return rot[::-1] if k % 2 else rot


def main():
    phase, pkg, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    (out / "runs").mkdir(parents=True, exist_ok=True)
    arms = E["AM_ARMS"].split()
    if phase == "smoke":
        prep(out)
        metas = [one_run(out, phase, a, 0) for a in arms]
        per_round = sum(m["wall_s"] for m in metas) / 3600
        end, cap = int(E["AM_ROUND_END"]), int(E["AM_ROUND_CAP"])
        rc = report.report(out, smoke=True)
        line = (f"PROJECTED main claim ({pkg}): {per_round * (end + 1):.1f} h for rounds 0..{end}, {per_round * (cap + 1):.1f} h at the round cap "
                f"(from one run per arm, gates not counted)")
        with open(out / "analysis.txt", "a") as f:
            f.write(line + "\n")
        print(line, flush=True)
        return rc
    done, last = 0, int(E["AM_ROUND_END"])
    while True:
        for k in range(done, last + 1):
            for a in order(arms, k):
                one_run(out, phase, a, k)
        done = last + 1
        rc = report.report(out, smoke=False)
        if rc != 3 or last >= int(E["AM_ROUND_CAP"]):
            return rc
        last = min(last + int(E["AM_ROUND_STEP"]), int(E["AM_ROUND_CAP"]))
        print(f"WEAK: adding rounds up to {last}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
