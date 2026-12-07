#!/usr/bin/env python3
"""report.py: tables for the laptop probe from out/*.json and out/*.gc.log (untimed: directions only). Prints markdown; every number is read from those files."""
import glob, json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import gc_summary
runs = {}
for j in sorted(glob.glob(H + "/out/*.json")):
    r = json.load(open(j)); tag = r["tag"]; g = j[:-5] + ".gc.log"
    r["gc"] = gc_summary.summarize(g, r["phases"]) if os.path.exists(g) else None; runs[tag] = r
order = [t for t in ("jvm-t1", "native-t1", "jvm-t4", "native-t4", "jvm-t8", "native-t8", "native-t8-xmn2g", "native-t8-adaptive") if t in runs] + [t for t in runs if t not in ("jvm-t1", "native-t1", "jvm-t4", "native-t4", "jvm-t8", "native-t8", "native-t8-xmn2g", "native-t8-adaptive")]
PH = ("docs", "graph", "reads", "vec_load", "vec_build", "vec_search")
print("## Wall seconds per phase (rate per second in brackets)\n")
print("| run | ok | " + " | ".join(PH) + " | total s | peak RSS MB |"); print("|---|---|" + "---|" * (len(PH) + 2))
for t in order:
    r = runs[t]; p = r["phases"]; tot = sum(p[k]["wall_s"] for k in PH if k in p)
    print(f"| {t} | {'yes' if r['ok'] else 'NO ' + str(r['errors'])[:80]} | " + " | ".join(f"{p[k]['wall_s']:.1f} ({p[k]['rate_per_s']:.0f})" if k in p else "-" for k in PH) + f" | {tot:.0f} | {r['peak_rss_mb']:.0f} |")
print("\n## GC pauses, whole run (stop-the-world only)\n")
print("| run | pauses | total s | share of run wall | p50 ms | p99 ms | max ms | full GCs | max full ms |"); print("|---|---|---|---|---|---|---|---|---|")
for t in order:
    r = runs[t]; g = r["gc"]
    if not g: print(f"| {t} | no gc log |"); continue
    a = g["all"]; tot = sum(r["phases"][k]["wall_s"] for k in PH if k in r["phases"])
    print(f"| {t} | {a['n']} | {a['total_s']} | {100 * a['total_s'] / tot:.1f}% | {a['p50_ms']} | {a['p99_ms']} | {a['max_ms']} | {a['full_n']} | {a['full_max_ms']} |")
print("\n## Max pause ms per phase (count in brackets)\n")
print("| run | " + " | ".join(PH) + " |"); print("|---|" + "---|" * len(PH))
for t in order:
    g = runs[t]["gc"]
    if g: print(f"| {t} | " + " | ".join(f"{g[k]['max_ms']} ({g[k]['n']})" if k in g else "-" for k in PH) + " |")
print("\n## native / JVM, same thread count (phase wall seconds; above 1 = native slower)\n")
print("| threads | " + " | ".join(PH) + " | peak RSS |"); print("|---|" + "---|" * (len(PH) + 1))
for T in (1, 4, 8):
    a, b = runs.get(f"jvm-t{T}"), runs.get(f"native-t{T}")
    if a and b: print(f"| {T} | " + " | ".join(f"{b['phases'][k]['wall_s'] / a['phases'][k]['wall_s']:.2f}" for k in PH) + f" | {b['peak_rss_mb'] / a['peak_rss_mb']:.2f} |")
print("\n## Thread scaling (rate at T / rate at 1)\n")
print("| backend | phase | T=1 | T=4 | T=8 |"); print("|---|---|---|---|---|")
for be in ("jvm", "native"):
    for k in ("docs", "reads", "vec_load", "vec_search"):
        base = runs.get(f"{be}-t1")
        if not base: continue
        print(f"| {be} | {k} | 1.00 | " + " | ".join(f"{runs[f'{be}-t{T}']['phases'][k]['rate_per_s'] / base['phases'][k]['rate_per_s']:.2f}" if f"{be}-t{T}" in runs else "-" for T in (4, 8)) + " |")
print("\n## Native minus JVM per phase, split into excess GC pause time and the rest (seconds)\n")
print("Excess GC = native pause seconds inside the phase minus JVM pause seconds inside the same phase; rest = (native wall - JVM wall) - excess GC. Pauses are attributed to phases by time, so a pause at a boundary can land in the neighbour (within about 0.5 s).\n")
for T in (1, 4, 8):
    a, b = runs.get(f"jvm-t{T}"), runs.get(f"native-t{T}")
    if not (a and b and a["gc"] and b["gc"]): continue
    print(f"T={T}\n"); print("| phase | JVM wall | native wall | gap | native GC | JVM GC | excess GC | rest (code speed etc.) | excess GC share of gap |"); print("|---|---|---|---|---|---|---|---|---|")
    tg = tx = 0.0
    for k in PH:
        gap = b["phases"][k]["wall_s"] - a["phases"][k]["wall_s"]; gn = b["gc"][k]["total_s"]; ga = a["gc"][k]["total_s"]; ex = gn - ga
        tg += gap; tx += ex
        print(f"| {k} | {a['phases'][k]['wall_s']:.1f} | {b['phases'][k]['wall_s']:.1f} | {gap:.1f} | {gn:.1f} | {ga:.1f} | {ex:.1f} | {gap - ex:.1f} | {100 * ex / gap:.0f}% |" if gap > 0.5 else f"| {k} | {a['phases'][k]['wall_s']:.1f} | {b['phases'][k]['wall_s']:.1f} | {gap:.1f} | {gn:.1f} | {ga:.1f} | {ex:.1f} | {gap - ex:.1f} | n/a (gap under 0.5 s) |")
    print(f"| all phases | | | {tg:.1f} | | | {tx:.1f} | {tg - tx:.1f} | {100 * tx / tg:.0f}% |\n")
