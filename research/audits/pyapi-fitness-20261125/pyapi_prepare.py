"""Prepare steps with no model call and no network after the first resolve:

  pyapi_prepare.py wheels WHICH --native PATH --jvm PATH --commit SHA --note TEXT   copy the two wheels to disk, record sha256, version, size
                                                                                  (WHICH = before | after) in pyapi_wheels.json
  pyapi_prepare.py envs [CELL ...]       resolve the `uv run --with ...` environment of the cells, write pyapi_env.json
  pyapi_prepare.py templates [CELL ...]  build the store templates (seeded, schema, empty) of the cells with their own library
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
import zipfile

import pyapi_arms as A
import pyapi_sandbox as X
import pyapi_p5store as S

HERE = os.path.dirname(os.path.abspath(__file__))


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def wheel_record(src, dest_dir, commit, note):
    os.makedirs(dest_dir, exist_ok=True)
    dest = os.path.join(dest_dir, os.path.basename(src))
    if not os.path.exists(dest) or sha256_file(dest) != sha256_file(src):
        shutil.copy2(src, dest)
    with zipfile.ZipFile(dest) as z:
        meta = next(n for n in z.namelist() if n.endswith(".dist-info/METADATA"))
        text = z.read(meta).decode()
    name = next(ln.split(": ", 1)[1] for ln in text.splitlines() if ln.startswith("Name: "))
    ver = next(ln.split(": ", 1)[1] for ln in text.splitlines() if ln.startswith("Version: "))
    return {"path": dest, "file": os.path.basename(dest), "sha256": sha256_file(dest), "bytes": os.path.getsize(dest), "name": name, "version": ver,
            "source_commit": commit, "note": note}


def cmd_wheels(a):
    p = os.path.join(HERE, "pyapi_wheels.json")
    d = json.load(open(p)) if os.path.exists(p) else {}
    dest = os.path.join(A.WORK_ROOT, "wheels", a.which)
    d[a.which] = {"native": wheel_record(a.native, dest, a.commit_native or a.commit, a.note), "jvm": wheel_record(a.jvm, dest, a.commit_jvm or a.commit, a.note)}
    json.dump(d, open(p, "w"), indent=1)
    print(json.dumps(d[a.which], indent=1))


def cmd_envs(a):
    for cell in a.cells or A.ALL_CELLS:
        if not A.available(cell) or (A.STAND_IN and cell.endswith("-after")):
            print(f"{cell}: wheel not recorded yet (or stand-in), skipped")
            continue
        e = X.resolve_env(cell)
        allenv = X.load_env()
        allenv[cell] = e
        json.dump(allenv, open(X.ENV_PATH, "w"), indent=1)
        print(cell, e["python"], len(e["packages"]), "packages")


def cmd_templates(a):
    seed = S.build_seed()
    for cell in a.cells or A.ALL_CELLS:
        if not A.available(cell) or (A.STAND_IN and cell.endswith("-after")):
            print(f"{cell}: wheel not recorded yet (or stand-in), skipped")
            continue
        print(cell, X.build_templates(cell, seed))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("wheels")
    w.add_argument("which", choices=["before", "after"])
    w.add_argument("--native", required=True)
    w.add_argument("--jvm", required=True)
    w.add_argument("--commit", required=True)
    w.add_argument("--commit-native")
    w.add_argument("--commit-jvm")
    w.add_argument("--note", default="")
    for n in ("envs", "templates"):
        e = sub.add_parser(n)
        e.add_argument("cells", nargs="*")
    a = ap.parse_args()
    {"wheels": cmd_wheels, "envs": cmd_envs, "templates": cmd_templates}[a.cmd](a)


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    main()
