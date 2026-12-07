#!/usr/bin/env python3
"""e2_ranges.py: derive, BY SCRIPT, each E2 cell class's own alone-versus-alone range from the frozen n=3 rows.

  e2_ranges.py derive CSV [--json OUT.json] [--md]   read-only: the ranges, the gating set and the logged durations per class
  e2_ranges.py --selftest                             plain-function tests on a synthetic CSV (no benchmark, no process, no network)

The CSV is the n=3 draft table (numbers-n3-draft-20261114/runs_paper_e2_l1tpc_l2_draft.csv). The three classes are
fixed here BEFORE any E2 run. For every figure f of a class the n=3 rows (3 reps of the same cell, all solo, cpuset 0-11)
give values v1..v3:
    range_f  = max(v) / min(v) - 1        the largest ratio of two alone runs, minus one
    margin_f = max(range_f, FLOOR)        FLOOR 0.03 = the laptop rule's equivalence band [0.97, 1.03] (DECISIONS #240)
    gating   = range_f <= NOISY (0.10) and the figure is present in all 3 rows with a positive value; else INFO
INFO figures are reported and never decide. The FIGURE LISTS below are fixed text, not chosen from the data: the data
only removes a figure from the gating set when its own alone range is above NOISY (a figure that varies more than 10 percent
between two alone runs cannot show a shift smaller than that).
"""
import csv
import hashlib
import json
import statistics
import sys

FLOOR = 0.03
NOISY = 0.10
OVERHEAD_S = 30.0   # ASSUMED per run: container start and stop, staging, the harness' own set-up outside the logged phases

CLASSES = {
    "cpu_short": {
        "title": "CPU-bound short cell: l1tpc tpch1 oltp relaxed, ArcadeDB native embedded",
        "select": {"lane": "l1tpc", "backend": "arcadedb_embedded", "workload": "oltp", "scale": "tpch1",
                   "durability_class": "relaxed", "engine_backend": "native"},
        "owner_wall_s": 140.0,
        "headline": ["oltp_ops_per_s", "build_s"],
        "figures": ["ingest_s", "index_s", "build_s", "oltp_ops_per_s", "neworder_p50_ms", "payment_p50_ms",
                    "crud_insert_p50_ms", "crud_read_p50_ms", "crud_update_p50_ms", "crud_delete_p50_ms"],
        "info": ["neworder_p99_ms", "payment_p99_ms", "crud_insert_p99_ms", "crud_read_p99_ms", "crud_update_p99_ms",
                 "crud_delete_p99_ms", "cpu_usec_sum", "peak_mib_sum", "close_s"],
    },
    "mid": {
        "title": "mid cell: l2 sf1 oltp relaxed, ArcadeDB graph native embedded",
        "select": {"lane": "l2", "backend": "arcadedb_graph_embedded", "workload": "oltp", "scale": "sf1",
                   "durability_class": "relaxed", "engine_backend": "native"},
        "owner_wall_s": 700.0,
        "headline": ["hop2_p50_ms", "write_p50_ms"],
        "figures": ["build_s", "point_p50_ms", "point_p95_ms", "hop1_p50_ms", "hop1_p95_ms", "hop2_p50_ms", "hop2_p95_ms",
                    "hop3f_p50_ms", "hop3f_p95_ms", "write_p50_ms", "write_p95_ms", "update_p50_ms", "update_p95_ms",
                    "delete_p50_ms", "delete_p95_ms"],
        "info": ["point_p99_ms", "hop1_p99_ms", "hop2_p99_ms", "hop3f_p99_ms", "write_p99_ms", "update_p99_ms",
                 "delete_p99_ms", "oltp_total_s", "cpu_usec_sum", "peak_mib_sum", "close_s"],
    },
    "memory_heavy": {
        "title": "memory-heavy cell: l1tpc tpch10 oltp relaxed (the tpch10 load), ArcadeDB native embedded",
        "select": {"lane": "l1tpc", "backend": "arcadedb_embedded", "workload": "oltp", "scale": "tpch10",
                   "durability_class": "relaxed", "engine_backend": "native"},
        "owner_wall_s": None,
        "headline": ["ingest_s", "build_s"],
        "figures": ["ingest_s", "index_s", "build_s", "oltp_ops_per_s", "neworder_p50_ms", "payment_p50_ms",
                    "crud_insert_p50_ms", "crud_read_p50_ms", "crud_update_p50_ms", "crud_delete_p50_ms"],
        "info": ["neworder_p99_ms", "payment_p99_ms", "crud_insert_p99_ms", "crud_read_p99_ms", "crud_update_p99_ms",
                 "crud_delete_p99_ms", "cpu_usec_sum", "peak_mib_sum", "io_write_mib_sum", "close_s"],
    },
}
PHASES = ["connect_s", "build_s", "oltp_warmup_s", "read_warmup_s", "oltp_total_s", "close_s"]


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def select_rows(rows, spec):
    return [r for r in rows if all(r.get(k) == v for k, v in spec.items())]


