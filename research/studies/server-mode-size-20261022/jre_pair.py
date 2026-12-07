#!/usr/bin/env python3
"""jre_pair.py WHEEL CLASSES.json WORKDIR OUT.json: build the bundled JRE twice with the wheel build's own recipe (jdeps module detection over
the jars, jre_module_exclusions after #452 = java.desktop, jdk.jfr, java.compiler; + jdk.management,jdk.zipfs,jdk.unsupported,jdk.incubator.vector;
jlink --strip-debug --compress zip-9; strip --strip-unneeded): once from all shipped jars, once from the jars without the server-only class.
Uses the GraalVM CE 25 JDK that the native builds use (not the Corretto 25 of the wheel build); the module universe is limited to the modules the wheel's own JRE contains (its jre/release file), so GraalVM-only modules do not inflate the image."""
import re, json, os, shutil, subprocess, sys, zipfile, zlib, glob
wheel, classes, work, outp = sys.argv[1:5]
G = glob.glob(os.path.expanduser("~/build-scratch/graalvm-dl-25.4.4.1.1/graalvm-community-*"))[0]
cls = json.load(open(classes)); res = {}
zipfile.ZipFile(wheel).extractall(work + "/pkg-full", [n for n in zipfile.ZipFile(wheel).namelist() if n.startswith("arcadedb_embedded/") and "/jre/" not in n])
jars_all = sorted(os.listdir(work + "/pkg-full/arcadedb_embedded/jars"))
shutil.rmtree(work + "/pkg-core", ignore_errors=True); shutil.copytree(work + "/pkg-full", work + "/pkg-core")
for j in jars_all:
    if cls[j]["class"] == "server-only": os.remove(f"{work}/pkg-core/arcadedb_embedded/jars/{j}")
wz = zipfile.ZipFile(wheel); rel = wz.read("arcadedb_embedded/jre/release").decode(); wheel_mods = set(re.search(r'MODULES="([^"]*)"', rel).group(1).split())
avail = {f[:-5] for f in os.listdir(G + "/jmods")} & wheel_mods; excl = {"java.desktop", "jdk.jfr", "java.compiler"}
def deflated(path):
    tot = n = u = 0
    for dp, _, fs in os.walk(path):
        for f in fs:
            p = os.path.join(dp, f)
            if os.path.islink(p): continue
            b = open(p, "rb").read(); u += len(b); n += 1; tot += len(zlib.compress(b, 6))
    return n, u, tot
for tag in ("full", "core"):
    jd = f"{work}/pkg-{tag}/arcadedb_embedded/jars"
    jars = [f"{jd}/{j}" for j in sorted(os.listdir(jd)) if not any(s in j for s in ("jboss", "wildfly", "smallrye", "spatial-extras"))]
    p = subprocess.run([G + "/bin/jdeps", "--print-module-deps", "--ignore-missing-deps", "--multi-release", "25"] + jars, capture_output=True, text=True)
    det = sorted({m.strip() for m in p.stdout.replace("\n", ",").split(",") if m.strip() and m.strip() in avail} - excl)
    mods = sorted(set(det) | {"jdk.management", "jdk.zipfs", "jdk.unsupported", "jdk.incubator.vector"})
    out = f"{work}/jre-{tag}"; shutil.rmtree(out, ignore_errors=True)
    subprocess.run([G + "/bin/jlink", "--module-path", G + "/jmods", "--add-modules", ",".join(mods), "--ignore-signing-information", "--strip-debug",
                    "--no-man-pages", "--no-header-files", "--compress", "zip-9", "--output", out], check=True)
    subprocess.run("find %s -name '*.so' -type f -exec strip --strip-unneeded {} +" % out, shell=True)
    n, u, d = deflated(out)
    res[tag] = {"jars": len(jars_all) if tag == "full" else len(os.listdir(jd)), "modules": mods, "jre_files": n, "jre_uncompressed": u, "jre_deflated6": d,
                "jdeps_stderr_tail": p.stderr.strip().splitlines()[-1:] }
res["modules_only_with_server_jars"] = sorted(set(res["full"]["modules"]) - set(res["core"]["modules"]))
json.dump(res, open(outp, "w"), indent=1); print({k: (v if k == "modules_only_with_server_jars" else {a: b for a, b in v.items() if a != "modules"}) for k, v in res.items()})
