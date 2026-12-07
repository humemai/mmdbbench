#!/usr/bin/env python3
"""Byte-identity guard for a post release of the Python bindings (DECISIONS #297).

A `26.11.1.postN` wheel may differ from the released `26.11.1` wheel only in the bindings glue.
The engine must be the same. This script compares the ENGINE part of two builds of the same
package and exits 0 only when it is identical.

  uv run --no-project python -I post1_identity_check.py RELEASED CANDIDATE [--bridge NAME]...
  uv run --no-project python -I post1_identity_check.py --selftest

RELEASED and CANDIDATE are two wheel files, or two directories of unzipped trees, of the same
package (both `arcadedb-jvm`, or both `arcadedb` native). Mixed or unknown kinds exit 2.

arcadedb-jvm (kind jvm): the lib directory is the one that holds arcadedb-engine-*.jar
(`arcadedb/jars/`). Every `.jar` there is hashed (sha256). Added, removed and changed jars are
listed. The bridge jar of the bindings (`arcadedb-python-bridge.jar`, the Java in
src/java/com/arcadedb/python, compiled during the wheel build, so its bytes carry timestamps) is
EXPECTED to differ: it is reported on its own and never fails the guard. Also compared: the
engine stamp (`version`, `buildNumber` of com/arcadedb/arcadedb.properties inside the
engine jar) and ENGINE_SNAPSHOT / ENGINE_IMAGE_DIGEST of arcadedb/_version.py.

arcadedb native (kind native): the wheel has no jars. The engine stamp is the `buildNumber =
<40 hex>` line of arcadedb.properties that the native image embeds in libarcadedb.so, plus
ENGINE_VERSION, ENGINE_SNAPSHOT and ENGINE_IMAGE_DIGEST of arcadedb/_build_info.py. The library
file itself (sha256) and SOURCE_COMMIT are reported as EXPECTED to differ: the library is rebuilt
from the unchanged engine commit with new glue.

Exit codes: 0 engine identical, 1 engine differs (or a stamp is missing on one side, because
"not found" is not "equal"), 2 usage error or unreadable input. Output is ASCII only.
Reads only; writes nothing outside the temporary directory of --selftest.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import re
import sys
import tempfile
import zipfile
from pathlib import Path

BRIDGE_DEFAULT = ("arcadedb-python-bridge.jar",)
ENGINE_JAR = re.compile(r"(?:^|/)arcadedb-engine-[^/]*\.jar$")
NATIVE_LIB = re.compile(r"(?:^|/)_native/(?:lib)?arcadedb\.(?:so|dylib|dll)$")
STAMP_LINE = re.compile(rb"^buildNumber\s*=\s*([0-9a-f]{40})\s*$", re.M)
STAMP_NATIVE = re.compile(rb"buildNumber = ([0-9a-f]{40})")
ASSIGN = r"^{key} = (.+?)(?:\s+#.*)?\s*$"


class Tree:
    """A wheel (zip file) or an unzipped directory, read only."""

    def __init__(self, path: Path):
        self.path = path
        self.zf = None
        self.names_list: list[str] = []
        if path.is_dir():
            root = path.resolve()
            for p in sorted(root.rglob("*")):
                if p.is_file():
                    self.names_list.append(p.relative_to(root).as_posix())
            self.root = root
        elif path.is_file():
            self.zf = zipfile.ZipFile(path)
            self.names_list = [n for n in self.zf.namelist() if not n.endswith("/")]
        else:
            raise FileNotFoundError(str(path))

    def names(self) -> list[str]:
        return self.names_list

    def read(self, name: str) -> bytes:
        if self.zf is not None:
            return self.zf.read(name)
        return (self.root / name).read_bytes()

    def sha256(self, name: str) -> str:
        h = hashlib.sha256()
        with self._open(name) as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()

    def _open(self, name: str):
        if self.zf is not None:
            return self.zf.open(name)
        return open(self.root / name, "rb")

    def find_stamp_stream(self, name: str, pattern: re.Pattern) -> list[str]:
        """Every distinct match of pattern (one group) in a big file, read in chunks."""
        found: set[str] = set()
        carry = b""
        with self._open(name) as fh:
            for chunk in iter(lambda: fh.read(1 << 22), b""):
                buf = carry + chunk
                for m in pattern.finditer(buf):
                    found.add(m.group(1).decode("ascii"))
                carry = buf[-96:]
        return sorted(found)


def kind_of(tree: Tree) -> str:
    names = tree.names()
    if any(NATIVE_LIB.search(n) for n in names):
        return "native"
    if any(ENGINE_JAR.search(n) for n in names):
        return "jvm"
    return "unknown"


def py_assigns(tree: Tree, member_re: str, keys: tuple[str, ...]) -> dict[str, str]:
    """Values the recording file (_version.py or _build_info.py) assigns, as source text."""
    out: dict[str, str] = {}
    for n in tree.names():
        if re.fullmatch(member_re, n):
            text = tree.read(n).decode("utf-8", "replace")
            for key in keys:
                m = re.search(ASSIGN.format(key=key), text, re.M)
                if m:
                    out[key] = m.group(1)
    return out


def _none_as_absent(v):
    """A recording line `KEY = None` and no line at all both mean 'none' (a builder newer than the post3 tag writes the lines)."""
    return None if v in (None, "None", "", "''", '""') else v


def jvm_facts(tree: Tree, bridge: tuple[str, ...]) -> dict:
    jar_names = [n for n in tree.names() if ENGINE_JAR.search(n)]
    if not jar_names:
        raise ValueError(f"{tree.path}: no arcadedb-engine-*.jar")
    libdirs = sorted({n.rsplit("/", 1)[0] if "/" in n else "" for n in jar_names})
    if len(libdirs) != 1:
        raise ValueError(f"{tree.path}: engine jars in more than one directory: {libdirs}")
    libdir = libdirs[0]
    prefix = libdir + "/" if libdir else ""
    jars: dict[str, str] = {}
    for n in tree.names():
        if n.startswith(prefix) and "/" not in n[len(prefix):] and n.endswith(".jar"):
            jars[n[len(prefix):]] = tree.sha256(n)
    engine_jars = sorted(j for j in jars if re.fullmatch(r"arcadedb-engine-[^/]*\.jar", j))
    stamp = {}
    for j in engine_jars:
        try:
            with zipfile.ZipFile(io.BytesIO(tree.read(prefix + j))) as jz:
                props = jz.read("com/arcadedb/arcadedb.properties")
        except (KeyError, zipfile.BadZipFile):
            stamp[j] = None
            continue
        m = STAMP_LINE.search(props)
        v = re.search(rb"^version\s*=\s*(\S+)\s*$", props, re.M)
        stamp[j] = {
            "buildNumber": m.group(1).decode() if m else None,
            "version": v.group(1).decode() if v else None,
        }
    rec = py_assigns(
        tree, r"[^/]+/_version\.py", ("__version__", "ENGINE_SNAPSHOT", "ENGINE_IMAGE_DIGEST")
    )
    return {
        "libdir": libdir,
        "jars": jars,
        "bridge": {b: jars[b] for b in bridge if b in jars},
        "stamp": stamp,
        "record": rec,
    }


def native_facts(tree: Tree) -> dict:
    libs = [n for n in tree.names() if NATIVE_LIB.search(n)]
    if len(libs) != 1:
        raise ValueError(f"{tree.path}: expected one native library, found {libs}")
    lib = libs[0]
    stamps = tree.find_stamp_stream(lib, STAMP_NATIVE)
    rec = py_assigns(
        tree,
        r"[^/]+/_build_info\.py",
        ("ENGINE_VERSION", "ENGINE_SNAPSHOT", "ENGINE_IMAGE_DIGEST", "SOURCE_COMMIT"),
    )
    return {"lib": lib, "lib_sha256": tree.sha256(lib), "stamps": stamps, "record": rec}


def compare_jvm(a: dict, b: dict, out: list[str]) -> list[str]:
    """Appends report lines to out; returns the problems (empty = engine identical)."""
    bad: list[str] = []
    ja, jb = a["jars"], b["jars"]
    bridge_names = set(a["bridge"]) | set(b["bridge"])
    eng_a = {k: v for k, v in ja.items() if k not in bridge_names}
    eng_b = {k: v for k, v in jb.items() if k not in bridge_names}
    removed = sorted(set(eng_a) - set(eng_b))
    added = sorted(set(eng_b) - set(eng_a))
    changed = sorted(k for k in set(eng_a) & set(eng_b) if eng_a[k] != eng_b[k])
    same = len(set(eng_a) & set(eng_b)) - len(changed)
    out.append(f"lib dir: released {a['libdir']!r}, candidate {b['libdir']!r}")
    out.append(
        f"engine jars: released {len(eng_a)}, candidate {len(eng_b)}, identical {same}, "
        f"added {len(added)}, removed {len(removed)}, changed {len(changed)}"
    )
    for tag, items in (("ADDED", added), ("REMOVED", removed), ("CHANGED", changed)):
        for j in items:
            out.append(f"  {tag} {j}")
            bad.append(f"engine jar {tag.lower()}: {j}")
    if a["libdir"] != b["libdir"]:
        bad.append("lib directory differs")
    for tag, side in (("released", a), ("candidate", b)):
        for j, s in side["stamp"].items():
            if not s or not s["buildNumber"]:
                bad.append(f"{tag}: no buildNumber in the engine jar {j}")
    sa = {j: s for j, s in a["stamp"].items() if s}
    sb = {j: s for j, s in b["stamp"].items() if s}
    for j in sorted(set(sa) | set(sb)):
        out.append(f"engine stamp {j}: released {sa.get(j)}, candidate {sb.get(j)}")
    if {j: s for j, s in sa.items()} != {j: s for j, s in sb.items()}:
        bad.append("engine stamp (jar name, version, buildNumber) differs")
    for key in ("ENGINE_SNAPSHOT", "ENGINE_IMAGE_DIGEST"):
        ra, rb = _none_as_absent(a["record"].get(key)), _none_as_absent(b["record"].get(key))
        out.append(f"{key}: released {ra}, candidate {rb}")
        if ra != rb:
            bad.append(f"{key} differs")
    out.append(
        f"__version__: released {a['record'].get('__version__')}, "
        f"candidate {b['record'].get('__version__')} (expected to differ)"
    )
    for name in sorted(set(BRIDGE_DEFAULT) | bridge_names):
        sa_, sb_ = a["bridge"].get(name), b["bridge"].get(name)
        if sa_ is None or sb_ is None:
            out.append(f"WARN bridge jar {name}: released {sa_ and sa_[:12]}, candidate {sb_ and sb_[:12]} (missing on a side)")
        elif sa_ == sb_:
            out.append(f"NOTE bridge jar {name}: identical ({sa_[:12]}); a glue change normally changes it")
        else:
            out.append(f"bridge jar {name}: differs as expected ({sa_[:12]} -> {sb_[:12]})")
    return bad


def compare_native(a: dict, b: dict, out: list[str]) -> list[str]:
    bad: list[str] = []
    for tag, side in (("released", a), ("candidate", b)):
        if len(side["stamps"]) != 1:
            bad.append(
                f"{tag}: expected one engine buildNumber in {side['lib']}, found {side['stamps']}"
            )
    out.append(f"engine buildNumber in the library: released {a['stamps']}, candidate {b['stamps']}")
    if a["stamps"] != b["stamps"]:
        bad.append("engine buildNumber in the native library differs")
    for key in ("ENGINE_VERSION", "ENGINE_SNAPSHOT", "ENGINE_IMAGE_DIGEST"):
        ra, rb = a["record"].get(key), b["record"].get(key)
        if key != "ENGINE_VERSION":
            ra, rb = _none_as_absent(ra), _none_as_absent(rb)
        out.append(f"{key}: released {ra}, candidate {rb}")
        if key == "ENGINE_VERSION" and (ra is None or rb is None):
            bad.append(f"{key} missing")
        if ra != rb:
            bad.append(f"{key} differs")
    if a["lib"] != b["lib"]:
        bad.append(f"library path differs: {a['lib']} vs {b['lib']}")
    if a["lib_sha256"] == b["lib_sha256"]:
        out.append(f"NOTE native library: identical ({a['lib_sha256'][:12]}); a glue change normally changes it")
    else:
        out.append(
            f"native library {b['lib']}: differs as expected "
            f"({a['lib_sha256'][:12]} -> {b['lib_sha256'][:12]})"
        )
    out.append(
        f"SOURCE_COMMIT: released {a['record'].get('SOURCE_COMMIT')}, "
        f"candidate {b['record'].get('SOURCE_COMMIT')} (expected to differ)"
    )
    return bad


def check(released: Path, candidate: Path, bridge: tuple[str, ...]) -> tuple[int, list[str]]:
    out: list[str] = []
    try:
        ta, tb = Tree(released), Tree(candidate)
        ka, kb = kind_of(ta), kind_of(tb)
        out.append(f"released:  {released} ({ka})")
        out.append(f"candidate: {candidate} ({kb})")
        if ka != kb or ka == "unknown":
            out.append(f"ERROR kinds differ or are unknown: {ka} vs {kb}")
            return 2, out
        if ka == "jvm":
            bad = compare_jvm(jvm_facts(ta, bridge), jvm_facts(tb, bridge), out)
        else:
            bad = compare_native(native_facts(ta), native_facts(tb), out)
    except (OSError, ValueError, zipfile.BadZipFile) as e:
        out.append(f"ERROR {e}")
        return 2, out
    if bad:
        out.extend(f"FAIL {p}" for p in bad)
        out.append("RESULT: engine part DIFFERS: this build is not a post release of the same engine")
        return 1, out
    out.append("RESULT: engine part identical")
    return 0, out


# ---------------------------------------------------------------- selftest


def _props(build: str, version: str = "26.11.1") -> bytes:
    return (
        f"version = {version}\ngroupId = com.arcadedb\nartifactId = arcadedb-engine\n"
        f"buildNumber = {build}\ntimestamp =  1793826579842\nbranch = main\n"
    ).encode()


def _jar(build: str, salt: bytes = b"") -> bytes:
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, "w") as z:
        z.writestr("com/arcadedb/arcadedb.properties", _props(build))
        z.writestr("com/arcadedb/Engine.class", b"engine" + salt)
    return bio.getvalue()


B1 = "a" * 40
B2 = "b" * 40


def _jvm_wheel(path: Path, *, build=B1, bridge=b"bridge-v1", extra=None, drop=(), change=None,
               version="26.11.1", snapshot="None") -> None:
    files = {
        "arcadedb/jars/arcadedb-engine-26.11.1.jar": _jar(build),
        "arcadedb/jars/arcadedb-server-26.11.1.jar": b"server",
        "arcadedb/jars/lucene-core-10.5.2.jar": b"lucene",
        "arcadedb/jars/arcadedb-python-bridge.jar": bridge,
        "arcadedb/jre/lib/jrt-fs.jar": b"jrt",
        "arcadedb/_version.py": (
            f'__version__ = "{version}"\nENGINE_SNAPSHOT = {snapshot}\nENGINE_IMAGE_DIGEST = None\n'
        ).encode(),
    }
    for k in drop:
        del files[k]
    files.update(extra or {})
    files.update(change or {})
    with zipfile.ZipFile(path, "w") as z:
        for k, v in files.items():
            z.writestr(k, v)


def _native_wheel(path: Path, *, build=B1, lib_tail=b"", version="26.11.1", commit="c" * 40,
                  stamp=True, snapshot_lines=True) -> None:
    lib = b"\x7fELF" + b"\0" * 5000000 + (_props(build) if stamp else b"nothing") + lib_tail
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("arcadedb/_native/libarcadedb.so", lib)
        z.writestr(
            "arcadedb/_build_info.py",
            (
                f'ENGINE_VERSION = "{version}"  # x\n'
                + ('ENGINE_SNAPSHOT = None  # y\nENGINE_IMAGE_DIGEST = None  # z\n' if snapshot_lines else "")
                + f'SOURCE_COMMIT = "{commit}"  # w\n'
            ).encode(),
        )


def selftest() -> int:
    failures: list[str] = []
    with tempfile.TemporaryDirectory(prefix="post1-guard-") as d:
        d = Path(d)

        def expect(name: str, rc_want: int, a: Path, b: Path, must_contain: tuple[str, ...] = ()):
            rc, lines = check(a, b, BRIDGE_DEFAULT)
            text = "\n".join(lines)
            ok = rc == rc_want and all(s in text for s in must_contain)
            print(f"{'PASS' if ok else 'FAIL'} {name}: rc {rc}, want {rc_want}")
            if not ok:
                failures.append(name)
                print(text)

        rel = d / "rel.whl"
        _jvm_wheel(rel)
        # identical file, itself
        expect("jvm released vs itself", 0, rel, rel)
        # only the bridge differs (and __version__)
        c = d / "c-bridge.whl"
        _jvm_wheel(c, bridge=b"bridge-v2", version="26.11.1.post1")
        expect("jvm bridge differs only", 0, rel, c, ("differs as expected", "arcadedb-python-bridge.jar"))
        # an engine jar changed
        c = d / "c-changed.whl"
        _jvm_wheel(c, change={"arcadedb/jars/arcadedb-server-26.11.1.jar": b"server2"})
        expect("jvm engine jar changed", 1, rel, c, ("CHANGED arcadedb-server-26.11.1.jar",))
        # an engine jar added
        c = d / "c-added.whl"
        _jvm_wheel(c, extra={"arcadedb/jars/new-lib-1.0.jar": b"x"})
        expect("jvm jar added", 1, rel, c, ("ADDED new-lib-1.0.jar",))
        # an engine jar removed
        c = d / "c-removed.whl"
        _jvm_wheel(c, drop=("arcadedb/jars/lucene-core-10.5.2.jar",))
        expect("jvm jar removed", 1, rel, c, ("REMOVED lucene-core-10.5.2.jar",))
        # another engine commit
        c = d / "c-build.whl"
        _jvm_wheel(c, build=B2)
        expect("jvm other buildNumber", 1, rel, c, ("buildNumber",))
        # a snapshot recording differs
        c = d / "c-snap.whl"
        _jvm_wheel(c, snapshot='"26.12.1-SNAPSHOT"')
        expect("jvm ENGINE_SNAPSHOT differs", 1, rel, c, ("ENGINE_SNAPSHOT differs",))
        # bridge missing on a side: warning only
        c = d / "c-nobridge.whl"
        _jvm_wheel(c, drop=("arcadedb/jars/arcadedb-python-bridge.jar",))
        expect("jvm bridge missing is a warning", 0, rel, c, ("WARN bridge jar",))
        # a jar outside the lib dir (jre/lib/jrt-fs.jar) is not compared
        c = d / "c-jrt.whl"
        _jvm_wheel(c, change={"arcadedb/jre/lib/jrt-fs.jar": b"other"})
        expect("jvm jar outside lib dir ignored", 0, rel, c)
        # directories of unzipped trees
        for name in ("rel", "c-bridge"):
            with zipfile.ZipFile(d / (name + ".whl")) as z:
                z.extractall(d / (name + "-tree"))
        expect("jvm directory vs directory", 0, d / "rel-tree", d / "c-bridge-tree")
        expect("jvm wheel vs directory", 0, rel, d / "c-bridge-tree")
        # unreadable and mixed
        expect("missing file", 2, rel, d / "nope.whl")
        (d / "bad.whl").write_bytes(b"not a zip")
        expect("not a zip", 2, rel, d / "bad.whl")
        nat = d / "nat.whl"
        _native_wheel(nat)
        expect("jvm vs native", 2, rel, nat)
        # native
        expect("native released vs itself", 0, nat, nat)
        # a builder newer than the post3 tag writes `ENGINE_SNAPSHOT = None` lines: absent and None are the same engine
        c = d / "nat-nosnap.whl"
        _native_wheel(c, lib_tail=b"glue-v2", snapshot_lines=False)
        expect("native: no snapshot lines vs None lines", 0, c, nat, ("differs as expected",))
        expect("native: None lines vs no snapshot lines", 0, nat, c, ("differs as expected",))
        c = d / "nat-c.whl"
        _native_wheel(c, lib_tail=b"glue-v2", version="26.11.1", commit="d" * 40)
        expect("native library differs only", 0, nat, c, ("differs as expected", "SOURCE_COMMIT"))
        c = d / "nat-build.whl"
        _native_wheel(c, build=B2)
        expect("native other buildNumber", 1, nat, c, ("buildNumber in the native library differs",))
        c = d / "nat-nostamp.whl"
        _native_wheel(c, stamp=False)
        expect("native stamp missing", 1, nat, c, ("expected one engine buildNumber",))
        c = d / "nat-ver.whl"
        _native_wheel(c, version="26.12.1")
        expect("native ENGINE_VERSION differs", 1, nat, c, ("ENGINE_VERSION differs",))
        # a stamp that straddles a read chunk boundary is still found
        c = d / "nat-straddle.whl"
        pad = b"\0" * ((1 << 22) - 20)
        with zipfile.ZipFile(c, "w") as z:
            z.writestr("arcadedb/_native/libarcadedb.so", pad + b"buildNumber = " + B1.encode() + b"\n")
            z.writestr("arcadedb/_build_info.py", b'ENGINE_VERSION = "26.11.1"\nENGINE_SNAPSHOT = None\nENGINE_IMAGE_DIGEST = None\n')
        t = Tree(c)
        got = t.find_stamp_stream("arcadedb/_native/libarcadedb.so", STAMP_NATIVE)
        ok = got == [B1]
        print(f"{'PASS' if ok else 'FAIL'} native stamp across a chunk boundary: {got}")
        if not ok:
            failures.append("chunk boundary")
    # the CLI exit code goes through main(); here the codes are checked at the check() level
    print(f"selftest: {'OK' if not failures else 'FAILED ' + ', '.join(failures)}")
    return 1 if failures else 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("released", nargs="?")
    ap.add_argument("candidate", nargs="?")
    ap.add_argument("--bridge", action="append", default=[], help="name of a bridge jar (default arcadedb-python-bridge.jar)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if not a.released or not a.candidate:
        ap.print_usage(sys.stderr)
        return 2
    bridge = tuple(a.bridge) or BRIDGE_DEFAULT
    rc, lines = check(Path(a.released), Path(a.candidate), bridge)
    print("\n".join(lines))
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
