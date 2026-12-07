#!/usr/bin/env python3
"""The SHIFT REPORT of a landing: every cell and metric of the page payload that changed against the live payload.

    uv run --no-project python -I shift_report.py --old payload-live.json --new payload-new.json \
        --expected filter_summary_1.json [--expected ...] [--baseline payload-baseline.json] --out-md R.md --out-json R.json --out-tsv R.tsv

Stdlib only; reads three JSON files, writes the three outputs, nothing else. Every number in the report is copied from the payloads.
Each changed entry is classed:
  DIRECT     the entry is a cell of a landed rows file (backend key, scale, build, workload match a kept cell)
  DEPENDENT  an entry of the durability or multimodel table of the same arm and build as a DIRECT entry (those tables pool the cell)
  FINDING    anything else that moved: a diagnosis is owed, the report never explains it away
An entry ADDED by the landing is NEW when it is a cell of a landed rows file (DIRECT) or an entry of the durability or multimodel table of that arm (DEPENDENT):
the CrateDB OLTP landing adds four durability entries, which are expected. Any other added entry is FINDING; removed entries are always FINDING.
Text under tables and page-level fields are listed as NEEDS READING (a sentence that quotes a moved number must move too).
--baseline is the payload the same tools make from the store WITHOUT the new rows: a change that is also in baseline-versus-live
is tool drift (the snapshot of the tools differs from the tools that made the live payload), not an effect of the new rows.
Exit 0: no FINDING. Exit 1: at least one FINDING.
"""
import argparse
import difflib
import json
import math
import sys
from collections import Counter

ID_KEYS = ["backend", "build", "backend_key", "precision", "scale", "workload", "n_docs", "deployment", "image", "host"]
POOLING_TABLES = {"durability", "multimodel"}
# A lane's column of the multimodel coverage table: its cells change from null to measured, declared or no arm when the lane lands, so they are DEPENDENT on the landed lane.
LANE_COLUMNS = {"l3d": "Dense vector search"}


def load(p):
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def ekey(e, seen):
    k = tuple(json.dumps(e.get(x), sort_keys=True) for x in ID_KEYS)
    n = seen.get(k, 0)
    seen[k] = n + 1
    return k + (str(n),)


def label(e):
    return " / ".join(str(e.get(x)) for x in ("backend", "scale", "workload") if e.get(x) is not None)


def entries(payload):
    out = {}
    for t in payload.get("tables", []):
        seen = {}
        for e in t.get("entries", []):
            out[(t["id"], ekey(e, seen))] = e
    return out


def ratio(o, n):
    if isinstance(o, (int, float)) and isinstance(n, (int, float)) and not isinstance(o, bool) and not isinstance(n, bool) and o not in (0, 0.0):
        return n / o
    return None


def diff_entries(old, new):
    """[(table, key, entry_label, metric, field, old, new, ratio)] and the added and removed (table, key, entry)."""
    eo, en = entries(old), entries(new)
    changes, added, removed = [], [], []
    for k in en:
        if k not in eo:
            added.append((k[0], k[1], en[k]))
    for k in eo:
        if k not in en:
            removed.append((k[0], k[1], eo[k]))
    for k in en:
        if k not in eo:
            continue
        a, b = eo[k], en[k]
        for f in sorted((set(a) | set(b)) - {"metrics"} - set(ID_KEYS)):
            if json.dumps(a.get(f), sort_keys=True) != json.dumps(b.get(f), sort_keys=True):
                changes.append((k[0], k[1], label(b), "(entry field)", f, a.get(f), b.get(f), None))
        ma, mb = a.get("metrics") or {}, b.get("metrics") or {}
        for m in sorted(set(ma) | set(mb)):
            va, vb = ma.get(m), mb.get(m)
            if va == vb:
                continue
            if isinstance(va, dict) and isinstance(vb, dict):
                for f in sorted(set(va) | set(vb)):
                    if va.get(f) != vb.get(f):
                        changes.append((k[0], k[1], label(b), m, f, va.get(f), vb.get(f), ratio(va.get(f), vb.get(f))))
            else:
                changes.append((k[0], k[1], label(b), m, "(whole)", va, vb, None))
    return changes, added, removed


def table_text_diffs(old, new):
    """Table-level and page-level fields other than the entries: [(where, field, unified diff lines)]."""
    out = []
    to = {t["id"]: t for t in old.get("tables", [])}
    tn = {t["id"]: t for t in new.get("tables", [])}
    for tid in tn:
        if tid not in to:
            continue
        for f in sorted((set(to[tid]) | set(tn[tid])) - {"entries"}):
            if json.dumps(to[tid].get(f), sort_keys=True) != json.dumps(tn[tid].get(f), sort_keys=True):
                out.append((f"table {tid}", f, udiff(to[tid].get(f), tn[tid].get(f))))
    for f in sorted((set(old) | set(new)) - {"tables"}):
        if json.dumps(old.get(f), sort_keys=True) != json.dumps(new.get(f), sort_keys=True):
            out.append(("page", f, udiff(old.get(f), new.get(f))))
    return out


