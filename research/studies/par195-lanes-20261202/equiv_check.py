#!/usr/bin/env python3
"""equiv_check.py BUILD WORK: does cellspec.py build every cell exactly as its solo study's own driver does? Each study's cell_driver.py is run in its
local mode with a capture script in the engine's place; arguments and BENCH_*/ARCADEDB_* variables are compared with cellspec.py's. No docker."""
import json
import os
import shutil
import subprocess
import sys

CAPTURE = r'''
import json, os, sys
a = sys.argv[1:]
get = lambda k: a[a.index(k) + 1]
env = {k: v for k, v in os.environ.items() if k.startswith(("BENCH_", "ARCADEDB_")) and not k.startswith("BENCH_PRECELL_")}
open(os.environ["CAPTURE_TO"], "a").write(json.dumps({"argv": a, "env": env}) + "\n")
os.makedirs("results", exist_ok=True)
open("results/" + get("--results-file"), "a").write(json.dumps({"backend": get("--backends"), "scale": get("--scale"), "rep": int(get("--only-reps")) if "--only-reps" in a else 1}) + "\n")
'''


def main(argv):
    build, work = (os.path.abspath(x) for x in argv)
    bad, n = [], 0
    os.makedirs(work)
    capture = os.path.join(work, "capture.py")
    open(capture, "w").write(CAPTURE)
    base = {k: v for k, v in os.environ.items() if not k.startswith(("BENCH_", "ARCADEDB_", "CMP_"))}
    for study in ("b5", "crate", "sdblife"):
        src = os.path.join(work, study)
        shutil.copytree(os.path.join(build, "src", study), src, symlinks=True)
        cfg = dict(x.strip().split("=", 1) for x in open(os.path.join(src, "config.env")) if "=" in x and not x.startswith("#"))
        cfg = {k: v.strip('"') for k, v in cfg.items()}
        out = os.path.join(work, study + ".jsonl")
        env = dict(base, **cfg, CMP_LOCAL="1", CMP_FAKE_ENGINE=f"{sys.executable} {capture}", CAPTURE_TO=out, PYTHONDONTWRITEBYTECODE="1")
        spec_path = os.path.join(work, study + "-specs.json")
        subprocess.run([sys.executable, os.path.join(build, "cellspec.py"), src, "--specs", spec_path], env=dict(base, CMP_LOCAL="1"), check=True,
                       capture_output=True)
        for g in json.load(open(os.path.join(src, "groups.json")))["groups"]:
            r = subprocess.run([sys.executable, os.path.join(src, "cell_driver.py"), "--out", os.path.join(work, f"{study}-{g}")],
                               env=dict(env, OUT=f"{cfg['PHASE']}1-{g}"), cwd=src, capture_output=True, text=True)
            if r.returncode not in (0, 6, 7):
                bad.append(f"{study}/{g}: the driver exited {r.returncode}: {(r.stdout + r.stderr)[-300:]}")
        got = {}
        for line in open(out):
            c = json.loads(line)
            a = c["argv"]
            w = a[a.index("--workloads") + 1]
            key = (a[a.index("--lanes") + 1], a[a.index("--scale") + 1], a[a.index("--backends") + 1], w,
                   "strict" if "--durability" in a else "", "multipass" if "--driver" in a else "")
            got[key] = c
        specs = json.load(open(spec_path))
        for label, s in specs.items():
            if s["censored"]:
                continue
            key = (s["lane"], s["scale"], s["backend"], s["workload"], "strict" if s["strict"] else "", "multipass" if s["kind"] == "overlay" else "")
            c = got.pop(key, None)
            if c is None:
                bad.append(f"{study} {label}: the study's driver ran no such cell")
                continue
            n += 1
            gname = f"{cfg['PHASE']}1-{s['group']}"
            reps = str(s.get("overlay_reps") or 3) if s["kind"] == "overlay" else "3"
            fill = lambda t: t.replace("{rep}", "1").replace("{reps}", reps).replace("{run}", gname).replace("{cpus}", "0-5")
            want_argv = [fill(x) for x in s["argv"]]
            if s["kind"] == "overlay":   # the one registered difference: a second-pass folder per run
                want_argv = [x[:-len("_" + gname)] if x == fill(s["driver_out_dir"]) else x for x in want_argv]
            if want_argv != c["argv"]:
                bad.append(f"{study} {label}: argv {want_argv} is not {c['argv']}")
            mine = {k: v for k, v in env.items() if k.startswith(("BENCH_", "ARCADEDB_"))}
            for k in s["pop"]:
                mine.pop(k, None)
            mine.update({k: fill(v) for k, v in s["env"].items()})
            theirs = dict(c["env"])
            theirs["BENCH_CPUSET"], mine["BENCH_CPUSET"] = "-", "-"   # the one registered difference: the slot's cpus
            if mine != theirs:
                diff = {k: (mine.get(k), theirs.get(k)) for k in set(mine) | set(theirs) if mine.get(k) != theirs.get(k)}
                bad.append(f"{study} {label}: environment differs {diff}")
        if got:
            bad.append(f"{study}: cells the driver ran and cellspec does not build: {sorted(got)[:4]}")
    for b in bad[:20]:
        print("BAD", b)
    print(f"equivalence: {n} cells compared, {len(bad)} difference(s)")
    shutil.rmtree(work)
    return 1 if bad or not n else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
