#!/usr/bin/env python3
"""findings.py OUTDIR (2026-11-04): the within-wheel ratios the README's decision rules read, from the four probe logs of one run.
Every figure is read from the logs (RESULT / BYTES / PATH lines), never typed. Untimed orientation numbers (one pass, no ab.py);
the two wheels carry different engines (native 26.10.2, JVM 26.11.1-SNAPSHOT), so cross-wheel ratios are labelled as such."""
import os
import re
import sys


def lines(path, kind):
    return re.findall(r"(" + kind + r" .*)", open(path).read())   # not anchored: engine log lines end without a newline


def kv(line):
    return dict(re.findall(r"(\w+)=([^\s;]+)", line))


def results(path, kind):
    out = {}
    for ln in lines(path, "RESULT " + kind):
        d = kv(ln)
        out[(d["shape"], d.get("variant", ""))] = d
    return out


def main():
    o = sys.argv[1]
    nv, jv = results(os.path.join(o, "native-vertices.log"), "vertices"), results(os.path.join(o, "jvm-vertices.log"), "vertices")
    nb = {kv(ln)["shape"]: kv(ln) for ln in lines(os.path.join(o, "native-vertices.log"), "BYTES")}
    print("## create_vertices (load us per vertex, untimed)")
    print("| shape | native ndarray | native columns_2d ref | native ndarray / ref | native F-text / matrix bytes | JVM harness (JArray) | JVM ndarray | JVM harness / ndarray | native ndarray / JVM ndarray (different engines) |")
    print("|---|---|---|---|---|---|---|---|---|")
    for shape in ("l3d_sift", "l3d_deep", "e2_64"):
        a = float(nv[(shape, "ndarray")]["load_us_per_vertex"]); r = float(nv[(shape, "columns_2d")]["load_us_per_vertex"])
        h = float(jv[(shape, "harness")]["load_us_per_vertex"]); n = float(jv[(shape, "ndarray")]["load_us_per_vertex"])
        print(f"| {shape} | {a:.2f} | {r:.2f} | {a / r:.2f}x | {nb[shape]['text_over_matrix']} | {h:.2f} | {n:.2f} | {h / n:.2f}x | {a / n:.2f}x |")
    ns, js = results(os.path.join(o, "native-sparse.log"), "insert_many"), results(os.path.join(o, "jvm-sparse.log"), "insert_many")
    npath = {kv(ln)["shape"]: ln for ln in lines(os.path.join(o, "native-sparse.log"), "PATH insert_many")}
    print()
    print("## insert_many sparse (net us per row = wall minus the generator, untimed)")
    print("| shape | native net | JVM net | native / JVM (different engines) | native text chars | native path |")
    print("|---|---|---|---|---|---|")
    for shape in ("sparse30", "sparse30_noidx", "sparse_ragged", "l4_point"):
        a = float(ns[(shape, "")]["net_us_per_row"]); b = float(js[(shape, "")]["net_us_per_row"])
        p = npath.get(shape, "")
        chars = re.search(r"text_chars=(\d+)", p); m = re.search(r"chunks=\d+ ([^:]+):", p); path = m.group(1) if m else "-"
        print(f"| {shape} | {a:.2f} | {b:.2f} | {a / b:.2f}x | {chars.group(1) if chars else '-'} | {path.strip()} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
