#!/usr/bin/env python3
"""Dry-run helper on a COPY of the kit. `refill.py open KIT` sets the four engine pins to OPEN and re-sums; `refill.py fill KIT SCRATCH` builds a
made-up wheel (zip files with no code in them) and fills the pins from it with fill.py."""
import io
import re
import subprocess
import sys
import zipfile
from pathlib import Path

mode, kit = sys.argv[1], Path(sys.argv[2]).resolve()
sys.path.insert(0, str(kit))
import fill  # noqa: E402  (the kit copy's own file)

if mode == "open":
    text = (kit / "config.env").read_text()
    (kit / "config.env").write_text(re.sub(r"^(VC_WHEEL_URL|VC_WHEEL_SHA256|VC_ENGINE_JAR_SHA256|VC_ENGINE_BUILD)=.*$", r"\1=OPEN", text, flags=re.M))
    fill.write_sums()
else:
    wheel = Path(sys.argv[3]).resolve() / "standin-1-py3-none-any.whl"
    jar = io.BytesIO()
    with zipfile.ZipFile(jar, "w") as j:
        j.writestr("com/arcadedb/arcadedb.properties", "version=standin\nbuildNumber=0123456789abcdef/standin\n")
    with zipfile.ZipFile(wheel, "w") as w:
        w.writestr(f"pkg/lib/arcadedb-engine-{fill.version_of()}.jar", jar.getvalue())
        w.writestr("pkg/lib/other-1.0.jar", b"")
    subprocess.run([sys.executable, "-I", "-B", str(kit / "fill.py"), "wheel", str(wheel), wheel.as_uri()], check=True)
