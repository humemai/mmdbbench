#!/usr/bin/env python3
"""Pin filler of the kit. Standard library only; it reads zip files and loads no engine.
  fill.py pypi                       after the release: download the arcadedb-jvm wheel of VC_ENGINE_VERSION, check it against PyPI's sha256,
                                     write the four pins into config.env, rewrite SHA256SUMS
  fill.py wheel FILE URL             the same from a local wheel (the dry run)
  fill.py extract WHEEL DEST VERSION write every jar of the wheel's engine directory into DEST (used by stages.sh)"""
import hashlib
import io
import json
import re
import sys
import urllib.request
import zipfile
from pathlib import Path

KIT = Path(__file__).resolve().parent


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def version_of() -> str:
    return re.search(r"^VC_ENGINE_VERSION=(\S+)$", (KIT / "config.env").read_text(), re.M).group(1)


def engine_members(z: zipfile.ZipFile, version: str) -> tuple[str, list[str]]:
    name = f"arcadedb-engine-{version}.jar"
    found = [n for n in z.namelist() if n.rsplit("/", 1)[-1] == name]
    if len(found) != 1:
        raise SystemExit(f"the wheel holds {len(found)} files named {name}")
    folder = found[0][: -len(name)]
    return found[0], [n for n in z.namelist() if n.startswith(folder) and n.endswith(".jar") and "/" not in n[len(folder):]]


def build_number(jar: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(jar)) as j:
        text = j.read("com/arcadedb/arcadedb.properties").decode()
    m = re.search(r"^buildNumber\s*=\s*([^\s/]+)", text, re.M)
    if not m or not re.fullmatch(r"[0-9A-Za-z._-]+", m.group(1)):
        raise SystemExit("no usable buildNumber in com/arcadedb/arcadedb.properties")
    return m.group(1)


def write_sums() -> None:
    files = sorted(("./" + p.relative_to(KIT).as_posix() for p in KIT.rglob("*")
                    if p.is_file() and p.name != "SHA256SUMS" and "__pycache__" not in p.parts), key=str.encode)
    (KIT / "SHA256SUMS").write_text("".join(f"{sha256((KIT / f[2:]).read_bytes())}  {f}\n" for f in files))


def fill(wheel: Path, url: str) -> None:
    with zipfile.ZipFile(wheel) as z:
        jar = z.read(engine_members(z, version_of())[0])
    pins = {"VC_WHEEL_URL": url, "VC_WHEEL_SHA256": sha256(wheel.read_bytes()), "VC_ENGINE_JAR_SHA256": sha256(jar), "VC_ENGINE_BUILD": build_number(jar)}
    text = (KIT / "config.env").read_text()
    for key, value in pins.items():
        text, n = re.subn(rf"^{key}=.*$", f"{key}={value}", text, flags=re.M)
        if n != 1:
            raise SystemExit(f"config.env has {n} lines for {key}")
        print(f"{key}={value}")
    (KIT / "config.env").write_text(text)
    write_sums()
    print(f"SHA256SUMS rewritten: {sha256((KIT / 'SHA256SUMS').read_bytes())}")


def from_pypi() -> None:
    version = version_of()
    with urllib.request.urlopen(f"https://pypi.org/pypi/arcadedb-jvm/{version}/json", timeout=60) as r:
        wheels = [u for u in json.load(r)["urls"] if u["filename"].endswith(".whl")]
    if len(wheels) > 1:
        wheels = [u for u in wheels if u["filename"].endswith("-any.whl") or ("x86_64" in u["filename"] and "linux" in u["filename"] and "musl" not in u["filename"])]
    if len(wheels) != 1:
        raise SystemExit(f"cannot pick one wheel: {[u['filename'] for u in wheels]}")
    dest = Path.home() / "build-scratch" / "vcc-2612-pins"
    dest.mkdir(parents=True, exist_ok=True)
    wheel = dest / wheels[0]["filename"]
    if not wheel.is_file():
        urllib.request.urlretrieve(wheels[0]["url"], wheel)
    if sha256(wheel.read_bytes()) != wheels[0]["digests"]["sha256"]:
        raise SystemExit(f"{wheel} differs from the sha256 that PyPI gives")
    fill(wheel, wheels[0]["url"])


def extract(wheel: Path, dest: Path, version: str) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(wheel) as z:
        for member in engine_members(z, version)[1]:
            (dest / member.rsplit("/", 1)[-1]).write_bytes(z.read(member))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["pypi"]:
        from_pypi()
    elif len(a) == 3 and a[0] == "wheel":
        fill(Path(a[1]), a[2])
    elif len(a) == 4 and a[0] == "extract":
        extract(Path(a[1]), Path(a[2]), a[3])
    else:
        sys.exit(__doc__)
