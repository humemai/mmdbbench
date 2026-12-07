#!/usr/bin/env python3
"""REMOVE WHEN: the bindings A/B study (README.md here) is finished and its figures are published in the docs.
to_public.py AB_DIR [AB_DIR ...] OUT_DIR --wheel-version V --machine LABEL [--engine-version V] [--engine-map main=26.11.1] [--cores "2 (pinned)"] [--figure ID] [--validator PATH]

Convert the study's own output (run_ab.sh: ab/<pair>/ with arms.txt, fig-*.jsonl and ab.txt) to the PUBLIC result format of the docs
(bindings/python/docs/development/documentation.md, "A/B Result Tables"; checked and rendered by bindings/python/scripts/render_ab_tables.py), one
<figure-id>.json per figure in OUT_DIR. Reads private paths, so it lives here and not in the public repo. Run it again after any top-up.

Numbers come from the files, none is typed here: the medians are over the CLEAN pairs only (gen_tables.py's rule: round 0, the rounds ab.py
dropped for noise, throttle or temperature, and rounds missing an arm are left out); ratio, interval, clean and dropped counts and the sign test are
ab.py's own lines in ab.txt. With under 7 clean pairs ab.py prints no ratio and the row carries null.

Which figure a pair belongs to (the ids are FIGURES in render_ab_tables.py):
  ingest, both arms with @bsN -> commit-size; other ingest -> ingest-path; materialize -> materialization; udf -> udf-cost; callbacks -> callback-cost;
  vectors -> rebuild-threshold; loadpath: async_command -> async-sql-path, idx_* -> index-before-after, @bsN (sync, import_csv) -> commit-size, else parallel-buckets.
  heap-pinned has no pair in plan.sh (heap-default-20261021 is another study): pass --figure heap-pinned for a directory of that study.
The engine of a tier 8 pair is the `engine` line of arms.txt (plan.sh run 8 sets ENGINE); --engine-map turns a label into a version (main=26.11.1);
a pair without an engine line gets --engine-version. A row whose engine differs from the first row's carries its own environment override."""
import argparse, glob, importlib.util, json, os, re, statistics, sys

H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, H)
import gen_tables as gt  # noqa: E402  (FIGS, UNITS, analyse, pair_values, sections, parse_args)

HIGHER = {"rows_per_s", "recall_at_10"}  # run_ab.sh passes --higher-is-better for these
UNIT_OVERRIDE = {"fraction": "fraction"}


def figure_of(cmp_, a, b):
    if cmp_ == "materialize": return "materialization"
    if cmp_ == "udf": return "udf-cost"
    if cmp_ == "callbacks": return "callback-cost"
    if cmp_ == "vectors": return "rebuild-threshold"
    if cmp_ == "ingest": return "commit-size" if "@bs" in a and "@bs" in b else "ingest-path"
    if cmp_ == "loadpath":
        arms = a + " " + b
        if "async_command" in arms: return "async-sql-path"
        if "idx_" in arms: return "index-before-after"
        if "@bs" in arms: return "commit-size"
        return "parallel-buckets"
    raise SystemExit(f"no figure for comparison {cmp_!r}")


def case_of(cmp_, args):
    a = gt.parse_args(args)
    rows = int(a["rows"]) if a.get("rows", "").isdigit() else None
    unit = "vectors" if cmp_ == "vectors" else "rows"
    parts = [f"{rows:,} {unit}" if rows is not None else "size n/a"]
    for k, label in (("shape", "{}"), ("mode", "{}"), ("via", "via {}"), ("dim", "{} dims"), ("workers", "{} workers")):
        if k in a: parts.append(label.format(a[k]))
    return ", ".join(parts)


def sign_test(lines):
    for l in lines:
        m = re.match(r"sign test: B worse in (\d+), better in (\d+) of (\d+) pairs, p = (\S+)", l)
        if m: return int(m.group(2)), int(m.group(1)), float(m.group(4))
    return 0, 0, None


