#!/usr/bin/env python3
"""own-vector-t21-warm-control-20261108.py: scores rule T21 (warm-up control of the tier p99 inflation) from the result files.

Run:  uv run --no-project python -I own-vector-t21-warm-control-20261108.py     (prints markdown on stdout, writes nothing, starts nothing)

Reads, never writes: results/mixed.jsonl of the own-vector-20261107 experiment (rows tagged own-vector-20261107-fix6 = cold, own-vector-20261107-fix6w = warm), the per-run trace files named
in the rows (trace_path), the GC logs (gclog_path), the queue markers, PREREGISTRATION.md (the rule text is quoted from it) and the two generated reports logs/tier-p99-<ds>-report.md and
logs/tier-p99-warm-<ds>-report.md (only to cross-check). Ratios, percentiles, slow-query shares, validity and the verdict are computed here from the rows and traces, using the rule's own
definitions (a query is slow when it is above 2x the quiet p99 of its own run; turns 0 to 29 are the first 10 percent; percentile = sorted[ceil(p * n) - 1], the harness' definition).
The one piece of shared code is the GC-log parser and clock calibration of tier_p99_report.py (parse_gclog, calibrate, marks_of), used for the GC-log validity check only."""
import json
import math
import os
import re
import statistics
import sys

sys.dont_write_bytecode = True  # an import must not write a __pycache__ file into the study
BENCH = "$REPOS/humemai/arcadedb-embedded-python/.notes/bench"
STUDY = BENCH + "/repros/own-vector-20261107"
RESULTS = "$BUILD_SCRATCH/own-vector-20261107/results/mixed.jsonl"
MARKERS = "$BUILD_SCRATCH/measure-queue"
sys.path.insert(0, STUDY + "/src/harness")  # python -I leaves the script's directory off the path
import tier_p99_report as P  # noqa: E402  (GC log parser and clock calibration only)

TAG_COLD, TAG_WARM = "own-vector-20261107-fix6", "own-vector-20261107-fix6w"
# T21 rerun of c2t500-warm (t21-rerun/run_rerun.sh): its own results file and tag, so the first five runs are never overwritten
RERUN_RESULTS = "$BUILD_SCRATCH/own-vector-20261107/results-t21-rerun-c2t500/mixed.jsonl"
TAG_RERUN = "own-vector-20261107-fix6w-c2t500-rerun"
RERUN_FRAC = 0.8  # PROPOSAL, not in the rule: the rule's 4 of 5 scaled to 10 runs (8 of 10). Pre-register it BEFORE the queue line starts.
TURNS, IPT, QN = 300, 20, 3000
FIRST10 = TURNS // 10  # turns 0 to 29
WARM_TURNS = 150
SHARE_LIMIT = 0.40
DATASETS = ["sift128", "dbpedia768"]
# arm -> (ctor string of the row, knobs that must be in force (cfg_ columns), expected segments at the start of the cold loop or None)
ARMS = {
    "c2t2000": ("maxSegments=2,mergeFan=2", {"maxSegments": 2, "mergeFan": 2, "tailLimit": 2000}, 2),
    "c2t500": ("maxSegments=2,mergeFan=2,tailLimit=500", {"maxSegments": 2, "mergeFan": 2, "tailLimit": 500}, 2),
    "c8t2000": ("", {"maxSegments": 8, "mergeFan": 4, "tailLimit": 2000}, None),
    "c8t500": ("tailLimit=500", {"maxSegments": 8, "mergeFan": 4, "tailLimit": 500}, None),
}
DECIDING = ["c2t2000", "c2t500"]
QUEUE = [
    ("ownvec-sift128-tier-p99", "sift128", TAG_COLD),
    ("ownvec-dbpedia768-tier-p99", "dbpedia768", TAG_COLD),
    ("ownvec-tier-p99-warm-test", None, None),
    ("ownvec-sift128-tier-p99-warm", "sift128", TAG_WARM),
    ("ownvec-dbpedia768-tier-p99-warm", "dbpedia768", TAG_WARM),
]


