#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-readpath-glue-ab-laptop study (README in this folder) is finished.
make_arm_b.py BASE_WHEEL OUT_WHEEL WORKTREE: arm B = BASE_WHEEL (arm A, the main CI wheel) with ONLY the bindings of WORKTREE that differ from it: the .py files of bindings/python/src/arcadedb_embedded whose bytes differ, and the bridge jar rebuilt
from ALL sources of bindings/python/src/java, compiled with the local JDK 25 (JAVAC_HOME, default the GraalVM CE 25 under ~/build-scratch) against the engine jars INSIDE BASE_WHEEL. The local version label +readpath keeps uv from reusing one wheel for the other.
Prints the entries of B that differ from A (the audit: the changed .py files, the bridge jar, the dist-info) and the sha256 of the result. Not the release build (scripts/build.sh): the same bytes of Python and bridge classes on one engine, as ../jpype-glue-ab-20261022/make_arms.py."""
import hashlib, os, shutil, subprocess, sys, tempfile, zipfile
base, out, wt = (os.path.realpath(p) for p in sys.argv[1:4])
jh = os.environ.get("JAVAC_HOME", os.path.expanduser("~/build-scratch/graalvm-dl-25.4.4.1.1/graalvm-community-25.4.4.1.1+1.1"))
zin = zipfile.ZipFile(base); names = zin.namelist(); bridge = next(n for n in names if n.endswith("/jars/arcadedb-python-bridge.jar")); pkg = bridge.rsplit("/jars/", 1)[0]
dist = next(n.split("/")[0] for n in names if n.split("/")[0].endswith(".dist-info")); ver = dist[len("arcadedb_embedded-"):-len(".dist-info")]; newver = ver + "+readpath"; newdist = f"arcadedb_embedded-{newver}.dist-info"
work = tempfile.mkdtemp(prefix="armb-"); libs = os.path.join(work, "lib"); os.makedirs(libs); cls = os.path.join(work, "cls"); os.makedirs(cls)
for n in names:
    if "/jars/" in n and n.endswith(".jar") and n != bridge: open(os.path.join(libs, os.path.basename(n)), "wb").write(zin.read(n))
src = os.path.join(wt, "bindings/python/src"); javas = [os.path.join(r, f) for r, _, fs in os.walk(os.path.join(src, "java")) for f in fs if f.endswith(".java")]
subprocess.run([jh + "/bin/javac", "-nowarn", "-cp", libs + "/*", "-d", cls] + javas, check=True)
subprocess.run([jh + "/bin/jar", "cf", os.path.join(work, "bridge.jar"), "-C", cls, "."], check=True)
pyfiles = {}
for f in os.listdir(os.path.join(src, "arcadedb_embedded")):
    if f.endswith(".py") and f != "_version.py":
        data = open(os.path.join(src, "arcadedb_embedded", f), "rb").read(); n = f"{pkg}/{f}"
        if n not in names or zin.read(n) != data: pyfiles[n] = data
os.makedirs(os.path.dirname(out), exist_ok=True); changed = []
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for info in zin.infolist():
        n, data = info.filename, zin.read(info.filename)
        if n == bridge: data = open(os.path.join(work, "bridge.jar"), "rb").read(); changed.append(n)
        elif n in pyfiles: data = pyfiles.pop(n); changed.append(n)
        if n.startswith(dist + "/"):
            n = newdist + n[len(dist):]
            if n.endswith("/METADATA") or n.endswith("/WHEEL"): data = data.replace(f"Version: {ver}".encode(), f"Version: {newver}".encode())
            if n.endswith("/RECORD"): data = data.replace(dist.encode(), newdist.encode())  # hashes stale on purpose: installers do not check them
        z.writestr(n, data, compress_type=zipfile.ZIP_DEFLATED)
    for n, data in pyfiles.items(): z.writestr(n, data); changed.append(n + " (new)")
shutil.rmtree(work)
print("ENTRIES DIFFERING FROM A:", *sorted(changed), sep="\n  "); print("WHEEL", out); print("SHA256", hashlib.sha256(open(out, "rb").read()).hexdigest())