def figure_range(vals):
    """(range, margin, gating) of one figure from its alone runs. range = max/min - 1."""
    vals = [v for v in vals if v is not None]
    if len(vals) < 3 or min(vals) <= 0:
        return None, None, False
    rng = max(vals) / min(vals) - 1.0
    return rng, max(rng, FLOOR), rng <= NOISY


def derive_class(rows, name):
    spec = CLASSES[name]
    rs = select_rows(rows, spec["select"])
    out = {"title": spec["title"], "select": spec["select"], "n_rows": len(rs), "figures": {}, "absent": []}
    reps = sorted({r.get("rep") for r in rs})
    out["reps"] = reps
    for role, names in (("gating-candidate", spec["figures"]), ("info", spec["info"])):
        for f in names:
            vals = [num(r.get(f)) for r in rs]
            if not rs or all(v is None for v in vals):
                out["absent"].append(f)
                continue
            rng, margin, ok = figure_range(vals)
            med = statistics.median([v for v in vals if v is not None])
            gating = role == "gating-candidate" and ok
            out["figures"][f] = {"role": "GATING" if gating else ("INFO (range above %.2f)" % NOISY if role == "gating-candidate" else "INFO"),
                                 "values": vals, "median": med, "range": rng, "margin": margin if gating else None}
    phases = {}
    for p in PHASES:
        v = [num(r.get(p)) for r in rs]
        v = [x for x in v if x is not None]
        phases[p] = statistics.median(v) if v else 0.0
    gate = [num(r.get("precell_gate_wait_s")) for r in rs]
    gate = [x for x in gate if x is not None]
    phases["precell_gate_wait_s"] = statistics.median(gate) if gate else 0.0
    # oltp_total_s may include the read warm-up (l2); the script cannot tell, so the SUM is an upper bound of the phases it names
    phase_sum = sum(phases.values())
    out["phase_median_s"] = phases
    out["phase_sum_s"] = phase_sum
    out["owner_wall_s"] = spec["owner_wall_s"]
    out["headline"] = spec["headline"]
    out["run_wall_s"] = max(phase_sum, spec["owner_wall_s"] or 0.0) + OVERHEAD_S
    out["run_wall_rule"] = "max(sum of logged phases, owner-stated wall) + %.0f s ASSUMED overhead" % OVERHEAD_S
    return out


def derive(path):
    with open(path, newline="") as fh:
        rows = list(csv.DictReader(fh))
    return {"csv": path, "csv_sha256": sha256_file(path), "floor": FLOOR, "noisy": NOISY, "overhead_s": OVERHEAD_S,
            "classes": {n: derive_class(rows, n) for n in CLASSES}}