# ---------------------------------------------------------------------------------------------- files
def load_rows(ds, tag, path=None):
    best, n, keys = {}, 0, set()
    for line in open(path or RESULTS, encoding="utf-8"):
        if not line.startswith("{"):
            continue
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("cmd") == "mixed" and r.get("harness") == tag and r.get("dataset") == ds and r.get("p99_mode") == 1:
            n += 1
            best[(r["arm"], r["rep"])] = r  # the latest row of an (arm, rep) wins
            keys.update(r.keys())
    return best, n, keys


def read_trace(path):
    ph = {"pre": [], "loop": [], "post": []}
    for line in open(path, encoding="utf-8"):
        if line.startswith("Q,"):
            p = line.rstrip("\n").split(",")
            ph[p[1]].append((int(p[3]), int(p[6])))  # turn, duration in ns
    return ph


def pct(s, p):
    return s[max(0, math.ceil(p * len(s)) - 1)]


def med(x):
    return statistics.median(x) if x else None


def f(x, d=1):
    return "n/a" if x is None else ("%." + str(d) + "f") % x


# ---------------------------------------------------------------------------------------------- one run
def analyse_run(base, warm, row):
    ctor, knobs, seg = ARMS[base]
    bad, a = [], None
    try:
        tr = read_trace(row["trace_path"])
        pre = sorted(d for _, d in tr["pre"])
        loop = tr["loop"]
        ld = sorted(d for _, d in loop)
        for k, n in (("pre", QN), ("loop", TURNS * 4), ("post", QN)):
            if len(tr[k]) != n:
                bad.append("trace %s has %d lines" % (k, len(tr[k])))
        per_turn = {}
        for t, _ in loop:
            per_turn[t] = per_turn.get(t, 0) + 1
        if per_turn != {t: 4 for t in range(TURNS)}:
            bad.append("loop trace is not 4 queries in each of turns 0 to %d" % (TURNS - 1))
        if row.get("tier_failures") != 0:
            bad.append("tier_failures %s" % row.get("tier_failures"))
        if row.get("quiet_pre_n") != QN:
            bad.append("quiet_pre_n %s" % row.get("quiet_pre_n"))
        if row.get("cpus") != 4:
            bad.append("cpus %s" % row.get("cpus"))
        if row.get("loop_adds") != TURNS * IPT:
            bad.append("loop_adds %s" % row.get("loop_adds"))
        if row.get("fresh_hit_rate") != 1.0:
            bad.append("fresh_hit_rate %s" % row.get("fresh_hit_rate"))
        if row.get("ctor") != ctor:
            bad.append("ctor %r, expected %r" % (row.get("ctor"), ctor))
        for k, v in knobs.items():
            if row.get("cfg_" + k) != v:
                bad.append("cfg_%s %s, expected %s" % (k, row.get("cfg_" + k), v))
        if not warm and seg is not None and row.get("tier_start_segments") != seg:
            bad.append("tier_start_segments %s" % row.get("tier_start_segments"))  # dropped for the warmed arms by rule T21
        if warm:
            for col, want in (("warm_turns", WARM_TURNS), ("warm_inserts", WARM_TURNS * IPT), ("warm_queries", WARM_TURNS * 4)):
                if row.get(col) != want:
                    bad.append("%s %s" % (col, row.get(col)))
            ls, fs = row.get("loop_start_size"), row.get("final_size")
            if not isinstance(ls, (int, float)) or not isinstance(fs, (int, float)) or fs - ls != TURNS * IPT:
                bad.append("final_size %s minus loop_start_size %s is not %d" % (fs, ls, TURNS * IPT))
        gp = row.get("gclog_path")
        if not gp or not os.path.exists(gp):
            bad.append("no GC log")
        else:
            cal = P.calibrate(P.marks_of(row), P.parse_gclog(gp))
            if cal is None or cal[1] < 0:
                bad.append("GC log clock calibration inconsistent")
        q50, q99 = pct(pre, 0.5), pct(pre, 0.99)
        slow = [t for t, d in loop if d > 2.0 * q99]
        first = sum(1 for t in slow if t < FIRST10)
        a = {
            "ratio": pct(ld, 0.99) / q99, "q50": q50 / 1000.0, "q99": q99 / 1000.0, "l50": pct(ld, 0.5) / 1000.0, "l99": pct(ld, 0.99) / 1000.0,
            "l999": pct(ld, 0.999) / 1000.0, "lmax": ld[-1] / 1000.0, "n_slow": len(slow), "share": (first / len(slow)) if slow else None,
            "row_match": abs(q99 / 1000.0 - row["quiet_pre_p99_us"]) <= 0.002 and abs(pct(ld, 0.99) / 1000.0 - row["q_p99_us"]) <= 0.002,
        }
    except (OSError, KeyError, ValueError, IndexError) as e:
        bad.append("unreadable: %r" % (e,))
    return {"rep": row.get("rep"), "bad": bad, "a": a}


