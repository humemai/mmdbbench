#!/usr/bin/env python3
"""REMOVE WHEN: the JPype glue A/B (this folder) is finished.
make_arms.py BASE_WHEEL OUTDIR [BRANCH_WORKTREE]: two wheels that differ ONLY in the bindings, so the A/B measures the change and nothing else.
Both start from BASE_WHEEL (engine jars + JRE + everything else identical). Arm `main`: bindings/python/src/arcadedb_embedded/*.py and the bridge jar built from
the sources of REF (default origin/main). Arm `branch`: the same from BRANCH_WORKTREE (default ~/build-scratch/wt-jpype-glue). The bridge jar of each arm is
compiled (docker, eclipse-temurin:25-jdk) against the engine jars INSIDE BASE_WHEEL. Each wheel carries a local version label (+main, +branch) so uv never reuses one for the other.
Not the release build (scripts/build.sh): the stock wheel build is the check the PR still needs; this is the same bytes of Python and bridge classes on one engine."""
import os, re, shutil, subprocess, sys, tempfile, zipfile

base, out = os.path.realpath(sys.argv[1]), os.path.realpath(sys.argv[2])
wt = os.path.realpath(sys.argv[3] if len(sys.argv) > 3 else os.path.expanduser("~/build-scratch/wt-jpype-glue"))
repo = os.environ.get("REPO", os.path.expanduser("~/repos/humemai/arcadedb-embedded-python")); ref = os.environ.get("REF", "origin/main")
cpus = os.environ.get("CPUS", "12-15")
os.makedirs(out, exist_ok=True)
work = tempfile.mkdtemp(prefix="arms-", dir=out)
zin = zipfile.ZipFile(base)
names = zin.namelist()
bridge = next(n for n in names if n.endswith("/jars/arcadedb-python-bridge.jar"))
pkg = bridge.rsplit("/jars/", 1)[0]  # arcadedb_embedded
libs = os.path.join(work, "alib"); os.makedirs(libs)
for n in names:
    if "/jars/" in n and n.endswith(".jar") and n != bridge:
        with open(os.path.join(libs, os.path.basename(n)), "wb") as f: f.write(zin.read(n))
dist = next(n.split("/")[0] for n in names if n.split("/")[0].endswith(".dist-info"))
ver = dist[len("arcadedb_embedded-"):-len(".dist-info")]
main_src = os.path.join(work, "main-src"); os.makedirs(main_src)
subprocess.run(f"git -C {repo} archive {ref} bindings/python/src | tar -x -C {main_src}", shell=True, check=True)
srcs = {"main": os.path.join(main_src, "bindings/python/src"), "branch": os.path.join(wt, "bindings/python/src")}
for arm, src in srcs.items():
    t = os.path.join(work, "bridge-" + arm); os.makedirs(os.path.join(t, "cls")); shutil.copytree(os.path.join(src, "java"), os.path.join(t, "src"))
    subprocess.run(["docker", "run", "--rm", "--user", f"{os.getuid()}:{os.getgid()}", "--cpuset-cpus", cpus, "-e", "HOME=/w", "-v", f"{t}:/w", "-v", f"{libs}:/alib:ro", "-w", "/w", "eclipse-temurin:25-jdk",
                    "bash", "-c", 'javac -nowarn -cp "/alib/*" -d /w/cls $(find /w/src -name "*.java") && jar cf /w/bridge.jar -C /w/cls .'], check=True)
    newver = ver + "+" + arm
    newdist = f"arcadedb_embedded-{newver}.dist-info"
    pyfiles = {f"{pkg}/{f}": open(os.path.join(src, "arcadedb_embedded", f), "rb").read() for f in os.listdir(os.path.join(src, "arcadedb_embedded")) if f.endswith(".py") and f != "_version.py"}
    wname = os.path.basename(base).replace(f"-{ver}-", f"-{newver}-", 1)
    os.makedirs(os.path.join(out, arm), exist_ok=True)
    dst = os.path.join(out, arm, wname)
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        for info in zin.infolist():
            n = info.filename
            data = zin.read(n)
            if n == bridge: data = open(os.path.join(t, "bridge.jar"), "rb").read()
            elif n in pyfiles: data = pyfiles.pop(n)
            if n.startswith(dist + "/"):
                n = newdist + n[len(dist):]
                if n.endswith("/METADATA") or n.endswith("/WHEEL"): data = data.replace(f"Version: {ver}".encode(), f"Version: {newver}".encode())
                if n.endswith("/RECORD"): data = data.replace(dist.encode(), newdist.encode())  # hashes are stale on purpose: installers do not check them
            z.writestr(n, data, compress_type=zipfile.ZIP_DEFLATED)
        for n, data in pyfiles.items(): z.writestr(n, data)  # new modules
    print("WHEEL", arm, dst, flush=True)
shutil.rmtree(work)