def dropped_count(lines):
    for l in lines:
        m = re.match(r"clean pairs (\d+), dropped (\d+)", l)
        if m: return int(m.group(2))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dirs", nargs="+", help="AB_DIR ... OUT_DIR (the last one is the output)")
    ap.add_argument("--wheel-version", required=True)
    ap.add_argument("--machine", required=True, help="public label, never a host name")
    ap.add_argument("--engine-version", default="")
    ap.add_argument("--engine-map", action="append", default=[])
    ap.add_argument("--cores", default="2 (pinned)")
    ap.add_argument("--figure", default="")
    ap.add_argument("--validator", default="")
    o = ap.parse_args()
    if len(o.dirs) < 2: ap.error("give at least one AB_DIR and the OUT_DIR")
    *ab_dirs, out = o.dirs
    emap = dict(x.split("=", 1) for x in o.engine_map)
    per_fig = {}
    for ab in ab_dirs:
        for d in sorted(glob.glob(ab.rstrip("/") + "/*/")):
            if not (os.path.exists(d + "arms.txt") and os.path.exists(d + "ab.txt")): continue
            meta = dict(l.rstrip("\n").split(" ", 1) for l in open(d + "arms.txt") if " " in l)
            engine = emap.get(meta.get("engine", ""), meta.get("engine", "")) or o.engine_version
            if not engine: raise SystemExit(f"{d}: no engine in arms.txt; pass --engine-version")
            cmp_, A, B = meta["comparison"], meta["A"], meta["B"]
            fid = o.figure or figure_of(cmp_, A, B)
            secs = gt.sections(d + "ab.txt")
            for fig, label in gt.FIGS[cmp_]:
                key, path = f"fig-{fig}", f"{d}fig-{fig}.jsonl"
                if key not in secs or not os.path.exists(path): continue
                excl, ratio, ci, _, clean = gt.analyse(secs[key]); pv = gt.pair_values(path, excl)
                if not pv: continue
                better_n, worse_n, p = sign_test(secs[key])
                row = {"case": case_of(cmp_, meta["args"]), "metric": label.replace("idx_*_after", "an index built after the load"), "unit": gt.UNITS[fig], "better": "higher" if fig in HIGHER else "lower",
                       "a": A, "b": B, "a_median": statistics.median(x for x, _ in pv), "b_median": statistics.median(y for _, y in pv),
                       "ratio": ratio, "ci_low": ci[0] if ci else None, "ci_high": ci[1] if ci else None,
                       "clean_pairs": clean if clean is not None else len(pv), "dropped_pairs": dropped_count(secs[key]),
                       "sign_b_better": better_n, "sign_b_worse": worse_n, "sign_p": p}
                per_fig.setdefault(fid, []).append((row, engine))
    os.makedirs(out, exist_ok=True)
    for fid, items in sorted(per_fig.items()):
        env = {"engine_version": items[0][1], "wheel_version": o.wheel_version, "cores": o.cores, "machine": o.machine}
        rows = []
        for row, engine in items:
            if engine != env["engine_version"]: row["environment"] = {"engine_version": engine}
            rows.append(row)
        doc = {"format": 1, "figure": fid, "environment": env, "comparisons": rows}
        with open(f"{out}/{fid}.json", "w") as f: json.dump(doc, f, indent=2); f.write("\n")
        print(f"wrote {out}/{fid}.json ({len(rows)} rows)")
    val = o.validator
    if not val:
        for c in (os.path.expanduser("~/repos/humemai/arcadedb-embedded-python/bindings/python/scripts/render_ab_tables.py"),
                  os.path.expanduser("~/build-scratch/wt-ab-docs/bindings/python/scripts/render_ab_tables.py")):
            if os.path.exists(c): val = c; break
    if val:
        spec = importlib.util.spec_from_file_location("render_ab_tables", val); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        for p in sorted(glob.glob(out + "/*.json")): mod.validate(json.load(open(p)), os.path.basename(p))
        print("validated against", val)


if __name__ == "__main__":
    main()
