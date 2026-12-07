"""make_wheels.py BASE_WHEEL OUTDIR MAIN_SRC PR_SRC BUILD_WHEEL_PY (MAIN_SRC, PR_SRC: a src/arcadedb tree each): two copies of one native wheel that differ in ONE file,
arcadedb/_native/records.py: A holds the file of main, B the file of the pull request, both through nativize_sources (the rewrite the wheel
build applies). RECORD is updated for that file. The libraries and every other file are the base wheel's, byte for byte."""

import base64
import hashlib
import importlib.util
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

base, out, main_rec, pr_rec, bw = (Path(a) for a in sys.argv[1:6])
spec = importlib.util.spec_from_file_location("build_wheel", bw)
bwm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bwm)
TARGET = "arcadedb/_native/records.py"


def nativized(src: Path) -> bytes:
    with tempfile.TemporaryDirectory() as d:
        dst = Path(d) / "arcadedb"
        shutil.copytree(src, dst)
        bwm.nativize_sources(dst)
        return (dst / "_native" / "records.py").read_bytes()


def digest(b: bytes) -> str:
    return "sha256=" + base64.urlsafe_b64encode(hashlib.sha256(b).digest()).rstrip(b"=").decode()


for arm, rec in (("A", main_rec), ("B", pr_rec)):
    data = nativized(rec)
    dst = out / arm / base.name
    dst.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(base) as zi, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zo:
        for item in zi.infolist():
            raw = zi.read(item.filename)
            if item.filename == TARGET:
                raw = data
            elif item.filename.endswith(".dist-info/RECORD"):
                lines = []
                for line in raw.decode().splitlines():
                    if line.startswith(TARGET + ","):
                        line = "%s,%s,%d" % (TARGET, digest(data), len(data))
                    lines.append(line)
                raw = ("\n".join(lines) + "\n").encode()
            zo.writestr(item, raw)
    print(arm, dst, hashlib.sha256(dst.read_bytes()).hexdigest(), "records.py sha256", hashlib.sha256(data).hexdigest())
