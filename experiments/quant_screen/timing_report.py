#!/usr/bin/env python3
"""timing_report.py RESULTS_DIR [--plan plan.json] [--out timing.md] [--json timing.json]: the timing tables of the quantization screen (humemai/mmdbbench#106) from the
RESULT lines that run_cell.sh left in RESULTS_DIR/**/*.out. The seconds only: recall stays with report.py. This file is used by the timed kit (benchmark host), not by the CI job.

THE RULES (written before the first timed run; the kit's PREREG.md has the same text)
 1. A timer is the seconds a step took in its own process: build (java layer ArcadeDB and Python layer: load + CREATE INDEX + graph build; jvector: training, graph build and the write
    of the graph and codes), open (the database open, or OnDiskGraphIndex.load), warm-up (the first pass of nq queries after a reopen, which loads the graph), and the seconds of the nq
    queries of one (efSearch, rerank) setting, printed as milliseconds a query.
 2. Every cell runs two replicas, a and b, each a fresh build and a fresh query process (the A/A arm). A table figure is the mean of the two replicas.
 3. A/A validity. For the reference arms of a (layer, dataset) group (ArcadeDB NONE, jvector jv-FP32) the figures build, warm-up, and the milliseconds a query at efSearch 100 (every rerank
    setting of the arm) must satisfy |b / a - 1| <= 0.10 (AA_TIME_LIMIT). A group with a reference arm outside the limit, or without both replicas, is INVALID: the report says so at
    the top, the exit status is 3, and no difference between two arms of that group is read. The open time is printed and is not judged (milliseconds, dominated by the file system).
 4. The noise floor of an arm is its own max |b / a - 1| over the same figures; a difference between two arms below the larger floor is no difference.
 5. Nothing is ranked and nothing is recommended here. A change of a figure, a limit or a reference arm after a published run is a new study.

 6. A replica counts only when each of its processes printed its closing marker (BUILD ok, QUERY ok, JV ok, the lines run_cell.sh checks): rows of a process that stopped before it make the
    replica INCOMPLETE and the report exits 3. A cell counts only when every figure it shows (build, open, warm-up, every query setting) is present in both replicas; a figure of one replica
    is never shown as a mean.
 7. jvector arms (jv-*) build, reopen, warm up and query in ONE JVM (their quantizers and codes live in memory after the build). Their A/A therefore measures an in-process reopen of the
    written graph, not a fresh query process as the ArcadeDB arms do. The tables label them "(in-process reopen)" and a jvector warm-up is not comparable to an ArcadeDB warm-up.
Exit status: 0 all A/A arms valid and every planned cell present; 3 otherwise (the tables are still printed); 2 no rows."""

import argparse
import collections
import glob
import json
import os
import sys

AA_TIME_LIMIT = 0.10
REF_ARMS = ("NONE", "jv-FP32")
JUDGE_EF = 100
MARKERS = ("BUILD ok", "QUERY ok", "JV ok")  # the closing lines run_cell.sh checks


def lay(r):
    return "java" if r["layer"] == "java" else "py-" + r["kind"]


def arm_label(r):
    return ("jv-" + r["arm"]) if r.get("kind") == "jvector" else r["arm"]


def parse(dirpath):
    rows = []
    for f in sorted(glob.glob(os.path.join(dirpath, "**", "*.out"), recursive=True)):
        lines = open(f, errors="replace").read().splitlines()
        done = any(ln.rstrip() in MARKERS for ln in lines)
        for line in lines:
            i = line.find("RESULT {")
            if i >= 0:
                try:
                    r = json.loads(line[i + 7 :])
                except ValueError:
                    continue
                if isinstance(r, dict):
                    r["_done"] = done
                    rows.append(r)
    return rows


def cells(rows):
    out = collections.defaultdict(lambda: {"a": {"q": {}}, "b": {"q": {}}})
    for r in rows:
        if "arm" not in r or "dataset" not in r or r.get("phase") not in ("build", "reopen", "query"):
            continue
        d = out[(lay(r), r["dataset"], arm_label(r))][r.get("rep", "a")]
        ph = r["phase"]
        if not r.get("_done", True):
            d["incomplete"] = True
        if ph == "build":
            if "build_s" in r:
                d["build_s"] = r["build_s"]
            elif "load_s" in r:
                d["build_s"] = r["load_s"] + r["create_index_s"] + r["graph_s"]
        elif ph == "reopen":
            d["open_s"] = r["open_s"]
            if "warmup_s" in r:
                d["warmup_s"] = r["warmup_s"]
        elif "query_s" in r:
            d["q"][(int(r["ef"]), str(r["rerank"]))] = 1000.0 * r["query_s"] / r["nq"]
    return out


def figures(d):
    """The judged figures of one replica: name -> value."""
    f = {}
    for k in ("build_s", "warmup_s"):
        if k in d:
            f[k] = d[k]
    for (ef, rr), ms in d["q"].items():
        if ef == JUDGE_EF:
            f[f"ms@ef{ef}/rr={rr}"] = ms
    return f


def spread(c):
    fa, fb = figures(c["a"]), figures(c["b"])
    keys = sorted(set(fa) & set(fb))
    zero = {
        k for k in keys if fa[k] <= 0
    }  # the producers round: a zero first figure cannot be judged, so it counts as a figure the replicas do not share
    return {k: fb[k] / fa[k] - 1 for k in keys if k not in zero}, (set(fa) ^ set(fb)) | zero


