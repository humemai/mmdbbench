#!/usr/bin/env python3
"""fill_pins.py VERSION: write the six wheel pins of a simple study kit (bulk-update-delete, footprint-ladder) from PyPI's own JSON, never by hand.

Reads https://pypi.org/pypi/{arcadedb,arcadedb-jvm}/VERSION/json, takes the one linux x86_64 (manylinux) wheel of each, writes NATIVE_WHEEL, NATIVE_SHA, NATIVE_URL,
JVM_WHEEL, JVM_SHA, JVM_URL into config.env (only where the value is PENDING or already the same: a changed pin is a new kit), then rewrites SHA256SUMS over the
kit's scripts. Standard library only. Run: uv run --no-project --python 3.12 python -I fill_pins.py 26.12.1
"""
import hashlib
import json
import os
import re
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PACKAGES = {"NATIVE": "arcadedb", "JVM": "arcadedb-jvm"}
SUMS = {
    "bulk_ab.py": ("bulk_ab.py", "bulk_gen.py", "tpl_build.py", "config.env", "fetch_wheels.sh", "run_one.sh", "run_ab.sh", "score.py"),
    "ladder.py": ("config.env", "ladder.py", "run_ab.sh", "score.py"),
}


def main():
    version = sys.argv[1]
    assert re.fullmatch(r"\d+\.\d+\.\d+(\.post\d+)?", version), "VERSION must be a final or post release, like 26.12.1"
    values = {}
    for kind, package in PACKAGES.items():
        request = urllib.request.Request(f"https://pypi.org/pypi/{package}/{version}/json", headers={"User-Agent": "study-kit-fill"})
        with urllib.request.urlopen(request, timeout=60) as r:
            files = json.load(r)["urls"]
        match = [x for x in files if re.search(r"-manylinux[0-9_]*_x86_64\.whl$", x["filename"])]
        assert len(match) == 1, f"{package} {version}: not exactly one linux x86_64 wheel: {[x['filename'] for x in files]}"
        values[f"{kind}_WHEEL"], values[f"{kind}_SHA"], values[f"{kind}_URL"] = match[0]["filename"], match[0]["digests"]["sha256"], match[0]["url"]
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
    names = next(v for k, v in SUMS.items() if os.path.exists(os.path.join(HERE, k)))
    lines = []
    for n in names:
        with open(os.path.join(HERE, n), "rb") as f:
            lines.append(f"{hashlib.sha256(f.read()).hexdigest()}  {n}\n")
    with open(os.path.join(HERE, "SHA256SUMS.new"), "w") as f:
        f.write("".join(lines))
    os.replace(os.path.join(HERE, "SHA256SUMS.new"), os.path.join(HERE, "SHA256SUMS"))
    for name, value in values.items():
        print(f"{name}={value}")
    print("SHA256SUMS", len(names), "files, kit", hashlib.sha256(open(os.path.join(HERE, "SHA256SUMS"), "rb").read()).hexdigest())


main()
