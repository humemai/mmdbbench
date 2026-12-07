#!/usr/bin/env python3
"""fill.py: fill the pins of the JVM cold-start kit from PyPI, never by hand. Run it with Python 3.12.

  fill.py pypi V1 V2           download the linux x86_64 `arcadedb-jvm` wheels V1 V2 from PyPI, check them against PyPI's sha256, unzip them into <BASE>/x-V1_V2/W1..W2,
                               write the pins into config.env, then SHA256SUMS. V1 = the release before the archive, V2 = the latest wheel with it.
  fill.py sums                 rewrite SHA256SUMS
  fill.py prereg OUTFILE       PREREG.md with the pins and the checksum of SHA256SUMS filled in (the text to post)
  fill.py open                 list the pins and placeholders that are still open
"""
import compileall
import hashlib
import json
import os
import re
import shutil
import sys
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
from study import tree_hash  # noqa: E402

BASE = "$BUILD_SCRATCH/jvm-coldstart-313-2612dev2-laptop-20261207-wheels"
SUMMED = ("run_ab.sh", "config.env", "study.py", "scorelib.py", "score.py", "plan.py", "cell.py", "tmpl.py", "gen.py", "ab.py", "fill.py", "selftest.py", "END_CODES")
IDS = ("W1", "W2")
PIN_NAMES = ("VERSION", "WHEEL", "WHEEL_SHA256", "TREE_SHA256")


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


def fill_config(versions):
    assert len(versions) == len(IDS) == len(set(versions)), "two different versions"
    dest = os.path.join(BASE, "x-" + "_".join(versions))
    wheels = {}
    for wid, version in zip(IDS, versions):
        wheels[wid] = download(version)
        assert wheel_version(wheels[wid]) == version, f"{wheels[wid]} is version {wheel_version(wheels[wid])}, not {version}"
    info = unpack(wheels, dest)
    values = {"KIT_TREES": dest}
    for wid, version in zip(IDS, versions):
        values.update({f"KIT_{wid}_VERSION": version, f"KIT_{wid}_WHEEL": info[wid]["file"], f"KIT_{wid}_WHEEL_SHA256": info[wid]["sha"], f"KIT_{wid}_TREE_SHA256": info[wid]["tree"]})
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
    for name, value in values.items():
        print(f"{name}={value}")
    sums()


def download(version):
    request = urllib.request.Request(f"https://pypi.org/pypi/arcadedb-jvm/{version}/json", headers={"User-Agent": "study-kit-fill"})
    with urllib.request.urlopen(request, timeout=60) as r:
        files = json.load(r)["urls"]
    match = [x for x in files if re.search(r"-manylinux[0-9_]*_x86_64\.whl$", x["filename"])]
    assert len(match) == 1, f"arcadedb-jvm {version}: not exactly one linux x86_64 wheel: {[x['filename'] for x in files]}"
    folder = os.path.join(BASE, f"dl-{version}")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, os.path.basename(match[0]["filename"]))
    if not os.path.exists(path):
        urllib.request.urlretrieve(match[0]["url"], path + ".part")
        os.replace(path + ".part", path)
    assert sha(path) == match[0]["digests"]["sha256"], f"{path} differs from PyPI's sha256"
    return path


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
    rounds, reps, maxr = int(c["KIT_ROUNDS"]), int(c["KIT_REPS"]), int(c["KIT_MAXR"])
    values = {"KIT": sha(os.path.join(HERE, "SHA256SUMS")), "REPS": str(reps), "CLEAN": str(rounds - 1), "PROCS": str(reps * (rounds - 1)), "MAXCLEAN": str(maxr - 1), "FIRSTMAX": str(int(c["KIT_MAXR_FIRST_RUN"]) - 1),
              "HEAP": c["KIT_HEAP"], "MINPAIRS": c["KIT_MIN_PAIRS"]}
    trees = c["KIT_TREES"]
    for n, wid in enumerate(IDS, 1):
        values[f"V{n}"] = c[f"KIT_{wid}_VERSION"]
        values[f"SHA{n}"] = c[f"KIT_{wid}_WHEEL_SHA256"]
        jsa = [os.path.getsize(os.path.join(b_, f)) for b_, _, fs in os.walk(os.path.join(trees, wid)) for f in fs if f.endswith(".jsa")]
        if n == 2:
            assert len(jsa) == 1, f"{wid}: expected one .jsa file, found {len(jsa)}"
            values["JSA"] = format(jsa[0], ",")
        else:
            assert not jsa, f"{wid}: expected no .jsa file, found {len(jsa)}"
        request = urllib.request.Request(f"https://pypi.org/pypi/arcadedb-jvm/{values[f'V{n}']}/json", headers={"User-Agent": "study-kit-fill"})
        with urllib.request.urlopen(request, timeout=60) as r:
            values[f"UP{n}"] = min(x["upload_time"][:10] for x in json.load(r)["urls"])
    assert "PENDING" not in values.values(), "fill the pins first"
    with open(os.path.join(HERE, "PREREG.md")) as f:
        text = f.read()
    for key, value in values.items():
        assert text.count(f"@{key}@") >= 1 or key in ("UP1", "UP2", "SHA1", "SHA2"), key
        text = text.replace(f"@{key}@", value)
    assert not re.search(r"@[A-Z_0-9]+@", text) and "\u2014" not in text
    with open(outfile, "w") as f:
        f.write(text)
    print(outfile, len(text), "characters, kit", values["KIT"])


def main():
    assert sys.version_info[:2] == (3, 12), "run with --python 3.12: the unzipped trees are compiled for it"
    what, args = sys.argv[1], sys.argv[2:]
    if what == "pypi":
        fill_config(args)
    elif what == "sums":
        sums()
    elif what == "prereg":
        prereg(args[0])
    elif what == "open":
        pending = [k for k, v in config().items() if v == "PENDING"]
        with open(os.path.join(HERE, "PREREG.md")) as f:
            holes = sorted(set(re.findall(r"@[A-Z_0-9]+@", f.read())))
        print("config.env pins still PENDING:", " ".join(pending) or "none")
        print("PREREG.md placeholders:", " ".join(holes) or "none")
    else:
        raise SystemExit(__doc__)


main()
