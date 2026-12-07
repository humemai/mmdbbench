#!/usr/bin/env python3
"""fill.py: write the pins from PyPI's own metadata, never by hand.
  fill.py pypi VERSION ENGINE_BUILD   url and sha256 of the linux x86_64 wheels of `arcadedb` and `arcadedb-jvm` VERSION into config.env, then SHA256SUMS.
                                      ENGINE_BUILD is the start of the release commit of the engine (am.py checks it against SQL version()).
  fill.py sums                        rewrite SHA256SUMS"""
import hashlib
import json
import re
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
SUMMED = ("config.env", "run_ab.sh", "study.py", "report.py", "am.py", "fill.py", "preflight.sh", "data.sha256", "base768.sha256")
PACKAGES = {"NATIVE": "arcadedb", "JVM": "arcadedb-jvm"}


def sums():
    text = "".join(f"{hashlib.sha256((HERE / n).read_bytes()).hexdigest()}  {n}\n" for n in SUMMED)
    (HERE / "SHA256SUMS").write_text(text)
    print("SHA256SUMS", len(SUMMED), "files, kit", hashlib.sha256(text.encode()).hexdigest())


def pypi(version, engine):
    assert re.fullmatch(r"[0-9a-f]{10,40}", engine), "ENGINE_BUILD: 10 to 40 hex characters of the release commit"
    values = {"AM_VERSION": version, "AM_ENGINE_BUILD": engine}
    for kind, package in PACKAGES.items():
        request = urllib.request.Request(f"https://pypi.org/pypi/{package}/{version}/json", headers={"User-Agent": "study-kit-fill"})
        with urllib.request.urlopen(request, timeout=60) as r:
            files = json.load(r)["urls"]
        match = [x for x in files if re.search(r"-manylinux[0-9_]*_x86_64\.whl$", x["filename"])]
        assert len(match) == 1, f"{package} {version}: not exactly one linux x86_64 wheel: {[x['filename'] for x in files]}"
        values[f"AM_{kind}_WHEEL_URL"] = match[0]["url"]
        values[f"AM_{kind}_WHEEL_SHA256"] = match[0]["digests"]["sha256"]
    path = HERE / "config.env"
    text = path.read_text()
    for name, value in values.items():
        anchor = f"\n{name}=PENDING\n"
        assert text.count(anchor) == 1, f"{name} is filled already: a changed pin is a new kit"
        text = text.replace(anchor, f"\n{name}={value}\n")
        print(f"{name}={value}")
    path.write_text(text)
    sums()


if sys.argv[1:2] == ["pypi"] and len(sys.argv) == 4:
    pypi(sys.argv[2], sys.argv[3])
elif sys.argv[1:] == ["sums"]:
    sums()
else:
    raise SystemExit(__doc__)
