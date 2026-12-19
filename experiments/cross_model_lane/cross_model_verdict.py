"""Read `forms_<engine>.json` (or a qualify result that holds the same per-operation records) and print, per operation, the search effort and the verdict under the MEAN rule
(PREREG amendment of 2026-12-19, second), from the steps the qualify walk recorded. No engine is opened and nothing is run.

Why the recorded steps are enough: the first rule stopped the walk at the first rung whose MINIMUM over the bindings reached the floor, and a minimum never exceeds the mean, so
every rung below the stopping rung is in `steps`, and the smallest rung whose mean reaches the floor is among them. A walk that never reached the floor tried every rung. A
record that already carries `"rule": "mean"` is read the same way.

One thing the steps cannot give: the form check of a qualify under the first rule judged binding 0 alone against the floor, so an operation whose forms all failed with a
recall note only is printed `form check under the first rule` and needs the form check again (untimed, one binding), not the walk.

Usage: uv run python cross_model_verdict.py forms_pg.json [more files] [--floor 0.95] [--json]
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import cross_model_data as data  # noqa: E402


def operations(doc):
    """{op: record} of a forms file; a wrapper that keeps them under "forms" is read through."""
    if isinstance(doc, dict) and isinstance(doc.get("forms"), dict):
        doc = doc["forms"]
    return {k: v for k, v in doc.items() if isinstance(v, dict) and k.startswith("CM")}


def verdict(op, rec, floor, forms=None):
    """One row: the effort and the verdict of `op` under the mean rule, from `rec["effort"]["steps"]`."""
    eff = rec.get("effort")
    out = {"op": op, "form": rec.get("form"), "form_outcome": rec.get("outcome")}
    if not eff:
        out.update(effort=None, verdict="no vector step", note="no effort record")
        return out
    mode = eff.get("mode")
    if mode == "follows":
        src = (forms or {}).get(eff.get("from"), {})
        base = verdict(eff["from"], src, floor)
        # the effort is inherited; the recall of CM07's own bindings is measured in its timed cell, not here
        out.update(
            effort=base.get("effort"),
            knob=base.get("knob"),
            mode=mode,
            verdict="effort of " + eff["from"],
            note="recall of its own bindings is not in the record",
        )
        return out
    out.update(mode=mode, knob=eff.get("knob"))
    if mode != "ladder":
        out.update(
            effort=None, verdict=mode if mode != "error" else "error", note=eff.get("note") or eff.get("error") or ""
        )
        return out
    steps = eff.get("steps") or []
    hit = next((s for s in steps if s["recall_mean"] >= floor), None)
    if hit is not None:
        out.update(effort=hit["value"], mean=hit["recall_mean"], worst=hit["recall_min"], verdict="answered")
    else:
        best = max(
            steps, key=lambda s: (s["recall_mean"], -s["value"])
        )  # a tie goes to the smaller rung, as in `choose`
        out.update(effort=best["value"], mean=best["recall_mean"], worst=best["recall_min"], verdict="not reached")
    out["was"] = {"effort": eff.get("chosen"), "reached": eff.get("reached")}
    tried = rec.get("tried") or []
    if rec.get("outcome") == "wrong" and tried and all(str(t.get("note", "")).startswith("recall ") for t in tried):
        out["form_check"] = "form check under the first rule"
    return out


def verdict_rows(doc, floor):
    forms = operations(doc)
    return [verdict(op, forms[op], floor, forms) for op in sorted(forms)]


def table(rows):
    head = ("op", "effort", "mean", "worst", "verdict", "was (effort, reached)", "form", "note")
    lines = ["  ".join(head)]
    for r in rows:
        was = r.get("was") or {}
        lines.append(
            "  ".join(
                [
                    r["op"],
                    "-" if r.get("effort") is None else str(r["effort"]),
                    f"{r['mean']:.3f}" if "mean" in r else "-",
                    f"{r['worst']:.2f}" if "worst" in r else "-",
                    r["verdict"],
                    f"{was.get('effort')}, {was.get('reached')}" if was else "-",
                    str(r.get("form_outcome") or "-"),
                    "; ".join(x for x in (r.get("note"), r.get("form_check")) if x) or "-",
                ]
            )
        )
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("files", nargs="+")
    ap.add_argument("--floor", type=float, default=data.RECALL_FLOOR)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    result = {}
    for f in a.files:
        result[f] = verdict_rows(json.load(open(f)), a.floor)
    if a.json:
        print(json.dumps(result, indent=1))
    else:
        for f, rows in result.items():
            print(f"{f} (floor {a.floor}, mean over the bindings)")
            print(table(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
