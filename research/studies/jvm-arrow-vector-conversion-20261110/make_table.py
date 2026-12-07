"""make_table.py: the before/after table and the attribution of the untimed profile, generated from out/*.json (nothing typed).
usage: python -I make_table.py  (writes out/table.md and prints it). REMOVE WHEN: the vector-conversion fix is merged.
Untimed attribution figures: wall seconds are per process on cores 14-15 under nice 10 with perf_counter wrappers on, so only the ratios of
before to after and the shares inside one arm are used; the timed A/B is the parent's.
"""

import glob
import json
import os
import statistics

H = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(H, "out")


def load(label, shape, mode):
    runs = []
    for path in sorted(glob.glob(os.path.join(OUT, f"{label}.{shape}.{mode}.*.json"))):
        with open(path) as f:
            runs.append(json.load(f))
    return runs


def med(runs, key):
    vals = [r[key] for r in runs if key in r]
    return statistics.median(vals) if vals else float("nan")


lines = []
P = lines.append
for shape, what in (("l3d", "l3d: Article INTEGER + 96 floats, 10 calls x 10,000 rows"), ("e2", "e2: Product INTEGER, INTEGER, 64 floats, 2 calls x 50,000 rows"), ("sc", "sc: scalars only, 10 calls x 10,000 rows (control, no vector column)")):
    b, a = load("before", shape, "wall"), load("after", shape, "wall")
    P(f"### {what}; median of {len(b)} runs before, {len(a)} after\n")
    P("| quantity | before | after | after / before |")
    P("|---|---|---|---|")
    rows = [
        ("insert_arrow wall, s", "wall_total_s", "{:.3f}"),
        ("Python side: _column_values (to_pylist), s", "values_s", "{:.3f}"),
        ("Python side: _column_to_java, s", "to_java_s", "{:.3f}"),
        ("Python conversion total, s (_column_values + _column_to_java)", None, "{:.3f}"),
        ("Java side of insert_columns (engine work), s", "java_side_s", "{:.3f}"),
        ("convert_python_to_java calls", "convert_calls", "{:.0f}"),
        ("JVM heap used at the end, no collection, MiB", "heap_used_end_mib", "{:.1f}"),
        ("JVM heap live after System.gc(), MiB", "heap_live_after_gc_mib", "{:.1f}"),
        ("JVM heap committed at the end, MiB", "heap_committed_end_mib", "{:.1f}"),
        ("RssAnon growth per loaded row, bytes", "anon_bytes_per_row", "{:.0f}"),
    ]
    for label, key, fmt in rows:
        if key is None:
            vb, va = med(b, "values_s") + med(b, "to_java_s"), med(a, "values_s") + med(a, "to_java_s")
        else:
            vb, va = med(b, key), med(a, key)
        ratio = va / vb if vb else float("nan")
        P(f"| {label} | {fmt.format(vb)} | {fmt.format(va)} | {ratio:.2f} |")
    for tag, runs in (("before", b), ("after", a)):
        if runs and "digest_expected" in runs[0]:
            ok = all(r["digest_before_close"] == r["digest_expected"] == r["digest_after_reopen"] for r in runs)
            P(f"\ndigest {tag}: count {runs[0]['digest_expected'][0]}, SQL digest before close = after reopen = generator digest in {len(runs)} of {len(runs)} runs: {ok}")
    P("")

tb, ta = load("before", "l3d", "tracemalloc"), load("after", "l3d", "tracemalloc")
if tb and ta:
    P("### Python heap peak of ONE insert_arrow batch, l3d 10,000 x 96 (tracemalloc; Python and numpy allocations only)\n")
    P("| | before | after |\n|---|---|---|")
    P(f"| peak MiB | {tb[0]['python_peak_mib']:.2f} | {ta[0]['python_peak_mib']:.2f} |")
    P(f"| flat float32 buffer MiB | {tb[0]['flat_buffer_mib']:.2f} | {ta[0]['flat_buffer_mib']:.2f} |\n")

b = load("before", "l3d", "wall")
if b:
    P("### Attribution of the before arm, l3d (shares of the insert_arrow wall, medians)\n")
    w = med(b, "wall_total_s")
    P("| step | seconds | share |\n|---|---|---|")
    for label, v in (
        ("_column_values: to_pylist of the vector column (dataframe.py)", med(b, "values_s")),
        ("_column_to_java: per-row convert_python_to_java, boxed doubles (core.py, type_conversion.py)", med(b, "to_java_s")),
        ("insert_columns, Java side: documents built and saved, WAL, commits", med(b, "java_side_s")),
        ("everything else on the Python side", w - med(b, "values_s") - med(b, "insert_columns_s")),
    ):
        P(f"| {label} | {v:.3f} | {100 * v / w:.0f} percent |")
    P("")
cp = load("before", "l3d", "cprofile")
if cp:
    P("### cProfile of the before arm, l3d, top functions by own time (a different regime from the wall rows: ranking only)\n")
    P("| function | calls | own s | cumulative s |\n|---|---|---|---|")
    for r in cp[0]["cprofile_top"][:6]:
        P(f"| {r['func']} | {r['ncalls']} | {r['tottime_s']:.3f} | {r['cumtime_s']:.3f} |")
    P("")
tg, fx = load("toggled", "l3d", "wall"), load("fixed", "l3d", "wall")
if tg and fx:
    P("### Paired in ONE tree and one script version: the matrix route off (toggled, the old to_pylist route) and on (fixed), l3d, median of %d and %d runs\n" % (len(tg), len(fx)))
    P("| quantity | matrix off | matrix on | on / off |\n|---|---|---|---|")
    for label, key, fmt in (
        ("Python conversion, s (_column_values + _column_to_java)", None, "{:.3f}"),
        ("Java heap bytes allocated by the loading thread, per row", "java_alloc_bytes_per_row", "{:.0f}"),
        ("GC collections during the loads", "gc_count", "{:.0f}"),
        ("GC time during the loads, ms", "gc_ms", "{:.0f}"),
        ("JVM heap used at the end, no collection, MiB", "heap_used_end_mib", "{:.1f}"),
        ("JVM heap committed at the end, MiB", "heap_committed_end_mib", "{:.1f}"),
        ("RssAnon growth per loaded row, bytes", "anon_bytes_per_row", "{:.0f}"),
        ("insert_arrow wall, s (untimed process, shared cores)", "wall_total_s", "{:.3f}"),
    ):
        if key is None:
            vb, va = med(tg, "values_s") + med(tg, "to_java_s"), med(fx, "values_s") + med(fx, "to_java_s")
        else:
            vb, va = med(tg, key), med(fx, key)
        P(f"| {label} | {fmt.format(vb)} | {fmt.format(va)} | {va / vb if vb else float('nan'):.2f} |")
    P("")
text = "\n".join(lines)
with open(os.path.join(OUT, "table.md"), "w") as f:
    f.write(text + "\n")
print(text)
