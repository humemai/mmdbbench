#!/usr/bin/env python3
"""report.py RESULTS_DIR [--plan plan.json] [--out report.md] [--json tables.json]: the tables of the quantization screen (humemai/mmdbbench#106) from the RESULT lines
that run_cell.sh left in RESULTS_DIR/**/*.out. Recall and counters only: the seconds in the rows are not read here and no table prints a time.

THE RULES (written before the first run, README.md has the same text)
 1. Recall@10 is against the exact top 10 of prep_data.py, per query (hits / 10). A cell is one (layer, dataset, arm); every cell runs two replicas, `a` and `b`, each a fresh
    build and a fresh query process (the A/A arm). The recall in the tables is the mean of the two replicas.
 2. A/A validity. For every setting (efSearch x rerank) the paired difference of per-query recall, b minus a, has a bootstrap interval (mean +- z standard errors, the
    standard error from 10,000 resamples of the queries, seed 1; z is the two-sided 95 percent normal quantile after a Bonferroni correction over all settings of the reference
    arms of the (layer, dataset) group, so one group has a 5 percent chance of a false alarm, not one per setting). The A/A arm of a (layer, dataset) is VALID when, for its reference arms (ArcadeDB NONE and jvector FP32, which have no training step), at every
    setting the interval contains 0 and |mean difference| <= 0.005, and both replicas exist with the same settings, the same row count and the same query count. Anything else
    is INVALID, and so is a missing reference arm. An INVALID A/A arm means no difference between two arms of that (layer, dataset) is read; the report says so at the top and
    the exit status is 3 when four or more groups are INVALID or the harness failed (rule 2a). A quantized arm's own spread (max |mean difference| over settings) is printed as its noise floor; a difference between two arms below it is no difference.
 3. Matched recall. Targets 0.95 and 0.99. For every arm and every rerank setting, the smallest efSearch of the grid at which BOTH replicas reach the target; "not reached" when
    none does. ef `default` is the engine's own beam (option omitted). No arm is ranked and nothing is recommended here.
 4. Counters: bytes on disk (vector index files, codes, the whole database), heap after a forced GC, peak resident set. They are read once per replica and printed as the mean.
    2a. Exit status of rule 2 (humemai/mmdbbench#704, #738): the per-group rule above is unchanged and so is the headline. The builds of an index are not bit-identical, and over the nine
    scheduled runs of 12-09 to 12-17 a group was INVALID in 7 of 72 group-runs (about 10 percent, not the 5 percent of the interval alone: the 0.005 limit adds its own rate, most on java
    dbpedia768 NONE, 3 of 9 runs). At 10 percent per group, two or more of 8 groups happen in about 19 percent of runs, four or more in about 0.5 percent. So up to three INVALID groups, with nothing else
    wrong, leave the exit status 0 and print one `::warning` annotation per group to stderr. Four or more such groups: 3. A harness failure (a missing planned cell, an incomplete or
    mismatched replica, a missing reference arm): 3. A group that is INVALID in two scheduled runs in a row still fails the run (aa_repeat.py, #718).
Exit status: 0 every planned cell present, no harness failure, and at most three A/A INVALID groups (a warning on stderr for each; the report keeps the A/A INVALID headline); 3 a harness failure or AA_INVALID_GROUPS_FAIL (4) or more A/A INVALID groups (the tables are still printed); 2 no rows."""

import argparse
import collections
import glob
import json
import os
import re
import sys
from statistics import NormalDist

import numpy as np

TARGETS = (0.95, 0.99)
AA_MEAN_LIMIT = 0.005
AA_INVALID_GROUPS_FAIL = 4  # exit 3 when this many (layer, dataset) groups of one run are A/A invalid; fewer is one warning each (humemai/mmdbbench#704, #738)
BOOT, SEED = 10000, 1
REF_ARMS = ("NONE", "jv-FP32")


def lay(r):
    return "java" if r["layer"] == "java" else "py-" + r["kind"]


def arm_label(r):
    return ("jv-" + r["arm"]) if r.get("kind") == "jvector" else r["arm"]