def status(ratios):
    n = len(ratios)
    if n < 5:
        return "short"
    up = sum(1 for r in ratios if r > 2.0)
    return "above" if up >= 4 else "below" if n - up >= 4 else "split"


def summarise(runs):
    ok = [r for r in runs if not r["bad"]]
    ratios = [r["a"]["ratio"] for r in ok]
    shares = [r["a"]["share"] for r in ok if r["a"]["share"] is not None]
    S = {"n": len(runs), "valid": len(ok), "ratios": ratios, "status": status(ratios), "up": sum(1 for x in ratios if x > 2.0), "runs": runs,
         "slow": sum(r["a"]["n_slow"] for r in ok), "share": med(shares), "share_runs": len(shares), "match": sum(1 for r in runs if r["a"] and r["a"]["row_match"])}
    for k in ("q50", "l50", "q99", "l99", "l999", "lmax"):
        S[k] = med([r["a"][k] for r in ok])
    S["median_ratio"] = med(ratios)
    return S


def share_txt(S):
    return "none (no slow query)" if S["share"] is None else "%.0f%% (%d run%s)" % (100 * S["share"], S["share_runs"], "" if S["share_runs"] == 1 else "s")


# ---------------------------------------------------------------------------------------------- the rule
def t21(SC, SW):
    """(state, lines) with the rule's own order: applicability, 5 valid runs in each deciding warmed arm, condition (1) and (2), refuted otherwise (weak when a deciding arm is split)"""
    L = []
    app = []
    for a in DECIDING:
        c = SC[a]
        app.append("%s %s (%d of %d valid runs, %d above 2.0x)" % (a, c["status"], c["valid"], c["n"], c["up"]))
    applies = all(SC[a]["valid"] == 5 and SC[a]["status"] == "above" for a in DECIDING)
    L.append("- applies (unwarmed c2t2000 and c2t500 both `above` with 5 valid runs): %s; %s" % ("yes" if applies else "NO", "; ".join(app)))
    for a in DECIDING:
        w = SW[a + "-warm"]
        c1 = w["status"] == "below"
        c2 = w["share"] is None or w["share"] < SHARE_LIMIT
        L.append("- %s-warm: %d valid of %d; ratios %s; %d of %d above 2.0x, status %s, condition (1) %s; slow in first 10%% of turns %s, condition (2) %s" % (
            a, w["valid"], w["n"], " ".join("%.2f" % x for x in w["ratios"]), w["up"], w["valid"], w["status"], "met" if c1 else "NOT met", share_txt(w), "met" if c2 else "NOT met"))
    rule = [l for l in open(STUDY + "/PREREGISTRATION.md", encoding="utf-8").read().splitlines()]
    holds = next(l for l in rule if l.startswith("- T21 holds:"))
    refuted = next(l for l in rule if l.startswith("- T21 is refuted:"))
    if not applies:
        return "na", L + ["- verdict by the rule: na (T21 does not apply to this dataset; the rule gives no verdict and no pre-registered conclusion)"]
    if any(SW[a + "-warm"]["valid"] < 5 for a in DECIDING):
        return "none", L + ["- verdict by the rule: none (fewer than 5 valid runs in a deciding warmed arm)"]
    ok = all(SW[a + "-warm"]["status"] == "below" and (SW[a + "-warm"]["share"] is None or SW[a + "-warm"]["share"] < SHARE_LIMIT) for a in DECIDING)
    weak = [a + "-warm" for a in DECIDING if SW[a + "-warm"]["status"] == "split"]
    if ok:
        return "holds", L + ["- verdict by the rule: holds", "- pre-registered conclusion: " + holds[2:]]
    return "refuted", L + ["- verdict by the rule: refuted%s" % ("; the refutation is weak (the rule's word): %s is split, rerun it with 10 or more runs" % ", ".join(weak) if weak else ""), "- pre-registered conclusion: " + refuted[2:]]


