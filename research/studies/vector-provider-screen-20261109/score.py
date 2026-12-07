#!/usr/bin/env python3
"""REMOVE WHEN: the study (README.md in this folder) is scored and its verdict is folded into DECISIONS #300.
score.py: reads results/cells/*.json of run.sh, classifies every cell, prints the table per (dimension, arm) and the verdict of the decision rule of README.md.
usage: python -I score.py --results DIR [--smoke]      python -I score.py --selftest
SCREEN: no figure printed here is a speed claim; the medians feed the rule only.
Cell classes: OK (valid), VOID (cpus or runtime_cpus not 4, foreign load, no tree, no provider read-back, no index_s or recall), FAILED (error, killed without a time limit), WRONG_PROVIDER (the provider class is not the arm's),
CENSORED (killed by the time limit: index_s is only known to be above the limit), UNAVAILABLE (SKIPPED_NO_MODULE or PROVIDER_REFUSED: the arm does not exist in that image).
Arm at a dimension: INVALID when it has too few OK cells or its median recall differs from the J-dflt median recall by more than 0.01; excluded from both rules."""
import argparse
import glob
import json
import os
import statistics
import sys
import shutil
import tempfile

ARMS = ("N-dflt", "N-scalar", "N-panama", "J-dflt", "J-scalar")
LIMIT = {"N-panama": 600, "other": 1800}
LIMIT_SMOKE = {"N-panama": 300, "other": 600}
RECALL_TOL = 0.01
FASTER = 0.75      # at least 25 percent faster
WITHIN = 1.5       # within 1.5 times of the JVM default
HEAD = "SCREEN (untimed lane): no figure here is a speed claim; the medians feed the decision rule only."


def parse_label(label):
    """'N-dflt-d96-r2' -> ('N-dflt', 96); the arm names themselves contain '-d', so split from the right."""
    arm, rest = label.rsplit("-d", 1)
    return arm, int(rest.split("-r")[0])


def read_cell(path):
    label = os.path.basename(path)[:-5]
    base = path[:-5]
    c = json.load(open(path))
    c["label"] = label
    rc = None
    try:
        t = open(base + ".wrap.txt").read().strip()
        rc = int(t.split("=")[1])
    except (OSError, ValueError, IndexError):
        pass
    c["rc"] = rc
    try:
        c["foreign"] = open(base + ".foreign.txt").read().strip()
    except OSError:
        c["foreign"] = ""
    return c


def classify(c, smoke):
    """-> (class, reason)"""
    st = c.get("status")
    lim = (LIMIT_SMOKE if smoke else LIMIT)["N-panama" if c.get("arm") == "N-panama" else "other"]
    if st == "RUNNING":
        if c["rc"] in (124, 137):
            return "CENSORED", f"killed by the {lim} s limit"
        return "FAILED", f"no final record (rc {c['rc']})"
    if st in ("SKIPPED_NO_MODULE", "PROVIDER_REFUSED"):
        return "UNAVAILABLE", st + ": " + "; ".join(c.get("problems", []))[:120]
    if st == "WRONG_PROVIDER":
        return "WRONG_PROVIDER", "; ".join(c.get("problems", []))[:160]
    if st != "OK":
        return "FAILED", "; ".join(c.get("problems", []))[:160] or str(st)
    why = []
    if c.get("cpus") != 4:
        why.append(f"cpus {c.get('cpus')}")
    if c.get("runtime_cpus") != 4:
        why.append(f"runtime_cpus {c.get('runtime_cpus')}")
    if c.get("foreign"):
        why.append("foreign load: " + c["foreign"][:60])
    if not c.get("tree_ok"):
        why.append("wheel tree not in use")
    if not c.get("provider_class"):
        why.append("no provider read-back")
    if c.get("index_s") is None or c.get("recall") is None:
        why.append("no index_s or recall")
    if c.get("rc") != 0:
        why.append(f"rc {c.get('rc')}")
    if why:
        return "VOID", "; ".join(why)
    return "OK", ""


def med(xs):
    return statistics.median(xs) if xs else None


def fmt(x, d=2):
    return "-" if x is None else f"{x:.{d}f}"


