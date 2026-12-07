#!/usr/bin/env python3
"""docs_numbers.py: the vector figures quoted in the bindings docs (which-package.adoc, how-to/vectors.adoc) for ArcadeData/arcadedb-python#153,
generated from ab/ab-score.md only (2026-10-31). Prints one `KEY: value` line per phrase. Medians of per-round ratios; ranges are over the three
units (128, 768, 1536 dimensions, 100k vectors). Exit 1 when the score does not end `ok` or a row is missing."""
import re, sys, os

H = os.path.dirname(os.path.abspath(__file__))
s = open(os.path.join(H, "ab", "ab-score.md")).read()
if s.rstrip().splitlines()[-1].strip() != "ok":
    sys.exit("docs_numbers: ab-score.md does not end ok")
ROW = re.compile(r"^\| (vec128|vec768|vec1536) \| (\w+) \|[^|]*\| \d+ \| ([\d.]+) \| \[")


def table(header):
    i = s.index(header); j = s.index("\n## ", i + 1)
    return {(m.group(1), m.group(2)): float(m.group(3)) for m in (ROW.match(l) for l in s[i:j].splitlines()) if m}


hb = table("## native-hwy against the JVM wheel")
ha = table("## native-hwy against native (default scalar provider)")
U = ("vec128", "vec768", "vec1536")
need = [(t, u, f) for t, figs in ((hb, ("build_s", "fn_def_p50_ms", "sql_def_p50_ms", "peak_rss_mib")), (ha, ("build_s", "fn_def_p50_ms", "sql_def_p50_ms"))) for u in U for f in figs]
for t, u, f in need:
    if (u, f) not in t:
        sys.exit(f"docs_numbers: no row {u} {f}")
rng = lambda vals, fmt: f"{fmt(min(vals))} to {fmt(max(vals))}"
x2 = lambda v: f"{v:.2f}"
print("JVM_BUILD:", rng([hb[(u, "build_s")] for u in U], x2))
print("JVM_QUERY:", rng([hb[(u, f)] for u in U for f in ("fn_def_p50_ms", "sql_def_p50_ms")], x2))
print("JVM_RSS:", rng([hb[(u, "peak_rss_mib")] for u in U], x2))
big = ("vec768", "vec1536")
print("HWY_BUILD_X:", rng([1 / ha[(u, "build_s")] for u in big], lambda v: f"{v:.1f}"))
print("HWY_QUERY_PCT:", rng([(1 - ha[(u, f)]) * 100 for u in big for f in ("fn_def_p50_ms", "sql_def_p50_ms")], lambda v: f"{v:.0f}"))
print("HWY_128_QUERY_PCT:", rng([(ha[("vec128", f)] - 1) * 100 for f in ("fn_def_p50_ms", "sql_def_p50_ms")], lambda v: f"{v:.0f}"))
print("HWY_128_BUILD:", x2(ha[("vec128", "build_s")]))