def reruns(SW):
    out = []
    for a in ("c2t2000-warm", "c2t500-warm", "c8t2000-warm", "c8t500-warm"):
        w, why = SW[a], []
        if w["status"] in ("split", "short"):
            why.append("status " + w["status"])
        if w["median_ratio"] is not None and 1.5 <= w["median_ratio"] <= 2.5:
            why.append("median ratio %.2f is in 1.5 to 2.5" % w["median_ratio"])
        if a == "c8t2000-warm":
            why.append("always")
        if a.startswith("c2") and (w["valid"] - w["up"]) in (3, 4):
            why.append("%d of %d at or under 2.0x (within one run)" % (w["valid"] - w["up"], w["valid"]))
        if a.startswith("c2") and w["share"] is not None and 0.30 <= w["share"] <= 0.50:
            why.append("share %.0f%% is in 30 to 50%%" % (100 * w["share"]))
        if why:
            out.append("%s (%s)" % (a, "; ".join(why)))
    return out


def rerun_status(ratios):
    """status of a rerun of 10 or more runs: the rule's 4 of 5 scaled by RERUN_FRAC (status() above is only right for 5 runs: at 10 runs 5 above and 5 below both pass its 'at least 4')"""
    n = len(ratios)
    if n < 10:
        return "short"
    need = math.ceil(RERUN_FRAC * n)
    up = sum(1 for r in ratios if r > 2.0)
    return "above" if up >= need else "below" if n - up >= need else "split"


def rerun_section(S):
    best, n, _ = load_rows("sift128", TAG_RERUN, RERUN_RESULTS)
    runs = [analyse_run("c2t500", True, row) for (a, _rep), row in sorted(best.items(), key=lambda kv: kv[0][1]) if a == "c2t500-warm"]
    first, R = S[("sift128", "c2t500-warm")], summarise(runs)
    out = ["", "### T21 rerun of sift128 c2t500-warm (%d rows tagged %s; cutoff at 10 runs: %d on one side, a PROPOSAL, see t21-rerun/README.md)" % (n, TAG_RERUN, math.ceil(RERUN_FRAC * 10)),
           "| runs | valid | ratio per run | median ratio | runs above 2.0x | status at the cutoff | slow in first 10% of turns |", "|---|---|---|---|---|---|---|"]
    for lab, x in (("first 5 runs (fix6w)", first), ("rerun, fresh JVMs", R), ("pooled, first 5 plus rerun", summarise(first["runs"] + runs))):
        out.append("| %s | %d of %d | %s | %s | %d | %s | %s |" % (lab, x["valid"], x["n"], " ".join("%.2f" % r for r in x["ratios"]), f(x["median_ratio"], 2), x["up"], rerun_status(x["ratios"]), share_txt(x)))
    voids = ["r%s: %s" % (r["rep"], "; ".join(r["bad"])) for r in runs if r["bad"]]
    w0 = S[("sift128", "c2t2000-warm")]
    c1, c2 = rerun_status(R["ratios"]) == "below", R["share"] is None or R["share"] < SHARE_LIMIT
    other = w0["status"] == "below" and (w0["share"] is None or w0["share"] < SHARE_LIMIT)
    out.append("- void runs in the rerun: %s; c2t2000-warm (first 5 runs, unchanged): conditions %s" % (" / ".join(voids) or "none", "met" if other else "NOT met"))
    if R["valid"] < 10:
        v = "none (fewer than 10 valid runs in the rerun)"
    elif c1 and c2 and other:
        v = "holds (the rerun replaces the split c2t500-warm of the first five; conditions (1) and (2) met in both deciding arms)"
    else:
        v = "refuted, %s (rerun status %s, condition (1) %s, condition (2) %s)" % ("still weak" if rerun_status(R["ratios"]) == "split" else "no longer weak", rerun_status(R["ratios"]), "met" if c1 else "NOT met", "met" if c2 else "NOT met")
    out.append("- verdict by the rule with the rerun alone (the rule does not say whether the first five count; the pooled row is description only): " + v)
    return out