def lacking(d):
    """The judged figures a replica must have and does not."""
    f = figures(d)
    return [k for k in ("build_s", "warmup_s") if k not in f] + (
        [] if any(k.startswith("ms@") for k in f) else [f"ms@ef{JUDGE_EF}"]
    )


def mean(c, get):
    """The mean of the two replicas, or None unless both have the figure."""
    v = [get(c["a"]), get(c["b"])]
    return None if any(x is None for x in v) else sum(v) / 2


def unpaired(c):
    """The figures one replica has and the other lacks."""
    a, b = c["a"], c["b"]
    odd = [k for k in ("build_s", "open_s", "warmup_s") if (k in a) != (k in b)]
    return odd + [f"ms@ef{ef}/rr={rr}" for ef, rr in sorted(set(a["q"]) ^ set(b["q"]))]


def fmt(x, nd=2):
    return "-" if x is None else f"{x:.{nd}f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--plan")
    ap.add_argument("--out")
    ap.add_argument("--json")
    a = ap.parse_args()
    cs = cells(parse(a.results))
    if not cs:
        print("no timing rows", file=sys.stderr)
        return 2
    problems, groups = [], collections.defaultdict(list)
    for (ly, ds, arm), c in cs.items():
        groups[(ly, ds)].append(arm)
    if a.plan:
        for cell in json.load(open(a.plan))["cells"]:
            if (cell["layer"], cell["dataset"], cell["arm"]) not in cs:
                problems.append(f"missing cell {cell['name']}")
    for (ly, ds, arm), c in sorted(cs.items()):
        for rp in ("a", "b"):
            if "build_s" not in c[rp] or not c[rp]["q"]:
                problems.append(f"missing replica {rp} of {ly} {ds} {arm}")
            if c[rp].get("incomplete"):
                problems.append(f"incomplete replica {rp} of {ly} {ds} {arm}: a process printed no closing marker")
        if unpaired(c):
            problems.append(f"unpaired figures of {ly} {ds} {arm}: " + ", ".join(unpaired(c)))
    verdict = {}
    for g, arms in sorted(groups.items()):
        bad = []
        for ref in REF_ARMS:
            if ref not in arms:
                continue
            sp, odd = spread(cs[(*g, ref)])
            if odd or not sp:
                bad.append(f"{ref}: a and b do not have the same figures")
            for rp in ("a", "b"):
                if cs[(*g, ref)][rp].get("incomplete"):
                    bad.append(f"{ref} replica {rp} is incomplete")
                if lacking(cs[(*g, ref)][rp]):
                    bad.append(f"{ref} replica {rp} lacks " + ", ".join(lacking(cs[(*g, ref)][rp])))
            bad += [
                f"{ref} {k}: b/a-1 = {v:+.3f}" for k, v in sp.items() if abs(v) > AA_TIME_LIMIT + 1e-9
            ]  # 1e-9: 11 / 10 - 1 is 0.10000000000000009, and the limit is inclusive
        if not any(r in arms for r in REF_ARMS):
            bad.append("no reference arm")
        verdict[g] = bad
    lines = ["# Quantization screen, timing (humemai/mmdbbench#106)", ""]
    for g, bad in verdict.items():
        if bad:
            lines.append(f"**A/A INVALID** {g[0]} {g[1]}: " + "; ".join(bad))
            problems.append(f"A/A invalid {g}")
    lines += [f"problem: {p}" for p in problems if p.startswith(("missing", "incomplete", "unpaired"))] + [""]
    out = {}
    for g, arms in sorted(groups.items()):
        lines += [
            f"## {g[0]} {g[1]} (A/A {'INVALID' if verdict[g] else 'valid'})",
            "",
            *(
                [
                    "jvector arms query in the JVM that built them: their reopen is in-process, not a fresh process (rule 7).",
                    "",
                ]
                if any(a.startswith("jv-") for a in arms)
                else []
            ),
            "| arm | build s | open s | warm-up s | ms/query ef100 default | rr0 | rr5 | rr10 | noise floor |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for arm in sorted(arms):
            c = cs[(*g, arm)]
            ms = {rr: mean(c, lambda d, rr=rr: d["q"].get((JUDGE_EF, rr))) for rr in ("default", "0", "5", "10")}
            sp, _ = spread(c)
            floor = max((abs(v) for v in sp.values()), default=None)
            lines.append(
                f"| {arm}{' (in-process reopen)' if arm.startswith('jv-') else ''} | {fmt(mean(c, lambda d: d.get('build_s')))} | {fmt(mean(c, lambda d: d.get('open_s')), 3)} | {fmt(mean(c, lambda d: d.get('warmup_s')))} | "
                f"{fmt(ms['default'], 3)} | {fmt(ms['0'], 3)} | {fmt(ms['5'], 3)} | {fmt(ms['10'], 3)} | {fmt(floor, 3)} |"
            )
            out[f"{g[0]}.{g[1]}.{arm}"] = {
                "build_s": mean(c, lambda d: d.get("build_s")),
                "open_s": mean(c, lambda d: d.get("open_s")),
                "warmup_s": mean(c, lambda d: d.get("warmup_s")),
                "ms_ef100": ms,
                "noise_floor": floor,
            }
        lines.append("")
    text = "\n".join(lines) + "\n"
    if a.out:
        open(a.out, "w").write(text)
    if a.json:
        json.dump({"limit": AA_TIME_LIMIT, "cells": out, "problems": problems}, open(a.json, "w"), indent=1)
    print(text)
    return 3 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
