"""wheel_vs_src.py WHEEL SRC_DIR: the arcadedb-jvm wheel carries no _build_info, so the bindings commit is proved by content.
Every arcadedb/**/*.py of the wheel must be byte-identical to SRC_DIR/src/arcadedb/**/*.py (SRC_DIR = a git archive of the commit),
except arcadedb/_version.py (written at build time). The two sets of .py files must be equal. Exit 1 on any difference."""
import sys
import zipfile
from pathlib import Path

wheel, src = sys.argv[1], Path(sys.argv[2]) / "src" / "arcadedb"
GENERATED = {"arcadedb/_version.py"}
with zipfile.ZipFile(wheel) as zf:
    inwheel = {n: zf.read(n) for n in zf.namelist() if n.startswith("arcadedb/") and n.endswith(".py") and n not in GENERATED}
insrc = {"arcadedb/" + p.relative_to(src).as_posix(): p.read_bytes() for p in src.rglob("*.py") if "__pycache__" not in p.parts}
insrc = {k: v for k, v in insrc.items() if k not in GENERATED}
bad = []
for n in sorted(set(inwheel) | set(insrc)):
    if n not in inwheel:
        bad.append(f"only in source: {n}")
    elif n not in insrc:
        bad.append(f"only in wheel: {n}")
    elif inwheel[n] != insrc[n]:
        bad.append(f"differs: {n}")
if bad or not inwheel:
    print("WHEEL-VS-SOURCE FAILED", *bad[:20], sep="\n  ")
    sys.exit(1)
print(f"WHEEL-VS-SOURCE ok: {len(inwheel)} python files byte-identical to {src}")