def analyse(results, smoke=False):
    cells = [read_cell(p) for p in sorted(glob.glob(os.path.join(results, "cells", "*.json")))]
    skipped = {}
    for p in glob.glob(os.path.join(results, "cells", "*.skipped.txt")):
        lab = os.path.basename(p)[:-len(".skipped.txt")]
        arm, dim = parse_label(lab)
        skipped[(dim, arm)] = skipped.get((dim, arm), 0) + 1
    out = [HEAD, ""]
    counts = {"OK": 0, "VOID": 0, "FAILED": 0, "WRONG_PROVIDER": 0, "CENSORED": 0, "UNAVAILABLE": 0}
    by = {}
    for c in cells:
        cl, why = classify(c, smoke)
        c["cls"], c["why"] = cl, why
        counts[cl] += 1
        by.setdefault((c["dim"], c["arm"]), []).append(c)
    out.append(f"cells ok {counts['OK']}, void {counts['VOID']}, failed {counts['FAILED']}, censored {counts['CENSORED']}, unavailable {counts['UNAVAILABLE']}, wrong provider {counts['WRONG_PROVIDER']}")
    for c in cells:
        if c["cls"] != "OK":
            out.append(f"  {c['cls']:<14} {c['label']}: {c['why']}")
    out.append("")
    mincells = 1 if smoke else 2
    dims = sorted({d for d, _ in by})
    stats = {}
    for d in dims:
        ref = [c["recall"] for c in by.get((d, "J-dflt"), []) if c["cls"] == "OK"]
        ref_med = med(ref) if len(ref) >= mincells else None
        for arm in ARMS:
            cs = by.get((d, arm), [])
            ok = [c for c in cs if c["cls"] == "OK"]
            cens = [c for c in cs if c["cls"] == "CENSORED"]
            s = {"cells": len(cs), "ok": len(ok), "censored": len(cens) + skipped.get((d, arm), 0), "idx": [c["index_s"] for c in ok], "state": "OK", "why": ""}
            s["med"] = med(s["idx"])
            s["lo"] = min(s["idx"]) if s["idx"] else None
            s["hi"] = max(s["idx"]) if s["idx"] else None
            s["recall"] = med([c["recall"] for c in ok])
            s["ingest"] = med([c["ingest_s"] for c in ok])
            s["rss"] = med([c.get("rss_hwm_end_mib") for c in ok if c.get("rss_hwm_end_mib") is not None])
            s["provider"] = sorted({(c.get("provider_class") or "-").split(".")[-1] + "/" + str(c.get("isa")) for c in ok})
            s["heap"] = sorted({c.get("facts_after", {}).get("max_heap") for c in ok if c.get("facts_after")}, key=lambda v: (v is None, v))
            if not cs:
                s["state"], s["why"] = "ABSENT", "no cell"
            elif all(c["cls"] == "UNAVAILABLE" for c in cs):
                s["state"], s["why"] = "UNAVAILABLE", cs[0]["why"]
            elif len(ok) < mincells:
                s["state"] = "CENSORED" if s["censored"] else "INVALID"
                s["why"] = (f"{s['censored']} censored cell(s)" if s["censored"] else f"only {len(ok)} valid cell(s), need {mincells}")
            elif arm != "J-dflt":
                if ref_med is None:
                    s["state"], s["why"] = "NOREF", "the reference J-dflt has too few valid cells"
                elif abs(s["recall"] - ref_med) > RECALL_TOL:
                    s["state"], s["why"] = "INVALID", f"median recall {s['recall']:.4f} against J-dflt {ref_med:.4f}: differs by more than {RECALL_TOL}"
            stats[(d, arm)] = s
    out.append("per dimension and arm (index_s, ingest_s in seconds; recall is the median of 200 queries, k 10; rss is the median VmHWM at the end, MiB)")
    out.append(f"{'dim':>4} {'arm':<9} {'state':<11} {'ok/cells':<9} {'index_s med':>11} {'min':>8} {'max':>8} {'ingest_s':>9} {'recall':>7} {'rss':>7}  provider/isa; heap")
    for d in dims:
        for arm in ARMS:
            s = stats[(d, arm)]
            out.append(f"{d:>4} {arm:<9} {s['state']:<11} {str(s['ok']) + '/' + str(s['cells']):<9} {fmt(s['med']):>11} {fmt(s['lo']):>8} {fmt(s['hi']):>8} {fmt(s['ingest']):>9} "
                       f"{fmt(s['recall'], 4):>7} {fmt(s['rss'], 0):>7}  {','.join(s['provider']) or '-'}; {','.join(str(h) for h in s['heap']) or '-'}"
                       + (f"   [{s['why']}]" if s["why"] else ""))
    out.append("")

    def usable(d, arm):
        s = stats.get((d, arm))
        return s is not None and s["state"] == "OK"

    def rule_provider(d):
        """PROVIDER-IS-THE-GAP: a native provider arm in {N-scalar, N-panama} at most 0.75 times N-dflt and beyond the repetition spread. None: not evaluable."""
        if not (usable(d, "N-dflt") and usable(d, "N-scalar") and usable(d, "J-dflt")):
            return None, "needs N-dflt, N-scalar and J-dflt valid"
        nd = stats[(d, "N-dflt")]
        det = []
        holds = False
        for x in ("N-scalar", "N-panama"):
            if not usable(d, x):
                det.append(f"{x}: {stats[(d, x)]['state']}, cannot satisfy it")
                continue
            sx = stats[(d, x)]
            ratio = sx["med"] / nd["med"]
            beyond = sx["hi"] < nd["lo"]
            ok = ratio <= FASTER and beyond
            holds = holds or ok
            det.append(f"{x}: median ratio to N-dflt {ratio:.3f} (rule: at most {FASTER}), beyond the spread {beyond} (max {sx['hi']:.2f} below min {nd['lo']:.2f}): {'HOLDS' if ok else 'no'}")
        return holds, "; ".join(det)

    def rule_engine(d):
        """GAP-IS-ENGINE-RUNTIME: no valid native provider arm has a median at most 1.5 times J-dflt. None: not evaluable."""
        if not (usable(d, "N-dflt") and usable(d, "N-scalar") and usable(d, "J-dflt")):
            return None, "needs N-dflt, N-scalar and J-dflt valid"
        jd = stats[(d, "J-dflt")]
        det = []
        within = False
        for x in ("N-dflt", "N-scalar", "N-panama"):
            if not usable(d, x):
                det.append(f"{x}: {stats[(d, x)]['state']}, not within")
                continue
            ratio = stats[(d, x)]["med"] / jd["med"]
            w = ratio <= WITHIN
            within = within or w
            det.append(f"{x}: median ratio to J-dflt {ratio:.3f} (within means at most {WITHIN}): {'within' if w else 'no'}")
        return (not within), "; ".join(det)

    out.append("decision rule (README.md, written before any cell)")
    verdicts = {}
    for d in dims:
        p, pd = rule_provider(d)
        e, ed = rule_engine(d)
        verdicts[d] = (p, e)
        out.append(f"{d} dimensions: PROVIDER-IS-THE-GAP holds: {p}   [{pd}]")
        out.append(f"{d} dimensions: GAP-IS-ENGINE-RUNTIME holds: {e}   [{ed}]")
        if d != 96:
            out.append("  (descriptive: the verdict uses 96 dimensions only)")
    if 96 not in verdicts:
        verdict = "UNDECIDED"
        out.append("no 96-dimension cell")
    else:
        p, e = verdicts[96]
        if p is None or e is None:
            verdict = "UNDECIDED"
        elif p and not e:
            verdict = "PROVIDER-IS-THE-GAP"
        elif e and not p:
            verdict = "GAP-IS-ENGINE-RUNTIME"
        else:
            verdict = "UNDECIDED"
            if p and e:
                best = min((stats[(96, x)]["med"] / stats[(96, "J-dflt")]["med"], x) for x in ("N-dflt", "N-scalar", "N-panama") if usable(96, x))
                out.append(f"BOTH HOLD: a provider helps by 25 percent, and every native arm stays above {WITHIN} times J-dflt; the best native arm is {best[1]} at {best[0]:.3f} times")
    if 96 in dims and 768 in dims:
        p7, e7 = verdicts[768]
        p9, e9 = verdicts[96]
        out.append(f"dimension decides? the two rule statements at 96 dimensions: provider {p9}, engine {e9}; at 768 dimensions: provider {p7}, engine {e7} (descriptive)")
    js = (stats.get((96, "J-scalar")), stats.get((96, "J-dflt")))
    if js[0] and js[1] and js[0]["med"] is not None and js[1]["med"] is not None:
        out.append(f"control J-scalar at 96 dimensions: median index_s {js[0]['med']:.2f} against J-dflt {js[1]['med']:.2f} (descriptive, not in the rule)")
    if smoke:
        out.append("SMOKE: one repetition at 2,000 vectors, the verdict below is not meaningful")
    out.append(f"VERDICT: {verdict}")
    return out, verdict


