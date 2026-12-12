"""Run the footprint ladder: one fresh process per (repetition, engine), rows to OUT/rows.jsonl, the tables to OUT/analysis.md.

Usage: uv run --no-project --python 3.12 python -I benchmarks/footprint-ladder/run.py --out DIR [--reps 5] [--rows-first 10000] [--rows-more 100000] [--points 200]

Memory only, not speed: it records resident memory (VmRSS, RssAnon, VmHWM from /proc/self/status) at each stage of a small life of an embedded engine.
Linux only (it reads /proc). The engine order rotates by the repetition number so that no engine always runs first. A run counts only when its row
count and its point reads are right; three failed runs stop the run with exit code 3.
"""

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
PYV = "3.12"
DUCKDB = "2.0.1"
# The newest wheels on PyPI on 2026-12-06 (26.12.1.dev2, built 2026-11-07). The final 26.12.1 is a new pin and a new run.
WHEELS = {
    "arcadedb-native": (
        "arcadedb-26.12.1.dev2-py3-none-manylinux_2_28_x86_64.whl",
        "2913537be9f3cef65a43ea8ff29d0f998dd115e8fb870b1d9c323b989ac2d6d9",
        "https://files.pythonhosted.org/packages/5e/23/19326e0e924d6ed8c3862041ea6b937cbbab6482936b01e8c0d36c3552f7/arcadedb-26.12.1.dev2-py3-none-manylinux_2_28_x86_64.whl",
    ),
    "arcadedb-jvm": (
        "arcadedb_jvm-26.12.1.dev2-py3-none-manylinux_2_28_x86_64.whl",
        "5fbbdf30d2b8e0ee69aefa9c0881bd62a2858c9904588fd44d58eb9f2d498dd8",
        "https://files.pythonhosted.org/packages/a8/7f/d80ff676f71f4f13806b924707cf4a9bfffacb7590a7c84a8f5a923fc6ef/arcadedb_jvm-26.12.1.dev2-py3-none-manylinux_2_28_x86_64.whl",
    ),
}
ENGINES = ["python", "sqlite", "duckdb", "arcadedb-native", "arcadedb-jvm"]
DROP_ENV = (
    "ARCADEDB_NATIVE_LIB",
    "ARCADEDB_BACKEND",
    "ARCADEDB_JVM_ARGS",
    "ARCADEDB_NATIVE_ISOLATE_ARGS",
    "PYTHONPATH",
)


def fetch(engine: str, cache: Path) -> Path:
    name, sha, url = WHEELS[engine]
    target = cache / name
    if not target.exists():
        cache.mkdir(parents=True, exist_ok=True)
        part = target.with_suffix(".part")
        with urllib.request.urlopen(url, timeout=120) as r, open(part, "wb") as f:
            f.write(r.read())
        part.rename(target)
    got = hashlib.sha256(target.read_bytes()).hexdigest()
    if got != sha:
        sys.exit(f"run.py: {target} has sha256 {got}, expected {sha}")
    return target


def one_run(engine: str, work: Path, n1: int, n2: int, npt: int, wheels: dict) -> dict | None:
    work.mkdir(parents=True, exist_ok=True)
    with_args: list[str] = []
    if engine in wheels:
        with_args = ["--with", str(wheels[engine])]
    elif engine == "duckdb":
        with_args = ["--with", f"duckdb=={DUCKDB}"]
    env = {k: v for k, v in os.environ.items() if k not in DROP_ENV}
    cmd = [
        "uv",
        "run",
        "--no-project",
        "--python",
        PYV,
        *with_args,
        "python",
        "-I",
        str(HERE / "ladder.py"),
        engine,
        str(work),
        str(n1),
        str(n2),
        str(npt),
    ]
    p = subprocess.run(cmd, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    lines = [ln for ln in p.stdout.splitlines() if ln.strip()]
    if p.returncode != 0 or not lines:
        sys.stderr.write(f"run.py: {engine}: rc {p.returncode}\n{p.stderr[-2000:]}\n")
        return None
    d = json.loads(lines[-1])
    if d["rows"] != d["expect_rows"] or d["found"] != d["expect_found"]:
        sys.stderr.write(f"run.py: {engine}: wrong count rows={d['rows']} found={d['found']}\n")
        return None
    return d


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--rows-first", type=int, default=10000)
    ap.add_argument("--rows-more", type=int, default=100000)
    ap.add_argument("--points", type=int, default=200)
    ap.add_argument("--work", default=None, help="scratch directory for the database folders (default: OUT/work)")
    a = ap.parse_args()
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    work_root = Path(a.work).resolve() if a.work else out / "work"
    wheels = {e: fetch(e, out / "wheels") for e in WHEELS}
    env_txt = [
        f"kernel {platform.platform()}",
        f"python {platform.python_version()}",
        f"reps {a.reps} rows {a.rows_first}+{a.rows_more} points {a.points}",
    ]
    for ln in open("/proc/cpuinfo"):
        if ln.startswith("model name"):
            env_txt.append(ln.strip())
            break
    for ln in open("/proc/meminfo"):
        if ln.startswith(("MemTotal", "MemAvailable")):
            env_txt.append(ln.strip())
    env_txt.append("nproc " + str(os.cpu_count()))
    for label, cmd in (("uv", ["uv", "--version"]), ("java", ["java", "-version"])):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True)
            env_txt.append(f"{label} " + ((r.stdout + r.stderr).strip().splitlines() or ["unknown"])[0])
        except OSError:
            env_txt.append(f"{label} not found")
    (out / "env.txt").write_text("\n".join(env_txt) + "\n")
    rows_path = out / "rows.jsonl"
    rows_path.write_text("")
    fails = 0
    ne = len(ENGINES)
    for rep in range(1, a.reps + 1):
        for i in range(ne):
            e = ENGINES[(i + rep - 1) % ne]
            work = work_root / f"{rep}-{e}"
            d = one_run(e, work, a.rows_first, a.rows_more, a.points, wheels)
            subprocess.run(["rm", "-rf", str(work)], check=False)
            if d is None:
                fails += 1
                if fails >= 3:
                    sys.stderr.write("run.py: three failed runs, stopping\n")
                    return 3
                continue
            d["rep"] = rep
            d["run"] = e
            with open(rows_path, "a") as f:
                f.write(json.dumps(d, sort_keys=True) + "\n")
            print(f"rep {rep} {e} ok", flush=True)
    sc = subprocess.run([sys.executable, "-I", str(HERE / "score.py"), str(out)], capture_output=True, text=True)
    (out / "analysis.md").write_text(sc.stdout + sc.stderr)
    if sc.returncode != 0:
        sys.stderr.write("run.py: score.py failed\n")
        return 3
    n_ok = sum(1 for _ in open(rows_path))
    return 0 if n_ok == a.reps * ne and fails == 0 else 3


if __name__ == "__main__":
    sys.exit(main())
