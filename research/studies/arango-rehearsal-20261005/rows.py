"""rows.py ROWS.jsonl CELL_DIR: one line per rehearsal cell, matching each cell-LABEL.txt (cell.sh) to the runner row it
produced, as a markdown table. Matched by ORDER (the runner appends one row per cell, cells run one at a time, files
sorted by their COND before time) and checked by the image digest; a time window does not work because a failed
cell's ts_utc is its start and an ok cell's is its end, so the next cell's start equals the previous end.

Fields: release (ARANGO_VERSION of the image cell.sh named), the image the daemon ran (server_image), nLists asked and
resolved, the fail-fast gate (floor, recall@10 at nProbe = nLists on its queries, seconds), the calibrated nProbe and its
recall on the 200-query held-out slice, the timed pass's recall@10, build_s (load + index; ingest_s and index_s where
the lane split them), query p50, peak memory of server and client, the cell's wall time, the cores 4-5 clock, and the
error the row carries (first 160 characters).
"""
import glob
import json
import os
import re
import sys

rows = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
print("| cell | release | image ran | nLists (resolved) | gate floor | recall@10 at nProbe = nLists (gate) | gate s | nProbe | calibration recall | recall@10 timed | build s (ingest + index) | query p50 ms | peak anon MiB server / client | wall s | cores 4-5 MHz | error |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
cells = []
for p in glob.glob(os.path.join(sys.argv[2], "cell-*.txt")):
    m = re.search(r"^COND before (\S+)", open(p).read(), re.M)
    cells.append((m[1] if m else "9", p))
cells.sort()
for i, (_, p) in enumerate(cells):
    t = open(p).read()
    lab = os.path.basename(p)[5:-4]
    hdr = re.search(r"^== \S+ label=\S+ image=(\S+) \(ARANGO_VERSION=(\S+)\) nlists=(\S+) floor=(\S+)", t, re.M)
    b = re.search(r"^COND before (\S+)", t, re.M)
    a = re.search(r"^COND after (\S+)", t, re.M)
    if not (hdr and b and a):
        print(f"| {lab} | (no complete cell record) |")
        continue
    r = rows[i]
    if hdr[1].split("@")[-1][:19] not in str(r.get("server_image", "")) and hdr[1].split(":")[-1][:12] not in str(r.get("server_image", "")):
        print(f"| {lab} | {hdr[2]} | (row {i} image {r.get('server_image')} does not match) |")
        continue
    fr = re.search(r"pair mean (\d+)", t)
    wl = re.search(r"^WALL ([\d.]+)", t, re.M)
    sp = r.get("server_peak_anon_mib")
    cp = r.get("client_peak_anon_mib")
    bi = f"{r.get('build_s')}" + (f" ({r.get('ingest_s')} + {r.get('index_s')})" if r.get("index_s") is not None else "")
    err = str(r.get("error") or "")
    m = re.search(r"(arangodb: recall@.*?not under-probed)", err)
    err = (m[1] if m else err)[:160].replace("|", "/").replace("\n", " ")
    print(f"| {lab} | {hdr[2]} | {str(r.get('server_image', '')).split(':')[-1][:12]} | {r.get('ivf_nlists', hdr[3])} ({r.get('ivf_resolved_nlists')}) | "
          f"{r.get('ivf_failfast_floor', hdr[4])} | {r.get('ivf_exhaustive_recall')} | {r.get('ivf_failfast_s')} | {r.get('ivf_nprobe')} | "
          f"{r.get('ivf_calibration_recall')} | {r.get('recall_at_10')} | {bi} | {r.get('query_p50_ms')} | {sp} / {cp} | "
          f"{wl[1] if wl else ''} | {fr[1] if fr else ''} | {err} |")