# ---------------------------------------------------------------- selftest on synthetic rows
def _write(d, label, **kw):
    arm0, dim0 = parse_label(label)
    c = {"status": "OK", "arm": arm0, "dim": dim0, "cpus": 4, "runtime_cpus": 4, "tree_ok": True,
         "provider_class": "io.github.jbellis.jvector.vector." + {"N-dflt": "NativeVectorizationProvider", "N-scalar": "DefaultVectorizationProvider", "N-panama": "PanamaVectorizationProvider",
                                                                  "J-dflt": "PanamaVectorizationProvider", "J-scalar": "DefaultVectorizationProvider"}[arm0],
         "isa": None, "recall": 0.95, "ingest_s": 10.0, "index_s": 100.0, "rss_hwm_end_mib": 900.0, "facts_after": {"max_heap": 4294967296}}
    rc = kw.pop("rc", 0)
    foreign = kw.pop("foreign", "")
    c.update(kw)
    os.makedirs(os.path.join(d, "cells"), exist_ok=True)
    base = os.path.join(d, "cells", label)
    json.dump(c, open(base + ".json", "w"))
    open(base + ".wrap.txt", "w").write(f"rc={rc}\n")
    open(base + ".foreign.txt", "w").write(foreign)


_DIRS = []


def _study(spec, extra=None):
    """spec: {(dim, arm): [index_s,...]} -> a results directory; extra: callable(dir) for special cells."""
    d = tempfile.mkdtemp(prefix="vps-selftest-")
    _DIRS.append(d)
    for (dim, arm), vals in spec.items():
        for r, v in enumerate(vals, 1):
            _write(d, f"{arm}-d{dim}-r{r}", index_s=v)
    if extra:
        extra(d)
    return d


