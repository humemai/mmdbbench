"""make_result.py OUTDIR: the result comment of the import profile, every figure read from OUTDIR/report.json, raw/ and analysis.txt."""
import json
import re
import statistics
import sys
from pathlib import Path

o = Path(sys.argv[1])
rep = json.loads((o / "report.json").read_text())
text = (o / "analysis.txt").read_text()
kit = (o / "kit.sha256").read_text().strip()
assert not rep["problems"], rep["problems"]
assert rep["jvm_gate_met"]
g = rep["growth"]
digests = sorted((o / "raw").glob("*.r1.digest.json"))
assert len(digests) == 8 and all(json.loads(p.read_text())["same"] for p in digests)
assert not (o / "FAILED.txt").exists()


def section(start, end):
    return text[text.index(start):text.index(end)]


def table_rows(block):
    out = {}
    for line in block.splitlines():
        if line.startswith("| ") and not line.startswith("| bucket"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            out[cells[0]] = cells[1:]
    return out


inc = table_rows(section("## Where the increase per record goes", "Buckets that explain"))
edge = table_rows(section("## Edge phase", "## The frames that decided"))
vertex = table_rows(section("## Vertex phase", "## Edge phase"))
MAP = "old id to new id map"
assert "Buckets that explain the growth (share at least 50% in every round): " + MAP + "." in text
mapname = "importer's map from old to new record ID"
arms = [("native wheel, default", "nA"), ("native wheel, `-Xms1g`", "nB"), ("JVM wheel", "jP"), ("JVM wheel, recording on", "jF")]


def two(arm, key, fmt):
    return ", ".join(format(g[f"{arm}.r{r}"][key], fmt) for r in (1, 2))


m1s, m1b, m1i, m1p, m2s, m2b, m2i, m2p = inc[MAP]
c = inc["collectors (not sampled)"]
w = inc["wall"]


def others(r):
    i = 0 if r == 1 else 4
    d = float(w[i + 2]) - float(inc[MAP][i + 2]) - float(c[i + 2])
    return f"{d:+.2f}", f"{100 * d / float(w[i + 2]):.0f}%"


o1, o2 = others(1), others(2)
nongc = []
for arm in ("nA", "nB"):
    vals = []
    for r in (1, 2):
        x = g[f"{arm}.r{r}"]
        vals.append((x["wall_big"] - x["gc_big"]) - (x["wall_small"] - x["gc_small"]))
    nongc.append(statistics.mean(vals))
jvm_inc = [g[f"{a}.r{r}"]["wall_big"] - g[f"{a}.r{r}"]["wall_small"] for a in ("jP", "jF") for r in (1, 2)]
over = re.search(r"^JFR on over JFR off, import time: (.*)\.$", text, re.M).group(1)
over_vals = [float(x) for x in re.findall(r"round \d: (\d\.\d+)", over)]

L = []
L.append("The import takes longer per record on a larger database mainly because the " + mapname + " gets slower: in 26.11.1 it has a fixed 1,000 hash slots, "
         "so every lookup walks a longer chain as the vertex count grows. This is already fixed upstream (ArcadeData/arcadedb#12048, fixed by ArcadeData/arcadedb#12059, "
         "merged 2026-11-23): it is on `main` and not in 26.11.1. I measured this on the JVM wheel; for the native wheel it is my inference. No action is needed.")
L.append("")
L.append("**Import time per record**, µs (a record is a vertex or an edge; rounds 1 and 2):")
L.append("")
L.append("| import | 100,000 vertices | 400,000 vertices | ratio |")
L.append("| --- | ---: | ---: | ---: |")
for label, a in arms:
    L.append(f"| {label} | {two(a, 'wall_small', '.1f')} | {two(a, 'wall_big', '.1f')} | {two(a, 'ratio', '.3f')} |")
L.append("")
L.append("**Where the increase goes** (JVM wheel with a Java Flight Recorder recording, µs per record; a share above 100% means the rest got cheaper):")
L.append("")
L.append("| part | 100,000, round 1 and 2 | 400,000, round 1 and 2 | increase | share of the increase |")
L.append("| --- | ---: | ---: | ---: | ---: |")
L.append(f"| {mapname} (`CompressedRID2RIDIndex`) | {m1s}, {m2s} | {m1b}, {m2b} | {m1i}, {m2i} | {m1p}, {m2p} |")
L.append(f"| garbage collector pauses | {c[0]}, {c[4]} | {c[1]}, {c[5]} | {c[2]}, {c[6]} | {c[3]}, {c[7]} |")
L.append(f"| everything else together | | | {o1[0]}, {o2[0]} | {o1[1]}, {o2[1]} |")
L.append(f"| whole import | {w[0]}, {w[4]} | {w[1]}, {w[5]} | {w[2]}, {w[6]} | {w[3]}, {w[7]} |")
L.append("")
L.append(f"Per edge, that map costs {edge[MAP][0]} µs at 100,000 vertices and {edge[MAP][1]} µs at 400,000 (two lookups per edge). "
         "The 26.11.1 importer creates it with `new CompressedRID2RIDIndex(database, 1000, 1000)`, so with this data a chain holds about the vertex count divided by 1,000 entries; "
         "the upstream change makes the table double as it fills.")
L.append("")
L.append(f"**What this does not show.** I could not sample the native import, so for it the cause rests on the shared engine code. Outside the collector pauses its time per record "
         f"grew by {nongc[0]:.1f} µs by default and {nongc[1]:.1f} µs with `-Xms1g`, more than the whole JVM increase ({min(jvm_inc):.1f} to {max(jvm_inc):.1f} µs), "
         f"so I cannot say how much of the native growth the map explains. By default the collector is also a large part of the native increase "
         f"({100 * min(g[f'nA.r{r}']['gc_share_of_increase'] for r in (1, 2)):.0f}% to {100 * max(g[f'nA.r{r}']['gc_share_of_increase'] for r in (1, 2)):.0f}%), "
         f"and with `-Xms1g` a small one ({100 * min(g[f'nB.r{r}']['gc_share_of_increase'] for r in (1, 2)):.0f}% to {100 * max(g[f'nB.r{r}']['gc_share_of_increase'] for r in (1, 2)):.0f}%). "
         "My next step is to run both sizes again on the 26.12.1 wheels, which should show whether the growth is gone.")
L.append("")
L.append("<details>")
L.append("<summary>Method, rules, and the per-phase table</summary>")
L.append("")
L.append("Rules as posted before the run (comment above). `arcadedb==26.11.1.post4` and `arcadedb-jvm==26.11.1.post4` (the wheel's jars on Temurin 25.0.5, `-Xmx3g`), the graph shape with 5 edges per vertex, "
         "one export file per size, 2 rounds, a fresh process per cell, two E cores of my laptop (Core Ultra X9 388H) with my editor, browser, and agent sessions held on other cores. Figures are relative only.")
L.append("")
L.append(f"All 8 imported databases of round 1 equal the generator (counts and every property of every record), no cell failed, and every JVM ratio is above the 1.15 gate. "
         f"The recording changed the import time by a factor of {min(over_vals):.3f} to {max(over_vals):.3f}. The pre-registered rule (a part holds at least half of the increase in both rounds) is met by the map only. "
         f"Kit checksum: `{kit}`.")
L.append("")
L.append("Sampled time of the calling thread, µs per vertex in the vertex phase and per edge in the edge phase, mean of the 2 rounds, rows that are at least 1 µs at either size:")
L.append("")
L.append("| part | vertex phase 100,000 | 400,000 | edge phase 100,000 | 400,000 |")
L.append("| --- | ---: | ---: | ---: | ---: |")
for name in sorted(vertex, key=lambda n: -max(float(vertex[n][1]), float(edge[n][1]))):
    v, e = vertex[name], edge[name]
    if max(float(v[0]), float(v[1]), float(e[0]), float(e[1])) >= 1.0:
        L.append(f"| {name} | {v[0]} | {v[1]} | {e[0]} | {e[1]} |")
L.append("")
L.append("</details>")
print("\n".join(L))