def as_markdown(d):
    lines = [f"INPUT {d['csv']} sha256 {d['csv_sha256']}; FLOOR {d['floor']} NOISY {d['noisy']}"]
    for n, c in d["classes"].items():
        lines += ["", f"### {n}: {c['title']}", f"rows {c['n_rows']}, reps {c['reps']}, logged phase medians (s) {c['phase_median_s']}, "
                  f"sum {c['phase_sum_s']:.1f}, owner-stated {c['owner_wall_s']}, per-run wall used {c['run_wall_s']:.1f} s ({c['run_wall_rule']})",
                  "", "| figure | role | alone values | range | margin |", "|---|---|---|---|---|"]
        for f, v in c["figures"].items():
            rng = "-" if v["range"] is None else f"{v['range']:.3f}"
            mg = "-" if v["margin"] is None else f"{v['margin']:.3f}"
            lines.append(f"| {f} | {v['role']} | {', '.join('-' if x is None else format(x, 'g') for x in v['values'])} | {rng} | {mg} |")
        if c["absent"]:
            lines.append(f"\nabsent from the rows (not scored): {', '.join(c['absent'])}")
        g = [f for f, v in c["figures"].items() if v["role"] == "GATING"]
        lines.append(f"\ngating set ({len(g)}): {', '.join(g)}")
    return "\n".join(lines)


def selftest():
    import io
    import os
    import tempfile
    assert figure_range([1.0, 1.0, 1.0]) == (0.0, FLOOR, True)
    r, m, ok = figure_range([100.0, 104.0, 102.0])
    assert abs(r - 0.04) < 1e-9 and abs(m - 0.04) < 1e-9 and ok
    r, m, ok = figure_range([1.0, 3.0, 2.0])
    assert r == 2.0 and not ok
    assert figure_range([1.0, None, 2.0]) == (None, None, False)
    assert figure_range([0.0, 1.0, 2.0]) == (None, None, False)
    head = ["lane", "backend", "workload", "scale", "durability_class", "engine_backend", "rep", "build_s", "oltp_ops_per_s",
            "neworder_p99_ms", "close_s", "precell_gate_wait_s", "oltp_total_s"]
    spec = CLASSES["cpu_short"]["select"]
    base = [spec[k] for k in head[:6]]
    rows = [base + [str(i + 1), v, o, p, "5.6", g, ""] for i, (v, o, p, g) in
            enumerate([("60", "1000", "0.3", "0"), ("61", "1040", "0.5", "10"), ("62", "980", "0.4", "30")])]
    other = ["l2", "x", "oltp", "sf1", "relaxed", "native", "1", "9", "9", "9", "9", "0", ""]
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "t.csv")
        with open(p, "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(head)
            w.writerows(rows + [other])
        d = derive(p)
        c = d["classes"]["cpu_short"]
        assert c["n_rows"] == 3 and c["reps"] == ["1", "2", "3"], c["reps"]
        assert c["figures"]["build_s"]["role"] == "GATING" and abs(c["figures"]["build_s"]["range"] - 2 / 60) < 1e-9
        assert abs(c["figures"]["build_s"]["margin"] - 2 / 60) < 1e-9   # range 0.033 > FLOOR, so the margin is the range
        assert c["figures"]["oltp_ops_per_s"]["role"] == "GATING"
        assert c["figures"]["neworder_p99_ms"]["role"] == "INFO"      # an info figure never gates
        assert "ingest_s" in c["absent"]
        assert c["phase_median_s"]["build_s"] == 61.0 and c["phase_median_s"]["precell_gate_wait_s"] == 10.0
        assert c["run_wall_s"] == 140.0 + OVERHEAD_S                  # owner-stated 140 s beats the logged phase sum
        assert d["classes"]["mid"]["n_rows"] == 0 and d["classes"]["mid"]["figures"] == {}
        assert d["csv_sha256"] == sha256_file(p)
        assert "gating set" in as_markdown(d)
        buf = io.StringIO()
        json.dump(d, buf)
    print("e2_ranges selftest ok")


def main(argv):
    if argv[:1] == ["--selftest"]:
        selftest()
        return 0
    if argv[:1] == ["derive"] and len(argv) >= 2:
        d = derive(argv[1])
        if "--json" in argv:
            with open(argv[argv.index("--json") + 1], "w") as fh:
                json.dump(d, fh, indent=1, sort_keys=True)
        print(as_markdown(d))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
