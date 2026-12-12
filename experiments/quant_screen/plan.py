#!/usr/bin/env python3
"""plan.py full|smoke [--json-matrix]: the cells of the quantization screen (humemai/mmdbbench#106), one place for the workflow matrix and the completeness check of report.py.

full   2 datasets x (java layer 10 arms, py-jvm 5 arms, py-native 3 arms) = 36 cells at 100,000 vectors, 1,000 queries; PQ at dim/8 and dim/4 subspaces.
       py-native has no PQ arm: on the GitHub runner one PQ cell of the native wheel took about 34 to 40 minutes at 128 dimensions (the graph build alone about 15 minutes,
       PQ32 hit the 40 minute limit), so at 768 dimensions it cannot fit; the PQ screen of the Python layer is the py-jvm wheel.
smoke  sift128 only, 10,000 vectors, 200 queries, eleven cells and a short grid: the pull-request check that the kit still runs end to end (not a result).
Prints the plan as JSON: {"mode", "n", "nq", "efs", "datasets": [...], "cells": [{"name", "layer", "dataset", "arm"}]}. With --json-cells prints only the list of cells, for
`fromJSON` in a workflow matrix (the workflow crosses it with the two replicas of the A/A arm: one job per cell and replica)."""

import argparse
import json
import sys

DIMS = {"sift128": 128, "dbpedia768": 768}
LAYERS = ("java", "py-jvm", "py-native")


def arms(dataset, layer):
    d = DIMS[dataset]
    pq = [d // 8, d // 4]
    sql = ["NONE", "INT8", "BINARY"] + [f"PQ{s}" for s in pq]
    if layer == "py-native":
        return sql[:3]
    if layer == "java":
        return sql + ["jv-FP32"] + [f"jv-PQ{s}" for s in pq] + ["jv-BQ", f"jv-NVQ{pq[1]}"]
    return sql


def smoke_arms(layer):
    return {
        "java": ["NONE", "PQ16", "BINARY", "jv-FP32", "jv-NVQ16", "jv-BQ"],
        "py-jvm": ["NONE", "PQ16"],
        "py-native": ["NONE", "INT8", "BINARY"],
    }[layer]


def plan(mode):
    if mode == "full":
        cells = [(ly, ds, a) for ds in DIMS for ly in LAYERS for a in arms(ds, ly)]
        out = dict(mode="full", n=100000, nq=1000, efs="0,20,50,100,200,400", datasets=list(DIMS))
    elif mode == "smoke":
        cells = [(ly, "sift128", a) for ly in LAYERS for a in smoke_arms(ly)]
        out = dict(mode="smoke", n=10000, nq=200, efs="0,20,100", datasets=["sift128"])
    else:
        raise SystemExit("mode: full|smoke")
    out["cells"] = [dict(name=f"{ly}.{ds}.{a}", layer=ly, dataset=ds, arm=a) for ly, ds, a in cells]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["full", "smoke"])
    ap.add_argument("--json-cells", action="store_true")
    a = ap.parse_args()
    p = plan(a.mode)
    print(json.dumps(p["cells"] if a.json_cells else p, indent=None if a.json_cells else 1))


if __name__ == "__main__":
    sys.exit(main())