def parse_report(path):
    out, verdict = {}, None
    for line in open(path, encoding="utf-8"):
        c = [x.strip() for x in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(c) >= 7 and re.fullmatch(r"\d+ of \d+", c[2]):
            out[c[0]] = (c[3], c[4], c[5], c[6])  # ratios, median, runs above, status
        m = re.match(r"- verdict: (\w+)", line)
        if m:
            verdict = m.group(1)
    return out, verdict


# ---------------------------------------------------------------------------------------------- main
def main():
    out = []
    pre = open(STUDY + "/PREREGISTRATION.md", encoding="utf-8").read().splitlines()
    i = next(k for k, l in enumerate(pre) if l.startswith("### Rule T21"))
    body = []
    for l in pre[i + 1:]:
        if l.startswith("<a id="):
            break
        if l.strip():
            body.append(l)
    quote = [body[0]] + [l for l in body if l.startswith("- Claim:") or l.startswith("- Otherwise")]
    assert len(quote) == 3, quote
    out += ["### Rule T21 as written (PREREGISTRATION.md, quoted by this script; the cap-8 bullet and the rerun bullet are applied below)"] + ["> " + l for l in quote] + [""]

    data, recall_keys = {}, set()
    for ds in DATASETS:
        for tag in (TAG_COLD, TAG_WARM):
            data[(ds, tag)] = load_rows(ds, tag)
            recall_keys |= {k for k in data[(ds, tag)][2] if "recall" in k.lower()}
    out += ["### Provenance (queue markers, rows of mixed.jsonl)", "| queue line | marker | rows | distinct (arm, rep) | arms with 5 reps | first and last row |", "|---|---|---|---|---|---|"]
    for name, ds, tag in QUEUE:
        mk = []
        for ext in (".done", ".fail"):
            p = "%s/%s%s" % (MARKERS, name, ext)
            if os.path.exists(p):
                mk.append("%s %s" % (ext, open(p).read().strip()))
        if ds is None:
            out.append("| %s | %s | n/a | n/a | n/a | n/a |" % (name, "; ".join(mk) or "none"))
            continue
        best, n, _ = data[(ds, tag)]
        arms = {}
        for (a, _r) in best:
            arms[a] = arms.get(a, 0) + 1
        ts = sorted(r["ts"] for r in best.values())
        out.append("| %s | %s | %d (%s) | %d | %d of %d | %s to %s |" % (name, "; ".join(mk) or "none", n, tag.replace("own-vector-20261107-", ""), len(best), sum(1 for v in arms.values() if v == 5), len(arms), ts[0][:16].replace("T", " "), ts[-1][:16].replace("T", " ")))
    out += ["", "- columns of the analysed rows containing `recall`: %s" % (", ".join(sorted(recall_keys)) or "none")]

    S = {}  # (ds, arm name) -> summary
    for ds in DATASETS:
        for tag, warm in ((TAG_COLD, False), (TAG_WARM, True)):
            best = data[(ds, tag)][0]
            for base in ARMS:
                name = base + ("-warm" if warm else "")
                runs = [analyse_run(base, warm, row) for (a, _rep), row in sorted(best.items(), key=lambda kv: kv[0][1]) if a == name]
                S[(ds, name)] = summarise(runs)

    out += ["", "### Validity (a run is VOID and left out of every verdict when a check of the rule fails)"]
    for ds in DATASETS:
        grp = {}
        for suf in ("", "-warm"):
            grp[suf] = [(b + suf, r) for b in ARMS for r in S[(ds, b + suf)]["runs"]]
        allruns = grp[""] + grp["-warm"]
        voids = ["%s r%s: %s" % (nm, r["rep"], "; ".join(r["bad"])) for nm, r in allruns if r["bad"]]
        out.append("- %s: valid runs %d of %d cold (4 arms), %d of %d warm (4 arms); void runs: %s; trace-derived p99s equal the row columns in %d of %d runs" % (
            ds, sum(1 for _, r in grp[""] if not r["bad"]), len(grp[""]), sum(1 for _, r in grp["-warm"] if not r["bad"]), len(grp["-warm"]), " / ".join(voids) or "none",
            sum(1 for _, r in allruns if r["a"] and r["a"]["row_match"]), len(allruns)))

    for ds in DATASETS:
        out += ["", "### %s: ratio = loop p99 over the quiet p99 of the same JVM; medians are over valid runs; times in us" % ds,
                "| arm | valid | ratio per run | median ratio | runs above 2.0x | status | quiet p50 | loop p50 | quiet p99 | loop p99 | loop p99.9 | loop max | slow queries | slow in first 10% of turns |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for base in ARMS:
            for suf in ("", "-warm"):
                s = S[(ds, base + suf)]
                out.append("| %s | %d of %d | %s | %s | %d | %s | %s | %s | %s | %s | %s | %s | %d | %s |" % (
                    base + suf, s["valid"], s["n"], " ".join("%.2f" % x for x in s["ratios"]), f(s["median_ratio"], 2), s["up"], s["status"], f(s["q50"]), f(s["l50"]), f(s["q99"]), f(s["l99"]), f(s["l999"]), f(s["lmax"]), s["slow"], share_txt(s)))

    out += ["", "### T21 applied mechanically"]
    verdicts = {}
    for ds in DATASETS:
        SC = {a: S[(ds, a)] for a in DECIDING}
        SW = {b + "-warm": S[(ds, b + "-warm")] for b in ARMS}
        state, lines = t21(SC, SW)
        verdicts[ds] = state
        rr = reruns(SW)
        out += ["", "**%s**" % ds] + lines + ["- reruns with 10 or more runs by the rule's triggers: %s" % ("; ".join(rr) or "none")]

    out += ["", "### Cross-check against the generated reports (same arms, same ratios, same statuses)", "| dataset | 8 arms equal to tier-p99-warm report | 4 cold arms equal to tier-p99 report | T21 verdict here | T21 verdict in report |", "|---|---|---|---|---|"]
    for ds in DATASETS:
        wrep, wverdict = parse_report("%s/logs/tier-p99-warm-%s-report.md" % (STUDY, ds))
        crep, _ = parse_report("%s/logs/tier-p99-%s-report.md" % (STUDY, ds))

        def eq(rep, names):
            k = 0
            for nm in names:
                s = S[(ds, nm)]
                mine = (" ".join("%.2f" % x for x in s["ratios"]), f(s["median_ratio"], 2), str(s["up"]), s["status"])
                k += 1 if rep.get(nm) == mine else 0
            return "%d of %d" % (k, len(names))
        allnames = [b + suf for b in ARMS for suf in ("", "-warm")]
        out.append("| %s | %s | %s | %s | %s |" % (ds, eq(wrep, allnames), eq(crep, list(ARMS)), verdicts[ds], wverdict))
    if os.path.exists(RERUN_RESULTS):
        out += rerun_section(S)
    print("\n".join(out))


if __name__ == "__main__":
    main()
