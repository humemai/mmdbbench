"""p50_shape.py RUN_DIR: the shape of the fixed-query p50 of each soak variant over time (10-minute medians), plus rounds, db files and bytes, so a one-time early effect can be told from a step or a trend. Read-only, prints a table."""
import json
import statistics
import sys

run = sys.argv[1]
for v in ("A", "B"):
    rows = [json.loads(line) for line in open(f"{run}/{v}/samples.jsonl")]
    print(f"== variant {v}: {len(rows)} samples")
    print("  min   q_p50 ms (median of 10 min)   q_p99 ms   round_p50 s   db_files   db_MB   rss_MB   rounds/sample")
    for lo in range(0, 180, 10):
        w = [r for r in rows if lo * 60 <= r["elapsed_s"] < (lo + 10) * 60]
        if not w:
            continue
        m = lambda k: statistics.median(r[k] for r in w)
        print(f"  {lo:3d}   {m('q_p50_ms'):8.3f}                     {m('q_p99_ms'):7.3f}    {m('round_p50_s'):8.3f}    {int(m('db_files')):5d}   {m('db_bytes') / 1048576:6.1f}   {m('rss_kb') / 1024:6.1f}   {statistics.median(r['rounds_in_sample'] for r in w):6.0f}")
