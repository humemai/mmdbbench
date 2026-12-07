"""bind_fill.py pins|prereg: fill config.env and the PREREG files from the files on disk, never by hand.

pins    wheel sha256 (checked against the wheel file) and tree hashes (study.py's function) into config.env
prereg  @A_NATIVE@, @B_NATIVE@, @A_JVM@, @B_JVM@ (wheel sha256) and @KIT@ (sha256 of SHA256SUMS) into PREREG-*.md, written to OUTDIR
"""
import hashlib
import importlib.util
import os
import sys

KIT = "$REPOS/humemai/mmdbbench/.notes/bench/repros/bind316-319-laptop-20261127"
BASE = "$BUILD_SCRATCH/bindmeas-laptop-20261127"
KEYS = ("A_NATIVE", "B_NATIVE", "A_JVM", "B_JVM")
WHEELS = {
    "A_NATIVE": "dl-pypi/arcadedb-26.11.1-py3-none-manylinux_2_28_x86_64.whl",
    "B_NATIVE": "dl-ci/arcadedb-26.12.1.dev0-py3-none-manylinux_2_28_x86_64.whl",
    "A_JVM": "dl-pypi/arcadedb_jvm-26.11.1-py3-none-manylinux_2_28_x86_64.whl",
    "B_JVM": "dl-pypi/arcadedb_jvm-26.11.1.post4-py3-none-manylinux_2_28_x86_64.whl",
}


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def wheel_shas():
    pins = {}
    for line in open(os.path.join(BASE, "wheels.sha256")):
        digest, rel = line.split()
        pins[rel] = digest
    out = {}
    for key, rel in WHEELS.items():
        got = sha(os.path.join(BASE, rel))
        assert got == pins[rel] and len(got) == 64, (key, got, pins[rel])
        out[key] = got
    return out


def main():
    spec = importlib.util.spec_from_file_location("study", os.path.join(KIT, "study.py"))
    study = importlib.util.module_from_spec(spec)
    sys.dont_write_bytecode = True
    spec.loader.exec_module(study)
    shas = wheel_shas()
    if sys.argv[1] == "pins":
        path = os.path.join(KIT, "config.env")
        text = open(path).read()
        for key in KEYS:
            for name, value in ((f"BIND_WHEEL_{key}", shas[key]), (f"BIND_TREE_{key}", study.tree_hash(os.path.join(BASE, "x", key)))):
                anchor = f"{name}=PENDING\n"
                assert text.count(anchor) == 1, anchor
                text = text.replace(anchor, f"{name}={value}\n")
                print(name, value)
        open(path + ".new", "w").write(text)
        os.replace(path + ".new", path)
    elif sys.argv[1] == "prereg":
        outdir = sys.argv[2]
        os.makedirs(outdir, exist_ok=True)
        values = dict(shas, KIT=sha(os.path.join(KIT, "SHA256SUMS")))
        for name, keys in (("PREREG-316.md", ("B_NATIVE", "KIT")), ("PREREG-319.md", KEYS + ("KIT",))):
            text = open(os.path.join(KIT, name)).read()
            for key in keys:
                assert text.count(f"@{key}@") == 1, (name, key)
                text = text.replace(f"@{key}@", values[key])
            assert "@" not in text, name
            assert ", " not in text, name
            open(os.path.join(outdir, name), "w").write(text)
            print(name, "filled,", len(text), "characters, kit", values["KIT"])
    else:
        raise SystemExit("pins or prereg")


main()
