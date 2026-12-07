"""Peak memory per cell from the solo rows (rows.jsonl): max over valid data runs of client maxrss + server container peak (MiB).
Usage: python3 peak_memory.py ROWS.jsonl OUT.tsv   (prints the cells with no figure and the summary; reads only, writes OUT)"""
import collections
import json
import sys

rows = [json.loads(line) for line in open(sys.argv[1]) if line.strip()]
cells = collections.defaultdict(lambda: {"n": 0, "peak": []})
for r in rows:
    if r.get("role") != "data" or r.get("valid") is False:
        continue
    cell = "/".join(str(r.get(k)) for k in ("backend", "lane", "scale", "workload", "form"))
    c = cells[cell]
    c["n"] += 1
    rss, srv = r.get("maxrss_mib"), r.get("server_mem_peak_mib")
    if rss is not None or srv is not None:
        c["peak"].append((rss or 0) + (srv or 0))
with open(sys.argv[2], "w") as out:
    out.write("cell\tdata_runs\truns_with_memory\tpeak_mib\n")
    for cell in sorted(cells):
        c = cells[cell]
        out.write(f"{cell}\t{c['n']}\t{len(c['peak'])}\t{max(c['peak']) if c['peak'] else ''}\n")
missing = [cell for cell, c in sorted(cells.items()) if not c["peak"]]
peaks = sorted(max(c["peak"]) for c in cells.values() if c["peak"])
print(f"cells {len(cells)}, with a memory figure {len(peaks)}, without {len(missing)}")
if peaks:
    print(f"peak MiB: min {peaks[0]:.0f}, median {peaks[len(peaks)//2]:.0f}, max {peaks[-1]:.0f}; cells over 9000 MiB: {sum(p > 9000 for p in peaks)}")
for cell in missing:
    print("MISSING", cell)