def udiff(a, b):
    sa = json.dumps(a, indent=1, sort_keys=True, ensure_ascii=False).splitlines()
    sb = json.dumps(b, indent=1, sort_keys=True, ensure_ascii=False).splitlines()
    return [x for x in difflib.unified_diff(sa, sb, "live", "new", lineterm="", n=0) if not x.startswith(("---", "+++", "@@"))]


def classify(table, e, direct_cells, direct_arms, metric=None, landed_lanes=()):
    for c in direct_cells:
        # the document tables pool a cell's workloads (their entries carry no workload), so those match on arm, scale and build
        if (e.get("backend_key") == c["backend"] and e.get("scale") == c["scale"] and e.get("build") == c["build"]
                and e.get("workload") in (c["workload"], None, "")):
            return "DIRECT"
    if table in POOLING_TABLES and (e.get("backend"), e.get("build")) in direct_arms:
        return "DEPENDENT"
    if table == "multimodel" and metric is not None and metric in {LANE_COLUMNS[l] for l in landed_lanes if l in LANE_COLUMNS}:
        return "DEPENDENT"
    return "FINDING"


def fmt(v):
    if isinstance(v, float):
        return f"{v:.6g}"
    s = json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v
    return s if len(s) <= 60 else s[:57] + "..."


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--old", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--baseline")
    ap.add_argument("--expected", action="append", default=[], help="filter_rows.py summary JSON (the cells the landing brings)")
    ap.add_argument("--out-md", required=True)
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--out-tsv", required=True)
    a = ap.parse_args()
    old, new = load(a.old), load(a.new)
    cells = []
    for p in a.expected:
        cells += [c for c in load(p).get("cells_kept", [])]
    direct_cells = [dict(backend=c["backend"], scale=c["scale"], build=c["build"], workload=c["workload"]) for c in cells]
    landed_lanes = {c.get("lane") for c in cells if c.get("lane")}
    changes, added, removed = diff_entries(old, new)
    en = entries(new)
    eo = entries(old)
    # arms of the DIRECT entries, by their display label, for the pooling tables
    direct_arms = set()
    for (t, k), e in list(en.items()) + list(eo.items()):
        if t not in POOLING_TABLES and classify(t, e, direct_cells, set()) == "DIRECT":
            direct_arms.add((e.get("backend"), e.get("build")))
    base_changes = set()
    drift = None
    if a.baseline:
        bc, ba, br = diff_entries(old, load(a.baseline))
        base_changes = {(c[0], c[1], c[3], c[4], json.dumps(c[5]), json.dumps(c[6])) for c in bc}
        drift = {"numeric_changes": sum(1 for c in bc if c[4] in ("median", "min", "max", "n")), "other_changes": sum(1 for c in bc if c[4] not in ("median", "min", "max", "n")),
                 "added": len(ba), "removed": len(br)}
    rows = []
    for t, k, lab, m, f, o, n, r in changes:
        e = en[(t, k)]
        cat = classify(t, e, direct_cells, direct_arms, m, landed_lanes)
        rows.append(dict(table=t, entry=lab, build=e.get("build"), metric=m, field=f, old=o, new=n, ratio=r, category=cat,
                         also_in_baseline=(t, k, m, f, json.dumps(o), json.dumps(n)) in base_changes))
    for t, k, e in added:
        rows.append(dict(table=t, entry=label(e), build=e.get("build"), metric="(entry added)", field="", old=None, new=len(e.get("metrics") or {}),
                         ratio=None, category="NEW" if classify(t, e, direct_cells, direct_arms) in ("DIRECT", "DEPENDENT") else "FINDING", also_in_baseline=False))
    for t, k, e in removed:
        rows.append(dict(table=t, entry=label(e), build=e.get("build"), metric="(entry removed)", field="", old=len(e.get("metrics") or {}), new=None,
                         ratio=None, category="FINDING", also_in_baseline=False))
    order = {"FINDING": 0, "NEW": 1, "DIRECT": 2, "DEPENDENT": 3}
    rows.sort(key=lambda r: (order[r["category"]], r["table"], r["entry"], -abs(math.log(r["ratio"])) if r["ratio"] and r["ratio"] > 0 else 0, r["metric"], r["field"]))
    texts = table_text_diffs(old, new)
    data_set = {(w, f) for w, f, _d in table_text_diffs(load(a.baseline), new)} if a.baseline else {(w, f) for w, f, _d in texts}
    cnt = Counter(r["category"] for r in rows)
    entries_changed = Counter()
    seen_e = set()
    for r in rows:
        if (r["table"], r["entry"], r["build"]) not in seen_e:
            seen_e.add((r["table"], r["entry"], r["build"]))
            entries_changed[r["category"]] += 1
    out = {"text_fields_changed_by_new_rows": sorted(f"{w}: {f}" for w, f in data_set), "changes": rows, "counts": dict(cnt), "entries_changed": dict(entries_changed), "text_diffs": [dict(where=w, field=f, diff=d) for w, f, d in texts],
           "tool_drift_vs_live": drift, "expected_cells": cells, "tables_old": [t["id"] for t in old.get("tables", [])], "tables_new": [t["id"] for t in new.get("tables", [])]}
    with open(a.out_json, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, sort_keys=True, ensure_ascii=False)
        fh.write("\n")
    with open(a.out_tsv, "w", encoding="utf-8") as fh:
        fh.write("category\ttable\tentry\tbuild\tmetric\tfield\told\tnew\tratio\talso_in_baseline\n")
        for r in rows:
            fh.write("\t".join([r["category"], r["table"], r["entry"], str(r["build"]), r["metric"], r["field"], fmt(r["old"]), fmt(r["new"]),
                                "" if r["ratio"] is None else f"{r['ratio']:.4f}", str(r["also_in_baseline"])]) + "\n")
    L = ["# Shift report", "", f"Live payload tables: {', '.join(out['tables_old'])}. New payload tables: {', '.join(out['tables_new'])}.", ""]
    L.append(f"Changed values: {sum(cnt.values())} (DIRECT {cnt.get('DIRECT', 0)}, DEPENDENT {cnt.get('DEPENDENT', 0)}, NEW {cnt.get('NEW', 0)}, FINDING {cnt.get('FINDING', 0)}); "
             f"entries touched: DIRECT {entries_changed.get('DIRECT', 0)}, NEW {entries_changed.get('NEW', 0)}, DEPENDENT {entries_changed.get('DEPENDENT', 0)}, FINDING {entries_changed.get('FINDING', 0)}.")
    if drift is not None:
        L.append(f"Tool drift (the same tools on the store without the new rows, against the live payload): {drift['numeric_changes']} numeric change(s), "
                 f"{drift['other_changes']} other change(s), {drift['added']} entries added, {drift['removed']} removed.")
    L += ["", "Cells the landing brings (from the rows files):", ""]
    for c in cells:
        L.append(f"- {c['lane']} / {c['backend']} / {c['scale']} / {c['workload']} / {c['durability_class']} / {c['build']} / {c['engine_version']}: reps {c['reps']}")
    for cat in ("FINDING", "NEW", "DIRECT", "DEPENDENT"):
        sel = [r for r in rows if r["category"] == cat]
        L += ["", f"## {cat} ({len(sel)})", ""]
        if not sel:
            L.append("none")
            continue
        L.append("| table | entry | build | metric | field | old | new | new/old | in baseline |")
        L.append("|---|---|---|---|---|---|---|---|---|")
        for r in sel[:400]:
            L.append(f"| {r['table']} | {r['entry']} | {r['build']} | {r['metric']} | {r['field']} | {fmt(r['old'])} | {fmt(r['new'])} | "
                     f"{'' if r['ratio'] is None else format(r['ratio'], '.4f')} | {'yes' if r['also_in_baseline'] else ''} |")
        if len(sel) > 400:
            L.append(f"(and {len(sel) - 400} more in the TSV)")
    L += ["", f"## NEEDS READING: text and page-level fields that changed ({len(texts)})", ""]
    for w, f, d in texts:
        L.append(f"### {w}: {f} ({'effect of the new rows' if (w, f) in data_set else 'tool drift, also in baseline against live'})")
        L.append("```")
        L += [x[:300] for x in d[:30]]
        if len(d) > 30:
            L.append(f"... {len(d) - 30} more diff lines")
        L.append("```")
    with open(a.out_md, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print(f"text/page fields changed by the new rows (new against baseline): {len(data_set)}")
    print(f"shift report: {sum(cnt.values())} changed value(s): DIRECT {cnt.get('DIRECT', 0)}, DEPENDENT {cnt.get('DEPENDENT', 0)}, NEW {cnt.get('NEW', 0)}, FINDING {cnt.get('FINDING', 0)}; "
          f"{len(texts)} text/page field(s) to read")
    return 1 if cnt.get("FINDING") else 0


if __name__ == "__main__":
    sys.exit(main())
