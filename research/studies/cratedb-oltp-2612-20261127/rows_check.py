#!/usr/bin/env python3
"""rows_check.py [--rep1] EXPERIMENTS ROWS.jsonl [ROWS.jsonl ...]: are the CrateDB transaction rows of humemai/mmdbbench#202 the rows the page needs?

EXPERIMENTS is the landing checkout's experiments/ folder, whose results/runs_paper.csv still holds the 6.4.6 rows (run it BEFORE the landing).
ROWS are the rows files of the three claims; with --rep1, of the smoke (repetition 1 only). Each new row is held against the 6.4.6 row of the same durability class and repetition: the data, the
settings, the operations and the answers must be equal, so that only the version moved. Read only. Exit 0 OK, 1 problems. It judges what the rows
say, not the host: s_judge.py reads the lane of each claim."""
import csv
import json
import sys

WANT = {"backend": "cratedb_tpc", "lane": "l1tpc", "scale": "tpch1", "workload": "oltp", "engine_version": "CrateDB 6.4.7",
        "engine_commit": "a3a5d124572608412aa187f9c4b290e071699473", "cpuset": "0-11", "tier": "paper", "instrument": "2026-11", "bench_host": "mini",
        "server_image_ref": "crate@sha256:978bd9be5585eef8dc11d29043c858278ef25fb0ec3b160c2c18bea0da9115b8"}
OPS = ("insert", "read", "update", "delete")
SAME = ["mem_cap", "server_mem_cap", "client_mem_cap", "durability", "tpch_sf", "n_lineitem", "n_part", "oltp_warmup", "cratedb_heap_max_mib",
        "cratedb_processors", "cratedb_shards", "cratedb_replicas", "cratedb_translog_durability", "cratedb_translog_sync_interval_ms",
        "cratedb_refresh_interval_ms", "cratedb_crud_shards", "cratedb_crud_translog_durability", "cratedb_crud_refresh_interval_ms",
        "cratedb_crud_read_plan"] + [f"crud_{o}_ops" for o in OPS] + [f"res_crud_{o}_{k}" for o in OPS for k in ("digest", "n")]
ABSENT = ("neworder", "stock", "payment", "payments")
NO_NUMBER = ("neworder_p50_ms", "payment_p50_ms", "oltp_ops_per_s")
CELLS = [(c, n) for c in ("relaxed", "strict") for n in (1, 2, 3)]


def text(v):
    return "" if v is None else str(v)


def main(argv):
    smoke = "--rep1" in argv
    argv = [a for a in argv if a != "--rep1"]
    cells = [k for k in CELLS if k[1] == 1] if smoke else CELLS
    if len(argv) < 3:
        print(__doc__, file=sys.stderr)
        return 2
    old = {}
    with open(f"{argv[1]}/results/runs_paper.csv", newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if (r["backend"], r["scale"], r["workload"], r.get("engine_version")) == ("cratedb_tpc", "tpch1", "oltp", "CrateDB 6.4.6"):
                old[(r.get("durability_class") or "relaxed", int(r["rep"]))] = r
    bad = []
    if sorted(old) != CELLS:
        print(f"BAD the freeze does not hold the six 6.4.6 rows (found {sorted(old)}): run this from the checkout before the landing")
        return 1
    new = {}
    for path in argv[2:]:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                r = json.loads(line)
                k = (r.get("durability_class") or "relaxed", int(r.get("rep", 0)))
                if k in new:
                    bad.append(f"two rows of one cell: {k}")
                new[k] = r
    for k in cells:
        if k not in new:
            bad.append(f"no row of cell {k}")
    for k in sorted(set(new) - set(cells)):
        bad.append(f"a row of a cell this kit does not run: {k}")
    for k, r in sorted(new.items()):
        if k not in cells:
            continue
        if r.get("error") or r.get("rc") not in (0, None):
            bad.append(f"{k}: error row: rc {r.get('rc')}, {text(r.get('error'))[:120]}")
            continue
        for f, want in WANT.items():
            if text(r.get(f)) != want:
                bad.append(f"{k}: {f} is {r.get(f)!r}, not {want!r}")
        for f in SAME:
            if text(r.get(f)) != text(old[k].get(f)) or text(r.get(f)) == "":
                bad.append(f"{k}: {f} is {text(r.get(f))[:80]!r}, the 6.4.6 row has {text(old[k].get(f))[:80]!r}")
        for q in ABSENT:
            if not text(r.get(f"res_{q}_digest")).startswith("unexpressible:"):
                bad.append(f"{k}: res_{q}_digest does not declare the transaction absent: {text(r.get(f'res_{q}_digest'))[:80]!r}")
        if not r.get("cratedb_txn_probe"):
            bad.append(f"{k}: no cratedb_txn_probe")
        for f in NO_NUMBER:
            if text(r.get(f)) != "":
                bad.append(f"{k}: {f} carries a number: {r.get(f)}")
        for o in OPS:
            if text(r.get(f"crud_{o}_p50_ms")) == "":
                bad.append(f"{k}: no crud_{o}_p50_ms")
    fields = ["build_s"] + [f"crud_{o}_p50_ms" for o in OPS]
    print("cell            " + "  ".join(f"{f.replace('crud_', '').replace('_p50_ms', ' p50 ms'):>22}" for f in fields) + "   (6.4.6 -> 6.4.7)")
    for k in cells:
        if k in new:
            pairs = [f"{text(old[k].get(f)) or '-'} -> {text(new[k].get(f)) or '-'}" for f in fields]
            print(f"{k[0]:8} rep {k[1]}  " + "  ".join(f"{p:>22}" for p in pairs))
    probes = sorted({text(r.get("cratedb_txn_probe"))[:110] for r in new.values()})
    for p in probes:
        print("probe:", p.replace("\n", " "))
    for b in bad:
        print("BAD", b)
    print(f"{len(new)} rows read")
    print("OK" if not bad else f"{len(bad)} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