def selftest():
    base = {96: {"N-dflt": [400, 410, 420], "N-scalar": [405, 400, 415], "N-panama": [2000, 2000], "J-dflt": [100, 105, 98], "J-scalar": [140, 130, 135]}}

    def spec(over=None, dims=(96,)):
        s = {}
        for dm in dims:
            for arm, v in base[96].items():
                s[(dm, arm)] = list(v)
        for k, v in (over or {}).items():
            s[k] = v
        return s

    # 1. engine runtime: nothing within 1.5 times J-dflt (about 4 times), no provider 25 percent faster; N-panama cells are CENSORED
    def cens(d):
        for r in (1,):
            _write(d, f"N-panama-d96-r{r}", status="RUNNING", rc=124, index_s=None, recall=None, provider_class=None)
        open(os.path.join(d, "cells", "N-panama-d96-r2.skipped.txt"), "w").write("skipped")
        open(os.path.join(d, "cells", "N-panama-d96-r3.skipped.txt"), "w").write("skipped")
    s = spec()
    s.pop((96, "N-panama"))
    d = _study(s, cens)
    lines, v = analyse(d)
    assert v == "GAP-IS-ENGINE-RUNTIME", (v, "\n".join(lines))
    assert any("CENSORED" in ln for ln in lines)
    # 2. provider: N-scalar 40 percent faster than N-dflt, beyond the spread
    d = _study(spec({(96, "N-scalar"): [230, 240, 235]}))
    lines, v = analyse(d)
    # N-scalar at 235 is still 2.3 times J-dflt: both hold
    assert v == "UNDECIDED" and any(ln.startswith("BOTH HOLD") for ln in lines), "\n".join(lines)
    # 3. provider with the gap closed: N-scalar within 1.5 times J-dflt and 40 percent faster than N-dflt
    d = _study(spec({(96, "N-scalar"): [140, 150, 145]}))
    lines, v = analyse(d)
    assert v == "PROVIDER-IS-THE-GAP", (v, "\n".join(lines))
    # 4. a faster arm inside the repetition spread is not enough (ratio 0.74 but max above min of N-dflt)
    d = _study(spec({(96, "N-dflt"): [300, 420, 310], (96, "N-scalar"): [225, 232, 450], (96, "J-dflt"): [160, 165, 158]}))
    lines, v = analyse(d)
    assert v == "UNDECIDED" and not any(ln.startswith("BOTH HOLD") for ln in lines), (v, "\n".join(lines))
    # 5. a faster arm whose recall differs is INVALID and excluded
    def badrecall(d):
        for r in (1, 2, 3):
            _write(d, f"N-scalar-d96-r{r}", index_s=[140, 150, 145][r - 1], recall=0.80)
    s = spec()
    s.pop((96, "N-scalar"))
    d = _study(s, badrecall)
    lines, v = analyse(d)
    assert any("INVALID" in ln and "N-scalar" in ln for ln in lines) and v == "UNDECIDED", (v, "\n".join(lines))
    # 6. a cell with the wrong cpus is VOID and does not count; two valid cells are left, so the arm still counts
    d = _study(spec())
    _write(d, "J-dflt-d96-r1", index_s=1.0, cpus=16)
    lines, v = analyse(d)
    assert any("VOID" in ln and "J-dflt-d96-r1" in ln and "cpus 16" in ln for ln in lines), "\n".join(lines)
    assert v == "GAP-IS-ENGINE-RUNTIME", (v, "\n".join(lines))
    # 7. foreign load makes a cell VOID; too few valid cells make the arm INVALID and the verdict UNDECIDED
    def foreign(d):
        _write(d, "N-dflt-d96-r1", index_s=400, foreign="busy share 0.4")
        _write(d, "N-dflt-d96-r2", index_s=410, foreign="busy share 0.4")
    s = spec()
    s.pop((96, "N-dflt"))
    d = _study(s, foreign)
    _write(d, "N-dflt-d96-r3", index_s=420)
    lines, v = analyse(d)
    assert v == "UNDECIDED" and any("INVALID" in ln and "N-dflt" in ln for ln in lines), (v, "\n".join(lines))
    # 8. a wrong provider class is excluded
    def wrongp(d):
        for r in (1, 2, 3):
            _write(d, f"N-dflt-d96-r{r}", index_s=400, status="WRONG_PROVIDER")
    s = spec()
    s.pop((96, "N-dflt"))
    d = _study(s, wrongp)
    lines, v = analyse(d)
    assert v == "UNDECIDED" and any("WRONG_PROVIDER" in ln for ln in lines), (v, "\n".join(lines))
    # 9. both dimensions: the 768 rows are descriptive and print the dimension line
    d = _study(spec(dims=(96, 768)))
    lines, v = analyse(d)
    assert v == "GAP-IS-ENGINE-RUNTIME" and any(ln.startswith("dimension decides?") for ln in lines), (v, "\n".join(lines))
    # 10. unavailable arm (no module): excluded without invalidating the rest
    def nomod(d):
        for r in (1, 2, 3):
            _write(d, f"N-panama-d96-r{r}", status="SKIPPED_NO_MODULE", index_s=None, recall=None, provider_class=None)
    s = spec()
    s.pop((96, "N-panama"))
    d = _study(s, nomod)
    lines, v = analyse(d)
    assert v == "GAP-IS-ENGINE-RUNTIME" and any("UNAVAILABLE" in ln and "N-panama" in ln for ln in lines), (v, "\n".join(lines))
    # 11. the header says no speed claim
    assert lines[0].startswith("SCREEN") and "no figure here is a speed claim" in lines[0]
    for d in _DIRS:
        shutil.rmtree(d)
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        selftest()
        return
    if not args.results:
        sys.exit("score.py: --results DIR is required")
    lines, _ = analyse(args.results, args.smoke)
    print("\n".join(lines))


main()
