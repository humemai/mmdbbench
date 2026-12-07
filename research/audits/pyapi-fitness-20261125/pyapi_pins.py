"""Record the wheel sha256 of every pinned PyPI package of the baseline cells (network, PyPI JSON API only), for Linux x86-64 and CPython 3.12.
  pyapi_pins.py     writes pyapi_pins.json: {package==version: [{file, sha256, bytes, upload_time}]}  (the wheels uv can pick; sdists excluded)
The pins themselves are in pyapi_arms.py (duckdb==2.0.1, ladybug==0.22.3, jpype1==1.7.1); sqlite3 comes with Python."""
import json
import os
import re
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PINS = ["duckdb==2.0.1", "ladybug==0.22.3", "jpype1==1.7.1", "packaging==26.4"]


def main():
    out = {}
    for pin in PINS:
        name, ver = pin.split("==")
        with urllib.request.urlopen(f"https://pypi.org/pypi/{name}/{ver}/json", timeout=30) as r:
            d = json.load(r)
        files = []
        for f in d["urls"]:
            fn = f["filename"]
            if f["packagetype"] != "bdist_wheel":
                continue
            ok_py = re.search(r"cp312|py3-none|py2\.py3|abi3", fn) is not None
            ok_plat = ("manylinux" in fn and "x86_64" in fn) or fn.endswith("any.whl")
            if ok_py and ok_plat:
                files.append({"file": fn, "sha256": f["digests"]["sha256"], "bytes": f["size"], "upload_time": f["upload_time_iso_8601"]})
        out[pin] = files
        print(pin, [x["file"] for x in files])
    json.dump(out, open(os.path.join(HERE, "pyapi_pins.json"), "w"), indent=1)


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    main()
