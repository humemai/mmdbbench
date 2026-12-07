#!/usr/bin/env python3
"""hold_check.py PATH [PATH ...]: does every row carry the CPU idle hold of the published rows (humemai/mmdbbench#114)?

A PATH is a rows file or a folder, of which every *.jsonl is read (a claim's results/: the rows file and the dense second-pass row).
Every row, error and censored rows too, must say cpu_dma_latency_us 10 and cpu_dma_latency_held true. A path without a row is a problem:
no row proves nothing. Read only. Exit 0 OK, 1 problems, 2 usage."""
import glob
import json
import os
import sys

HOLD_US = 10


def problems(paths):
    """(rows read, rows that are wrong, one sentence per problem)."""
    n, wrong, bad = 0, 0, []
    for path in paths:
        files = sorted(glob.glob(os.path.join(path, "*.jsonl"))) if os.path.isdir(path) else [path]
        here = 0
        for name in files:
            if not os.path.isfile(name):
                continue
            with open(name, encoding="utf-8") as fh:
                for i, line in enumerate(fh, 1):
                    if not line.strip():
                        continue
                    r = json.loads(line)
                    here += 1
                    us, held = r.get("cpu_dma_latency_us"), r.get("cpu_dma_latency_held")
                    if type(us) is not int or us != HOLD_US or held is not True:
                        wrong += 1
                        bad.append(f"{os.path.basename(name)}:{i} {r.get('run_id')}: cpu_dma_latency_us {us!r}, held {held!r} (wanted {HOLD_US}, True)")
        if not here:
            bad.append(f"{path}: no row")
        n += here
    return n, wrong, bad


def main(argv):
    if not argv:
        print(__doc__, file=sys.stderr)
        return 2
    n, wrong, bad = problems(argv)
    for text in bad[:12]:
        print("BAD", text)
    if len(bad) > 12:
        print(f"BAD ... and {len(bad) - 12} more")
    if bad:
        print(f"HOLD BAD: {wrong} of {n} rows are not at {HOLD_US} us held, {len(bad)} problem(s)")
        return 1
    print(f"HOLD OK: {n} rows, all at {HOLD_US} us held")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
