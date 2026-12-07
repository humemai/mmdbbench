#!/usr/bin/env python3
"""study.py OUTDIR: the native import study. Does a larger initial heap (-Xms1g) change the time of IMPORT DATABASE, and its growth?

Setup, once per label and size: the expected digest from the generator, the load, a digest of the source (must equal the generator), and
the export. A unit is one size of one round: the arms A, B and Z (A again), back to back, the order rotated by round // 2 places and
reversed on odd rounds. A cell is one import into a new database in a fresh process, then a full read of the imported database compared
with the generator. After the planned rounds, two more are added to a size while the scorer says WEAK, up to the cap. Last, an untimed
profile import per size and arm with the collector's log switched on.
Exit: 0 scored, 3 INVALID, WEAK, 4 identity or setup failure or three failed cells in a row, 6 a failed cell or a wrong answer, 75 paused.

`study.py check PINFILE` verifies every installed file of the wheel package. `study.py fetch DIST VERSION SHA256 DIR` downloads the wheel
from PyPI into DIR and verifies its sha256.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ARMS = "ABZ"
GC_LINE = re.compile(r"GC\(\d+\)|(Incremental|Full) GC|\bPause\b")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def fetch(dist, version, digest, dest):
    name = "%s-%s-py3-none-manylinux_2_28_x86_64.whl" % (dist.replace("-", "_"), version)
    path = os.path.join(dest, name)
    if not os.path.exists(path):
        os.makedirs(dest, exist_ok=True)
        with urllib.request.urlopen("https://pypi.org/pypi/%s/%s/json" % (dist, version), timeout=120) as r:
            urls = [u["url"] for u in json.load(r)["urls"] if u["filename"] == name]
        if len(urls) != 1 or not urls[0].startswith("https://files.pythonhosted.org/"):
            raise SystemExit("PyPI lists %d files named %s" % (len(urls), name))
        with urllib.request.urlopen(urls[0], timeout=600) as r, open(path + ".new", "wb") as f:
            shutil.copyfileobj(r, f)
        os.replace(path + ".new", path)
    got = sha256(path)
    if got != digest:
        raise SystemExit("%s has sha256 %s, the pin is %s" % (name, got, digest))
    print(path)
    return 0


def check(pinfile):
    import importlib.util
    root = os.path.dirname(os.path.dirname(os.path.realpath(importlib.util.find_spec("arcadedb").origin)))
    bad = total = 0
    for line in open(pinfile):
        digest, rel = line.rstrip("\n").split("  ", 1)
        total += 1
        try:
            bad += sha256(os.path.join(root, rel)) != digest
        except OSError:
            bad += 1
    from importlib.metadata import distributions
    print("distributions " + " ".join(sorted(f"{d.metadata['Name']}=={d.version}" for d in distributions())))
    print(f"identity {os.path.basename(pinfile)}: {total} files, {bad} differ")
    return 0 if total and not bad else 4


def read_text(path, default=""):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return default


def temp_c():
    base = "/sys/class/hwmon"
    for h in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        if read_text(f"{base}/{h}/name") == "coretemp":
            v = read_text(f"{base}/{h}/temp1_input")
            return int(v) / 1000.0 if v else -1.0
    return -1.0


def throttle_ms(cpus, name):
    return sum(int(read_text(f"/sys/devices/system/cpu/cpu{cpu}/thermal_throttle/{name}", "0") or 0) for cpu in cpus)


def gate():
    limit, cap = float(os.environ["KIT_GATE_C"]), float(os.environ["KIT_GATE_CAP_S"])
    t0 = time.time()
    while temp_c() > limit and time.time() - t0 < cap:
        time.sleep(2)
    return time.time() - t0


def phase(work, name, *argv, isolate="", log=None):
    """One phase of cell.py in a fresh process. isolate: the isolate arguments of that process. log: where to keep its stdout and stderr."""
    cpus = sorted(os.sched_getaffinity(0))
    env = {k: v for k, v in os.environ.items() if not k.startswith("ARCADEDB_")}
    env.update(PYTHONPATH=HERE, PYTHONDONTWRITEBYTECODE="1", ARCADEDB_LOG_DIR=os.path.join(work, "log"))
    if isolate:
        env["ARCADEDB_NATIVE_ISOLATE_ARGS"] = isolate
    os.sync()
    meta = {"ncores": len(cpus), "pkg_c": temp_c(), "load1": os.getloadavg()[0]}
    th, pk = throttle_ms(cpus, "core_throttle_total_time_ms"), throttle_ms(cpus[:1], "package_throttle_total_time_ms")
    meta["t0"] = time.time()
    try:
        p = subprocess.run([sys.executable, os.path.join(HERE, "cell.py"), name, "--wheel", "native", "--dir", work, *argv], cwd=work, env=env,
                           capture_output=True, text=True, errors="replace", timeout=float(os.environ["KIT_CELL_TIMEOUT_S"]))
        rc, out, err = p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        rc, out, err = 124, "", "phase timeout"
    meta["t1"] = time.time()
    meta["throttle_ms"] = throttle_ms(cpus, "core_throttle_total_time_ms") - th
    meta["package_throttle_ms"] = throttle_ms(cpus[:1], "package_throttle_total_time_ms") - pk
    meta["pkg_c_end"] = temp_c()
    if log:
        with open(log, "w") as f:
            f.write(out + "\n--- stderr ---\n" + err)
    found = [x[x.index("RESULT_JSON ") + 12:] for x in out.splitlines() if "RESULT_JSON " in x]
    try:
        res = json.loads(found[-1]) if found else {"ok": False, "error": f"no result, rc {rc}"}
    except ValueError:
        res = {"ok": False, "error": "the result line does not parse"}
    if rc != 0 or not res.get("ok"):
        res["ok"] = False
        res["stderr_tail"] = (err or out)[-3000:]
    res.update(meta=meta, rc=rc)
    return res


def write_json(path, obj):
    with open(path + ".new", "w") as f:
        json.dump(obj, f)
    os.replace(path + ".new", path)


def arm_args(arm):
    return os.environ["KIT_ARGS_B" if arm == "B" else "KIT_ARGS_A"]


def setup(outdir, n):
    """Expected digest, load, source check and export of one size. Returns the setup record, or None when a step failed."""
    data = os.path.join(outdir, "data", f"graph-{n}")
    done = os.path.join(data, "setup.json")
    if os.path.exists(done):
        with open(done) as f:
            return json.load(f)
    shutil.rmtree(data, ignore_errors=True)
    os.makedirs(data)
    base = ["--shape", "graph", "--size", str(n)]
    exp = os.path.join(data, "expected")
    rec = {"n": n, "phases": {}}
    for key, argv in (("expect", ["expect", "--ref", exp]), ("gen", ["gen"]), ("digest_src", ["digest", "--which", "src", "--ref", exp]), ("export", ["export"])):
        res = rec["phases"][key] = phase(data, argv[0], *base, *argv[1:])
        good = res["ok"] and (key != "digest_src" or (res["same"] and res["schema_same"]))
        print(f"setup {n} {key} {'ok' if good else 'FAILED'} {res['meta']['t1'] - res['meta']['t0']:.1f} s", flush=True)
        if not good:
            print(json.dumps(res)[:3000], flush=True)
            return None
    shutil.rmtree(os.path.join(data, "src"), ignore_errors=True)
    shutil.rmtree(os.path.join(data, "digest-src"), ignore_errors=True)
    write_json(done, rec)
    return rec


def import_cell(outdir, n, arm, tag, isolate, log=None):
    data = os.path.join(outdir, "data", f"graph-{n}")
    work = os.path.join(outdir, "db", tag)
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    base = ["--shape", "graph", "--size", str(n)]
    rec = {"n": n, "arm": arm, "phases": {}, "fails": [], "identity": True}
    imp = phase(work, "import", *base, "--export", os.path.join(data, "exports", "exp.jsonl.tgz"), isolate=isolate, log=log)
    rec["phases"]["import"] = imp
    if imp["ok"]:
        back = phase(work, "digest", *base, "--which", "imp", "--ref", os.path.join(data, "expected"))
        rec["phases"]["digest_imp"] = back
        if back["ok"] and not (back["same"] and back["schema_same"]):
            rec["fails"].append(f"imported database differs: {json.dumps(back['diff'])[:600]}, schema same {back['schema_same']}")
    for key, p in rec["phases"].items():
        if "identity" in p and not p["identity"].get("ok"):
            rec["identity"] = False
        if not p["ok"]:
            rec["fails"].append(f"{key}: {p.get('error', 'identity or exit status')}")
            print(p.get("stderr_tail", ""), flush=True)
    shutil.rmtree(work, ignore_errors=True)
    return rec


def profile(outdir, sizes):
    """Untimed: one import per size and arm with -XX:+PrintGC, to see the collections of each arm and that the setting changes them."""
    os.makedirs(os.path.join(outdir, "gc"), exist_ok=True)
    out = []
    for n in sizes:
        for arm in "AB":
            log = os.path.join(outdir, "gc", f"{n}.{arm}.log")
            isolate = (arm_args(arm) + " -XX:+PrintGC").strip()
            rec = import_cell(outdir, n, arm, f"gc.{n}.{arm}", isolate, log=log)
            lines = [x for x in read_text(log).splitlines() if GC_LINE.search(x) and not x.startswith("RESULT_JSON")]
            p = rec["phases"]["import"]
            row = {"n": n, "arm": arm, "isolate": isolate, "ok": not rec["fails"], "gc_lines": len(lines), "head": lines[:5],
                   "full_gc_lines": sum("Full" in x for x in lines), "wall_s": p.get("wall_s"), "hwm_mib": p.get("hwm_mib"),
                   "max_heap_bytes": p.get("identity", {}).get("max_heap_bytes"), "fails": rec["fails"]}
            print(f"profile {n} {arm}: {row['gc_lines']} collector lines, {row['full_gc_lines']} with Full", flush=True)
            for x in row["head"]:
                print("  " + x, flush=True)
            out.append(row)
    write_json(os.path.join(outdir, "profile.json"), out)


def score(outdir):
    p = subprocess.run([sys.executable, os.path.join(HERE, "score.py"), outdir], capture_output=True, text=True)
    with open(os.path.join(outdir, "analysis.txt"), "w") as f:
        f.write(p.stdout)
    if p.returncode not in (0, 3):
        sys.stderr.write(p.stderr)
        raise SystemExit(1)
    with open(os.path.join(outdir, "verdict.json")) as f:
        return json.load(f)


def main():
    if sys.argv[1] == "check":
        return check(sys.argv[2])
    if sys.argv[1] == "fetch":
        return fetch(*sys.argv[2:6])
    outdir = os.path.abspath(sys.argv[1])
    sizes = [int(os.environ["KIT_N_SMALL"]), int(os.environ["KIT_N_BIG"])]
    base, cap = int(os.environ["KIT_ROUNDS"]), int(os.environ["KIT_MAXR"])
    deadline = float(os.environ.get("NIGHT_DEADLINE") or 0)
    raw = os.path.join(outdir, "raw")
    os.makedirs(raw, exist_ok=True)
    for n in sizes:
        if setup(outdir, n) is None:
            print("stop: the setup failed", flush=True)
            return 4
    state = os.path.join(outdir, "extension.json")
    extended = json.loads(read_text(state) or "{}")
    planned = {n: extended.get(str(n), base) for n in sizes}
    estimate, streak, r = {}, 0, 0
    while r < max(planned.values()):
        for n in sizes:
            done = os.path.join(raw, f"{n}.r{r:02d}.done")
            if r >= planned[n] or os.path.exists(done):
                continue
            if deadline and time.time() + estimate.get(n, 900) > deadline:
                print(f"paused before size {n} round {r}: it does not fit before the deadline", flush=True)
                time.sleep(max(0.0, deadline - 20 - time.time()))
                return 75
            shift = (r // 2) % len(ARMS)
            order = ARMS[shift:] + ARMS[:shift]
            if r % 2:
                order = order[::-1]
            u0 = time.time()
            for arm in order:
                waited = gate()
                rec = import_cell(outdir, n, arm, f"{n}.{arm}", arm_args(arm))
                rec.update(round=r, order=order, gate_wait_s=waited)
                write_json(os.path.join(raw, f"{n}.{arm}.{r:02d}.json"), rec)
                streak = streak + 1 if rec["fails"] else 0
                wall = rec["phases"]["import"].get("wall_s")
                print(f"{time.strftime('%F %T')} r{r:02d} {n} {arm} import {'%.1f s' % wall if wall else 'no time'} {'ok' if not rec['fails'] else 'FAILED'}", flush=True)
                for msg in rec["fails"]:
                    print("  " + msg, flush=True)
                if not rec["identity"] or streak >= 3:
                    print("stop: identity failure or three failed cells in a row", flush=True)
                    return 4
            estimate[n] = (time.time() - u0) * 1.2
            open(done, "w").close()
            print(f"unit {n} round {r} took {time.time() - u0:.0f} s", flush=True)
        r += 1
        due = [n for n in sizes if planned[n] == r and r < cap]
        if due:
            weak = score(outdir)["weak_sizes"]
            for n in due:
                if n in weak:
                    planned[n] = extended[str(n)] = min(cap, r + 2)
                    print(f"size {n} is WEAK: its rounds are raised to {planned[n]}", flush=True)
            write_json(state, extended)
    if not os.path.exists(os.path.join(outdir, "profile.json")):
        profile(outdir, sizes)
    v = score(outdir)
    if v["failed_cells"]:
        return 6
    return 3 if v["verdict"] in ("INVALID", "WEAK") else 0


if __name__ == "__main__":
    sys.exit(main())
