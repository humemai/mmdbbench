#!/usr/bin/env python3
"""fill.py: fill the pins of a bindings study kit from files, never by hand (the same file in every such kit). Run it with Python 3.12.

  fill.py pypi VERSION                       download the linux x86_64 wheels of `arcadedb` and `arcadedb-jvm` VERSION from PyPI, check them
                                             against PyPI's sha256, unzip them, write the pins into config.env, then SHA256SUMS
  fill.py files VERSION NATIVE.whl JVM.whl   the same from two local wheel files (for wheels that are not on PyPI)
  fill.py standin NATIVE.whl JVM.whl OUT     unzip two current wheels for a dry run and write the env file OUT (config.env is not touched)
  fill.py sums                               rewrite SHA256SUMS
  fill.py prereg OUTFILE                     PREREG.md with the pins and the checksum of SHA256SUMS filled in (the text to post)
  fill.py open                               list the pins and placeholders that are still open
"""
import compileall
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
from hostcheck import tree_hash  # noqa: E402

BASE = "$BUILD_SCRATCH/bind2612-laptop-20261127"
SUMMED = ("run_ab.sh", "drive.sh", "config.env", "env.sh", "lib.sh", "hostcheck.py", "plan.sh", "pair_ab.sh", "py.sh", "score.py", "selftest.py", "ab.py", "fill.py", "END_CODES",
          "prog/bcommon.py", "prog/callbacks.py", "prog/ingest.py", "prog/udf.py", "prog/to_jsonl.py")
PACKAGES = {"native": "arcadedb", "jvm": "arcadedb-jvm"}
PINS = ("KIT_VERSION", "KIT_ENGINE_PREFIX", "KIT_SOURCE_COMMIT", "KIT_NATIVE_WHEEL", "KIT_NATIVE_WHEEL_SHA256", "KIT_NATIVE_TREE_SHA256",
        "KIT_JVM_WHEEL", "KIT_JVM_WHEEL_SHA256", "KIT_JVM_TREE_SHA256", "KIT_TREES")


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def wheel_version(path):
    with zipfile.ZipFile(path) as z:
        meta = next(n for n in z.namelist() if n.endswith(".dist-info/METADATA"))
        return re.search(r"^Version: (\S+)$", z.read(meta).decode(), re.M).group(1)


def source_commit(path):
    with zipfile.ZipFile(path) as z:
        text = z.read("arcadedb/_build_info.py").decode()
    return re.search(r'^SOURCE_COMMIT = "([0-9a-f]{40})"', text, re.M).group(1)


def unpack(wheels, dest):
    """Unzip each wheel into <dest>/<native|jvm> (a new folder; an existing one is only reused for the very same wheel)."""
    out = {}
    for kind, path in wheels.items():
        digest, target = sha(path), os.path.join(dest, kind)
        record = target + ".wheel.sha256"
        if os.path.exists(target):
            with open(record) as f:
                assert f.read().strip() == digest, f"{target} holds another wheel: remove it first"
        else:
            tmp = target + ".tmp"
            shutil.rmtree(tmp, ignore_errors=True)
            os.makedirs(tmp)
            with zipfile.ZipFile(path) as z:
                for info in z.infolist():
                    got = z.extract(info, tmp)
                    mode = (info.external_attr >> 16) & 0o777
                    if mode & 0o111 and not info.is_dir():
                        os.chmod(got, mode)
            assert compileall.compile_dir(tmp, quiet=2, stripdir=tmp, prependdir=target), f"{path}: a file does not compile"
            os.replace(tmp, target)
            with open(record, "w") as f:
                f.write(digest + "\n")
        out[kind] = {"file": os.path.basename(path), "sha": digest, "tree": tree_hash(target)}
    return out


def pins_of(version, wheels, dest, engine):
    info = unpack(wheels, dest)
    values = {"KIT_VERSION": version, "KIT_ENGINE_PREFIX": engine, "KIT_SOURCE_COMMIT": source_commit(wheels["native"]), "KIT_TREES": dest}
    for kind in ("native", "jvm"):
        values[f"KIT_{kind.upper()}_WHEEL"] = info[kind]["file"]
        values[f"KIT_{kind.upper()}_WHEEL_SHA256"] = info[kind]["sha"]
        values[f"KIT_{kind.upper()}_TREE_SHA256"] = info[kind]["tree"]
    assert set(values) == set(PINS)
    return values


def fill_config(version, wheels):
    for kind, path in wheels.items():
        assert wheel_version(path) == version, f"{path} is version {wheel_version(path)}, not {version}"
    engine = re.match(r"\d+\.\d+\.\d+", version).group(0)
    values = pins_of(version, wheels, os.path.join(BASE, f"x-{version}"), engine)
    path = os.path.join(HERE, "config.env")
    with open(path) as f:
        text = f.read()
    for name, value in values.items():
        if f"\n{name}={value}\n" in text:
            continue
        anchor = f"\n{name}=PENDING\n"
        assert text.count(anchor) == 1, f"{name} is filled with another value: a changed pin is a new kit"
        text = text.replace(anchor, f"\n{name}={value}\n")
    with open(path + ".new", "w") as f:
        f.write(text)
    os.replace(path + ".new", path)
    for name in PINS:
        print(f"{name}={values[name]}")
    sums()