def parse(dirpath):
    rows, bad = [], 0
    for f in sorted(glob.glob(os.path.join(dirpath, "**", "*.out"), recursive=True)):
        for line in open(f, errors="replace"):
            i = line.find("RESULT {")
            if i < 0:
                continue
            try:
                rows.append(json.loads(line[i + 7 :]))
            except ValueError:
                bad += 1
    return rows, bad


def ef_key(e):
    return -1 if e == 0 else e


def rr_key(r):
    return -1 if r == "default" else int(r)


def mean_ci(d, rng, z):
    """mean of d (paired differences) and mean -+ z bootstrap standard errors"""
    n = len(d)
    idx = rng.integers(0, n, size=(BOOT, n))
    se = float(d[idx].mean(1).std(ddof=1))
    return float(d.mean()), float(d.mean()) - z * se, float(d.mean()) + z * se


def over_limit(worst):
    """|mean difference| above the limit; rounded, because 5 of 1,000 queries one hit apart is 0.005 in exact arithmetic and 0.0050000000000000044 in floats"""
    return round(worst, 9) > AA_MEAN_LIMIT


def family_z(m):
    """two-sided normal quantile for a family of m intervals at 5 percent (Bonferroni)"""
    return NormalDist().inv_cdf(1 - 0.05 / (2 * max(m, 1)))


class Cell:
    def __init__(self):
        self.q = {"a": {}, "b": {}}  # rep -> (ef, rerank) -> hits array
        self.mem = {"a": {}, "b": {}}  # rep -> merged counters
        self.nq = {}
        self.n = set()
        self.meta = {}

    def add(self, r):
        rep = r.get("rep", "a")
        ph = r.get("phase")
        self.n.add(r.get("n"))
        if ph == "query":
            self.q[rep][(int(r["ef"]), str(r["rerank"]))] = np.array(r["hits"], dtype=np.float64)
            self.nq[rep] = len(r["hits"])
        elif ph in ("build", "buildfiles", "mem", "engine"):
            self.mem[rep].update({k: v for k, v in r.items() if k not in ("phase",)})
            if ph == "engine" or "wheel" in r or "engine" in r:
                for k in ("wheel", "engine", "jvector"):
                    if k in r:
                        self.meta[k] = r[k]


def build_cells(rows):
    cells = collections.defaultdict(Cell)
    for r in rows:
        if "arm" not in r or "dataset" not in r:
            continue
        cells[(lay(r), r["dataset"], arm_label(r))].add(r)
    return cells


def recall_of(c, key):
    v = [c.q[rep][key].sum() / (10.0 * len(c.q[rep][key])) for rep in ("a", "b") if key in c.q[rep]]
    return sum(v) / len(v) if v else None


def settings(c):
    return sorted(set(c.q["a"]) | set(c.q["b"]), key=lambda k: (rr_key(k[1]), ef_key(k[0])))


def aa(c, rng, z):
    """(rows, problems): per setting (ef, rerank, mean, lo, hi); problems = list of strings"""
    probs = []
    if set(c.q["a"]) != set(c.q["b"]) or not c.q["a"]:
        probs.append("the replicas have different or no settings")
        return [], probs
    if c.nq.get("a") != c.nq.get("b"):
        probs.append("the replicas have different query counts")
    if len(c.n) != 1:
        probs.append("different row counts " + str(sorted(c.n, key=str)))
    out = []
    for k in settings(c):
        d = (c.q["b"][k] - c.q["a"][k]) / 10.0
        m, lo, hi = mean_ci(d, rng, z)
        out.append((k[0], k[1], m, lo, hi))
    return out, probs


def mb(b):
    return "-" if b is None else f"{b / 1048576:.1f}"


def avg(c, key):
    v = [c.mem[r][key] for r in ("a", "b") if isinstance(c.mem[r].get(key), (int, float))]
    return sum(v) / len(v) if v else None


