#!/usr/bin/env python3
"""fill.py: fill the pins of the bindings kit for ArcadeData/arcadedb-python #316 and #319 from files, never by hand (the mechanism of the dev2b kits, with a second set of pins for the released wheels). Run it with Python 3.12.

  fill.py pypi VERSION RELEASED              download the linux x86_64 wheels of `arcadedb` and `arcadedb-jvm` of VERSION (arm B and every arm of #316: KIT_*) and of RELEASED (arms A and Z of #319: KIT_A_*) from PyPI,
                                             check them against PyPI's sha256, unzip them, write the pins into config.env, then SHA256SUMS
  fill.py sums                               rewrite SHA256SUMS
  fill.py prereg OUTDIR                      PREREG-316.md and PREREG-319.md with the pins and the checksum of SHA256SUMS filled in (the texts to post)
  fill.py open                               list the pins and placeholders that are still open
"""
import compileall
import hashlib
import json
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
from study import tree_hash  # noqa: E402

BASE = "$BUILD_SCRATCH/bind2612-laptop-20261127"
SUMMED = ("run_ab.sh", "config.env", "study.py", "score.py", "cell.py", "ab.py", "fill.py", "END_CODES",
          "standin/arcadedb/__init__.py", "standin/arcadedb/_native/__init__.py", "standin/arcadedb/_native/bulk.py")
PACKAGES = {"native": "arcadedb", "jvm": "arcadedb-jvm"}
PINS = ("KIT_VERSION", "KIT_ENGINE_PREFIX", "KIT_SOURCE_COMMIT", "KIT_NATIVE_WHEEL", "KIT_NATIVE_WHEEL_SHA256", "KIT_NATIVE_TREE_SHA256",
        "KIT_JVM_WHEEL", "KIT_JVM_WHEEL_SHA256", "KIT_JVM_TREE_SHA256", "KIT_TREES")
PINS_A = tuple(n.replace("KIT_", "KIT_A_", 1) for n in PINS if n != "KIT_SOURCE_COMMIT")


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


def pins_of(version, wheels, dest, engine, released=False):
    """The pins of one pair of wheels: KIT_* for the wheel of arm B (with its source commit), KIT_A_* for the released wheel of arms A and Z."""
    info = unpack(wheels, dest)
    p = "KIT_A_" if released else "KIT_"
    values = {f"{p}VERSION": version, f"{p}ENGINE_PREFIX": engine, f"{p}TREES": dest}
    if not released:
        values["KIT_SOURCE_COMMIT"] = source_commit(wheels["native"])
    for kind in ("native", "jvm"):
        values[f"{p}{kind.upper()}_WHEEL"] = info[kind]["file"]
        values[f"{p}{kind.upper()}_WHEEL_SHA256"] = info[kind]["sha"]
        values[f"{p}{kind.upper()}_TREE_SHA256"] = info[kind]["tree"]
    assert set(values) == set(PINS_A if released else PINS)
    return values


def fill_config(version, wheels, released_version, released_wheels):
    values = {}
    for released, (v, w) in ((False, (version, wheels)), (True, (released_version, released_wheels))):
        for kind, path in w.items():
            assert wheel_version(path) == v, f"{path} is version {wheel_version(path)}, not {v}"
        engine = re.match(r"\d+\.\d+\.\d+", v).group(0)
        values.update(pins_of(v, w, os.path.join(BASE, f"x-{v}"), engine, released))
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
    for name in PINS + PINS_A:
        print(f"{name}={values[name]}")
    sums()


def retry(fn, *args):
    """The network of this laptop drops a name lookup or a connection now and then: try again up to 8 times, 10 s apart."""
    for attempt in range(8):
        try:
            return fn(*args)
        except (urllib.error.URLError, OSError) as e:
            print(f"network, try {attempt + 1}: {type(e).__name__}: {e}", file=sys.stderr)
            time.sleep(10)
    return fn(*args)


def fetch_json(url):
    request = urllib.request.Request(url, headers={"User-Agent": "study-kit-fill"})
    with urllib.request.urlopen(request, timeout=60) as r:
        return json.load(r)


def download(version):
    wheels = {}
    for kind, package in PACKAGES.items():
        files = retry(fetch_json, f"https://pypi.org/pypi/{package}/{version}/json")["urls"]
        match = [x for x in files if re.search(r"-manylinux[0-9_]*_x86_64\.whl$", x["filename"])]
        assert len(match) == 1, f"{package} {version}: not exactly one linux x86_64 wheel: {[x['filename'] for x in files]}"
        folder = os.path.join(BASE, f"dl-{version}", kind)
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, os.path.basename(match[0]["filename"]))
        if not os.path.exists(path):
            retry(urllib.request.urlretrieve, match[0]["url"], path + ".part")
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


def prereg(outdir):
    c = config()
    values = {"VERSION": c["KIT_VERSION"], "A_VERSION": c["KIT_A_VERSION"], "ENGINE": c["KIT_ENGINE_PREFIX"], "A_ENGINE": c["KIT_A_ENGINE_PREFIX"], "COMMIT": c["KIT_SOURCE_COMMIT"],
              "B_NATIVE": c["KIT_NATIVE_WHEEL_SHA256"], "B_JVM": c["KIT_JVM_WHEEL_SHA256"], "A_NATIVE": c["KIT_A_NATIVE_WHEEL_SHA256"], "A_JVM": c["KIT_A_JVM_WHEEL_SHA256"],
              "HEAP": c["KIT_HEAP"], "FIRSTKIT": c["KIT_REHEARSAL1_KIT"], "ROUNDS": str(int(c["KIT_ROUNDS"]) - 1), "MAXR": c["KIT_MAXR"], "KIT": sha(os.path.join(HERE, "SHA256SUMS"))}
    assert "PENDING" not in values.values(), "fill the pins first"
    os.makedirs(outdir, exist_ok=True)
    for name in ("PREREG-316.md", "PREREG-319.md"):
        with open(os.path.join(HERE, name)) as f:
            text = f.read()
        for key, value in values.items():
            text = text.replace(f"@{key}@", value)
        assert not re.search(r"@[A-Z_]+@", text) and "\u2014" not in text, name
        with open(os.path.join(outdir, name), "w") as f:
            f.write(text)
        print(name, "filled,", len(text), "characters, kit", values["KIT"])


def main():
    assert sys.version_info[:2] == (3, 12), "run with --python 3.12: the unzipped trees are compiled for it"
    what, args = sys.argv[1], sys.argv[2:]
    if what == "pypi":
        fill_config(args[0], download(args[0]), args[1], download(args[1]))
    elif what == "sums":
        sums()
    elif what == "prereg":
        prereg(args[0])
    elif what == "open":
        pending = [k for k, v in config().items() if v == "PENDING"]
        holes = set()
        for name in ("PREREG-316.md", "PREREG-319.md"):
            with open(os.path.join(HERE, name)) as f:
                holes |= set(re.findall(r"@[A-Z_]+@", f.read()))
        print("config.env pins still PENDING:", " ".join(pending) or "none")
        print("PREREG placeholders:", " ".join(sorted(holes)) or "none")
    else:
        raise SystemExit(__doc__)


main()