def download(version):
    wheels = {}
    for kind, package in PACKAGES.items():
        request = urllib.request.Request(f"https://pypi.org/pypi/{package}/{version}/json", headers={"User-Agent": "study-kit-fill"})
        with urllib.request.urlopen(request, timeout=60) as r:
            files = json.load(r)["urls"]
        match = [x for x in files if re.search(r"-manylinux[0-9_]*_x86_64\.whl$", x["filename"])]
        assert len(match) == 1, f"{package} {version}: not exactly one linux x86_64 wheel: {[x['filename'] for x in files]}"
        folder = os.path.join(BASE, f"dl-{version}", kind)
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, os.path.basename(match[0]["filename"]))
        if not os.path.exists(path):
            urllib.request.urlretrieve(match[0]["url"], path + ".part")
            os.replace(path + ".part", path)
        assert sha(path) == match[0]["digests"]["sha256"], f"{path} differs from PyPI's sha256"
        wheels[kind] = path
    return wheels


def sums():
    names = [n for n in SUMMED if os.path.exists(os.path.join(HERE, n))]
    with open(os.path.join(HERE, "SHA256SUMS.new"), "w") as f:
        f.write("".join(f"{sha(os.path.join(HERE, n))}  {n}\n" for n in names))
    os.replace(os.path.join(HERE, "SHA256SUMS.new"), os.path.join(HERE, "SHA256SUMS"))
    print("SHA256SUMS", len(names), "files, kit", sha(os.path.join(HERE, "SHA256SUMS")))


def config():
    with open(os.path.join(HERE, "config.env")) as f:
        return dict(line.rstrip("\n").split("=", 1) for line in f if re.match(r"KIT_[A-Z0-9_]+=", line))


def prereg(outfile):
    c = config()
    values = {"VERSION": c["KIT_VERSION"], "COMMIT": c["KIT_SOURCE_COMMIT"], "NATIVE_SHA": c["KIT_NATIVE_WHEEL_SHA256"],
              "JVM_SHA": c["KIT_JVM_WHEEL_SHA256"], "KIT": sha(os.path.join(HERE, "SHA256SUMS")), "ROUNDS": c["KIT_ROUNDS"], "MAXR": c["KIT_MAXR"]}
    # the pair table and the counts come from plan.sh list, never typed
    rows = [line.split("\t") for line in subprocess.run(["bash", os.path.join(HERE, "plan.sh"), "list"], capture_output=True, text=True, check=True).stdout.splitlines()]
    tiers = {"1": "ingest", "2": "UDF", "3": "ingest, declared types and batch size", "5": "callbacks"}
    table = ["| tier | what | A (reference) | B (compared) | arguments |", "|---|---|---|---|---|"]
    table += [f"| {t} | {tiers[t]}{' (A/A control)' if a == b else ''} | `{a}` | `{b}` | `{args}` |" for t, _c, a, b, args in rows]
    values["PAIRS"] = "\n".join(table)
    values["NPAIRS"] = str(len(rows))
    values["NAA"] = str(sum(a == b for _t, _c, a, b, _x in rows))
    assert "PENDING" not in values.values(), "fill the pins first"
    with open(os.path.join(HERE, "PREREG.md")) as f:
        text = f.read()
    for key, value in values.items():
        assert text.count(f"@{key}@") >= 1, key
        text = text.replace(f"@{key}@", value)
    assert not re.search(r"@[A-Z_]+@", text) and ", " not in text
    with open(outfile, "w") as f:
        f.write(text)
    print(outfile, len(text), "characters, kit", values["KIT"])


def main():
    assert sys.version_info[:2] == (3, 12), "run with --python 3.12: the unzipped trees are compiled for it"
    what, args = sys.argv[1], sys.argv[2:]
    if what == "pypi":
        fill_config(args[0], download(args[0]))
    elif what == "files":
        fill_config(args[0], {"native": os.path.abspath(args[1]), "jvm": os.path.abspath(args[2])})
    elif what == "standin":
        wheels = {"native": os.path.abspath(args[0]), "jvm": os.path.abspath(args[1])}
        version = wheel_version(wheels["native"])
        assert wheel_version(wheels["jvm"]) == version, "the two stand-in wheels have different versions"
        tag = sha(wheels["native"])[:8] + "-" + sha(wheels["jvm"])[:8]
        values = pins_of(version, wheels, os.path.join(BASE, f"x-standin-{tag}"), "standin")
        with open(args[2], "w") as f:
            f.write("".join(f"{k}={values[k]}\n" for k in PINS))
        print(open(args[2]).read(), end="")
    elif what == "sums":
        sums()
    elif what == "prereg":
        prereg(args[0])
    elif what == "open":
        pending = [k for k, v in config().items() if v == "PENDING"]
        with open(os.path.join(HERE, "PREREG.md")) as f:
            holes = sorted(set(re.findall(r"@[A-Z_]+@", f.read())))
        print("config.env pins still PENDING:", " ".join(pending) or "none")
        print("PREREG.md placeholders:", " ".join(holes) or "none")
    else:
        raise SystemExit(__doc__)


main()