def index_bytes(c):
    out = []
    for r in ("a", "b"):
        f = c.mem[r].get("files")
        if isinstance(f, dict) and f:
            out.append(sum(v for e, v in f.items() if "vec" in e))
        elif isinstance(c.mem[r].get("graph_bytes"), (int, float)):
            out.append(c.mem[r]["graph_bytes"])
    return sum(out) / len(out) if out else None


def fmt(x, nd=3):
    return "-" if x is None else f"{x:.{nd}f}"


def arm_order(a):
    base = {"NONE": 0, "INT8": 1, "BINARY": 2, "PQ": 3, "FP32": 4, "BQ": 6, "NVQ": 7}
    name = re.sub(r"\d+$", "", a.replace("jv-", ""))
    num = int(re.search(r"(\d+)$", a).group(1)) if re.search(r"(\d+)$", a) else 0
    return (a.startswith("jv-"), base.get(name, 9), num)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--plan", help="plan.json from plan.py: the cells that must be present")
    ap.add_argument("--out")
    ap.add_argument("--json")
    a = ap.parse_args()
    rows, bad = parse(a.results)
    if not rows:
        print("no RESULT rows in", a.results, file=sys.stderr)
        return 2
    cells = build_cells(rows)
    rng = np.random.default_rng(SEED)
    L = []
    P = L.append
    status = 0
    missing = []
    if a.plan:
        for c in json.load(open(a.plan))["cells"]:
            if (c["layer"], c["dataset"], c["arm"]) not in cells:
                missing.append((c["layer"], c["dataset"], c["arm"]))
            else:
                cc = cells[(c["layer"], c["dataset"], c["arm"])]
                if not cc.q["a"] or not cc.q["b"]:
                    missing.append((c["layer"], c["dataset"], c["arm"]))
    groups = sorted({(k[0], k[1]) for k in cells})
    aa_status, aa_info, tables = {}, {}, {}
    harness = []  # harness failures: no reference arm, an incomplete or mismatched replica
    aa_stat = set()  # groups invalid by the statistical rule (interval, limit)
    for g in groups:
        reasons = []
        refs = [k for k in cells if k[0] == g[0] and k[1] == g[1] and k[2] in REF_ARMS]
        if not refs:
            reasons.append("no reference arm (NONE or jv-FP32)")
            harness.append(f"{g[0]} {g[1]}: no reference arm")
        zg = family_z(sum(len(settings(cells[k])) for k in refs))
        for k in cells:
            if k[0] != g[0] or k[1] != g[1]:
                continue
            res, probs = aa(cells[k], rng, zg)
            worst = max((abs(m) for _, _, m, _, _ in res), default=None)
            excl = sum(1 for _, _, m, lo, hi in res if lo > 0 or hi < 0)
            aa_info[k] = dict(rows=res, problems=probs, worst=worst, excluding_zero=excl)
            if k[2] in REF_ARMS:
                for p in probs:
                    reasons.append(f"{k[2]}: {p}")
                    harness.append(f"{g[0]} {g[1]} {k[2]}: {p}")
                if res:
                    if over_limit(worst):
                        reasons.append(f"{k[2]}: max |mean difference| {worst:.4f} > {AA_MEAN_LIMIT}")
                        aa_stat.add(g)
                    if excl:
                        reasons.append(f"{k[2]}: {excl} of {len(res)} settings have an interval that excludes 0")
                        aa_stat.add(g)
        aa_status[g] = reasons
    invalid = [g for g in groups if aa_status[g]]
    if harness or missing or len(aa_stat) >= AA_INVALID_GROUPS_FAIL:
        status = 3
    elif aa_stat:
        # stderr: the workflow and run_all.sh send stdout to /dev/null, stderr reaches the job log
        for g in sorted(aa_stat):
            print(f"::warning title=A/A invalid::{g[0]} {g[1]}: " + "; ".join(aa_status[g]), file=sys.stderr)
    P("# Vector quantization screen: recall at matched settings, A/A arm, counters (humemai/mmdbbench#106)")
    P("")
    if invalid:
        P(
            "**A/A INVALID** for "
            + ", ".join(f"{g[0]} {g[1]}" for g in invalid)
            + ". No difference between two arms of those (layer, dataset) groups is read."
        )
        for g in invalid:
            for r in aa_status[g]:
                P(f"- {g[0]} {g[1]}: {r}")
        P("")
    else:
        P(
            "**A/A valid** for every (layer, dataset) group: both replicas of every reference arm agree within "
            + f"{AA_MEAN_LIMIT} and the intervals contain 0 (rule 2)."
        )
        P("")
    if missing:
        P("**MISSING cells** (planned, no usable rows): " + ", ".join(" ".join(m) for m in missing))
        P("")
    pins = collections.defaultdict(set)
    for k, c in cells.items():
        for key in ("wheel", "engine", "jvector"):
            if c.meta.get(key):
                pins[(k[0], key)].add(str(c.meta[key]))
    P("Pins: " + "; ".join(f"{ln} {key} {', '.join(sorted(v))}" for (ln, key), v in sorted(pins.items())))
    P("")
    metas = []
    for f in sorted(glob.glob(os.path.join(a.results, "**", "meta*.json"), recursive=True)):
        try:
            m = json.load(open(f))
        except ValueError:
            continue
        if isinstance(m, dict) and "dataset" in m and "sha256" in m:
            metas.append(m)
    if metas:
        P("Data (sha256 of the arrays the cells read; the truth file is recorded, not pinned):")
        P("")
        P("| dataset | rows | queries | dim | similarity | base.npy | q.npy | gt.npy | source |")
        P("|---|---|---|---|---|---|---|---|---|")
        for m in {m["dataset"]: m for m in metas}.values():
            sh = m["sha256"]
            P(
                f"| {m['dataset']} | {m['n']} | {m['nq']} | {m['dim']} | {m['similarity']} | {sh['base.npy'][:12]} | {sh['q.npy'][:12]} | {sh['gt.npy'][:12]} | {m.get('source', '')} |"
            )
        P("")
    P(
        "Recall@10 against the exact top 10; every cell is two independent builds (a, b), the tables show their mean. Counters only, no timing. NVQ and BQ exist only as jvector arms in the java layer (the engine's SQL takes NONE, INT8, BINARY and PRODUCT). `rerank` is the per-query option (`default` = option omitted; jvector arms: the re-rank multiple of k)."
    )
    P("")
    for ds in sorted({g[1] for g in groups}):
        P(f"## {ds}")
        P("")
        for ly in ("java", "py-jvm", "py-native"):
            if (ly, ds) not in aa_status:
                continue
            ks = sorted([k for k in cells if k[0] == ly and k[1] == ds], key=lambda k: arm_order(k[2]))
            efs = sorted({s[0] for k in ks for s in settings(cells[k])}, key=ef_key)
            P(f"### {ly}: recall@10 by efSearch (mean of two builds)")
            P("")
            P("| arm | rerank | " + " | ".join("default" if e == 0 else str(e) for e in efs) + " | noise floor |")
            P("|---|---|" + "---|" * (len(efs) + 1))
            for k in ks:
                c = cells[k]
                rrs = sorted({s[1] for s in settings(c)}, key=rr_key)
                for rr in rrs:
                    vals = [recall_of(c, (e, rr)) for e in efs]
                    P(f"| {k[2]} | {rr} | " + " | ".join(fmt(v) for v in vals) + f" | {fmt(aa_info[k]['worst'], 4)} |")
            P("")
            P(f"### {ly}: matched recall, smallest efSearch at which both builds reach the target")
            P("")
            P("| arm | rerank | " + " | ".join(f"recall >= {t}" for t in TARGETS) + " |")
            P("|---|---|" + "---|" * len(TARGETS))
            for k in ks:
                c = cells[k]
                rrs = sorted({s[1] for s in settings(c)}, key=rr_key)
                for rr in rrs:
                    outs = []
                    for t in TARGETS:
                        hit = None
                        for e in efs:
                            kk = (e, rr)
                            if (
                                kk in c.q["a"]
                                and kk in c.q["b"]
                                and all(c.q[r][kk].sum() / (10.0 * len(c.q[r][kk])) >= t for r in ("a", "b"))
                            ):
                                hit = e
                                break
                        outs.append("not reached" if hit is None else ("default" if hit == 0 else str(hit)))
                    P(f"| {k[2]} | {rr} | " + " | ".join(outs) + " |")
            P("")
            P(f"### {ly}: counters (MiB, mean of two builds)")
            P("")
            P("| arm | vector index files | codes (jvector) | whole database | heap after GC | peak resident set |")
            P("|---|---|---|---|---|---|")
            for k in ks:
                c = cells[k]
                db = avg(c, "db_bytes")
                heap = avg(c, "heap_used_gc_mb")
                P(
                    f"| {k[2]} | {mb(index_bytes(c))} | {mb(avg(c, 'codes_bytes'))} | {mb(db)} | {'-' if heap is None else f'{heap:.0f}'} | {'-' if avg(c, 'vmhwm_mb') is None else f'{avg(c, "vmhwm_mb"):.0f}'} |"
                )
            P("")
            P(
                f"### {ly}: A/A arm, paired per-query recall difference b minus a (mean, interval at a family-wise 95%) at the settings with the largest |mean|"
            )
            P("")
            P(
                "| arm | settings | max abs mean | settings whose interval excludes 0 | worst setting (ef, rerank): mean [lo, hi] | role |"
            )
            P("|---|---|---|---|---|---|")
            for k in ks:
                inf = aa_info[k]
                if not inf["rows"]:
                    P(f"| {k[2]} | 0 | - | - | {'; '.join(inf['problems'])} | |")
                    continue
                w = max(inf["rows"], key=lambda r: abs(r[2]))
                P(
                    f"| {k[2]} | {len(inf['rows'])} | {inf['worst']:.4f} | {inf['excluding_zero']} | ({'default' if w[0] == 0 else w[0]}, {w[1]}): {w[2]:+.4f} [{w[3]:+.4f}, {w[4]:+.4f}] | {'reference (gates validity)' if k[2] in REF_ARMS else 'noise floor'} |"
                )
            P("")
        pairs = []
        for ly in ("java", "py-jvm", "py-native"):
            ref, jv = cells.get((ly, ds, "NONE")), cells.get((ly, ds, "jv-FP32"))
            if ref and jv:
                common = sorted(set(settings(ref)) & set(settings(jv)))
                if common:
                    d = max(abs(recall_of(ref, k) - recall_of(jv, k)) for k in common)
                    pairs.append((f"{ly}: ArcadeDB NONE vs standalone jvector FP32 (same graph settings)", d))
        for ka, kb in (("java", "py-jvm"), ("py-jvm", "py-native")):
            ra, rb = cells.get((ka, ds, "NONE")), cells.get((kb, ds, "NONE"))
            if ra and rb:
                common = sorted(set(settings(ra)) & set(settings(rb)))
                if common:
                    pairs.append((f"NONE, {ka} vs {kb}", max(abs(recall_of(ra, k) - recall_of(rb, k)) for k in common)))
        if pairs:
            P(f"### {ds}: harness checks (max |recall difference| over the shared settings; information, not a gate)")
            P("")
            P("| pair | max abs difference |")
            P("|---|---|")
            for name, d in pairs:
                P(f"| {name} | {d:.4f} |")
            P("")
    text = "\n".join(L) + "\n"
    if a.out:
        open(a.out, "w").write(text)
    print(text)
    if a.json:
        tables["status"] = status
        tables["aa_invalid"] = [list(g) for g in invalid]
        tables["missing"] = [list(m) for m in missing]
        tables["bad_lines"] = bad
        tables["cells"] = {
            "|".join(k): dict(
                recall={f"{s[0]}|{s[1]}": recall_of(c, s) for s in settings(c)}, aa_worst=aa_info[k]["worst"]
            )
            for k, c in cells.items()
        }
        json.dump(tables, open(a.json, "w"), indent=1)
    if bad:
        print(f"{bad} unreadable RESULT lines", file=sys.stderr)
    return status


if __name__ == "__main__":
    sys.exit(main())
