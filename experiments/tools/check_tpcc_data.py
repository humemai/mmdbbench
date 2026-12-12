"""Regenerate the TPC-C data of the manifest entry `tpcc-small` (or `tpcc-large`, 100 warehouses) and compare it (humemai/mmdbbench#341).

Runs `experiments/table_lanes/tpcc_data.py` with the seed and warehouse count of the manifest, compares the rows, bytes and SHA-256 of every file with the
manifest, and runs the twelve consistency conditions of Clause 3.3.2 on the generated files. Needs the standard library only.

    uv run --no-project python -I experiments/tools/check_tpcc_data.py --out DIR [--id tpcc-large]
"""

import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "experiments", "table_lanes"))
import tpcc_data  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument(
        "--id",
        choices=["tpcc-small", "tpcc-large"],
        default="tpcc-small",
        help="the manifest entry: 10 warehouses or the large size, 100 warehouses",
    )
    a = ap.parse_args()
    d = [
        x
        for x in json.load(open(os.path.join(REPO, "datasets", "manifest.json"), encoding="utf-8"))["datasets"]
        if x["id"] == a.id
    ][0]
    m = re.search(r"--warehouses (\d+) --seed (\S+) --out", d["files"][0]["command"])
    warehouses, seed = int(m.group(1)), m.group(2)
    got = tpcc_data.generate(warehouses, seed, a.out)
    bad = []
    for f in d["files"]:
        g = got["files"][f["path"].split("/")[-1]]
        for k in ("rows", "bytes", "sha256"):
            if g[k] != f[k]:
                bad.append(f"{f['path']}: {k} {g[k]} is not the pinned {f[k]}")
    cond = tpcc_data.check(warehouses, a.out)
    bad += ["condition " + c for c in cond[:50]]
    for b in bad:
        print("FAIL " + b)
        if os.environ.get("GITHUB_ACTIONS"):
            print("::error::" + b)
    print(
        f"c_load {got['c_load']}; "
        + ("OK: files equal the manifest and the twelve conditions hold" if not bad else f"FAIL: {len(bad)}")
    )
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
