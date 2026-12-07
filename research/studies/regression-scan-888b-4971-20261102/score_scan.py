#!/usr/bin/env python3
"""score_scan.py STUDY_DIR [OUT_DIR]: the table of the scan (REMOVE WHEN: the study's README says so). Prints and writes STUDY_DIR/SCAN.md (OUT_DIR "scan") or SCAN-<out>.md, plus OUT_DIR/values.tsv.

Input: OUT_DIR/<set>-jdk<J>/<sha10>.<round>.txt + .meta, written by run_ab.sh (round 0 = warm-up, never scored). Figures are extracted the way the sweep does it (ab_stats.figures of
regression-sweep-66e6cadca0-20261021: number + time unit, keyed by the line text without numbers, whitespace collapsed; ab_jsonl.py does the same). All figures are lower-is-better.
A run is dropped (and counted) when it is overlapped by a noisy sample of ~/build-scratch/laptop_noise.jsonl (noisy, timed_trees >= 2, other_bench_cores > 0.5; window t0 - 5 s .. t1 + 5 s, as
tools/ab.py) or when its throttled share of the wall time is above 1 %. Per figure and SHA: median over the clean rounds and min..max. REFERENCE = 888b83c926 (the first row with the note REFERENCE in shas.txt).
STEP RULE (THRESHOLD 5 %): walk the in-range SHAs (after the reference, up to the one noted range-end); the STEP SHA is the first whose median is more than 5 % worse (ratio > 1.05) than the reference
AND every later in-range SHA with data stays above 1.05 (mirror image for "better"). The regression entered in the commits after the SHA before it, up to and including the STEP SHA.
"clear" = the min..max of the STEP SHA does not overlap the min..max of the reference; "overlap" = it does (3 rounds: confirm with the A/B of the adjacent pair before believing it).
The SHAs outside the range (before the reference, after the range end) are printed but never decide the step."""
import json, os, re, statistics, sys

THR = 0.05
HERE = os.path.dirname(os.path.abspath(__file__))
REPROS = os.path.dirname(HERE)
SWEEP_STATS = os.path.join(REPROS, "regression-sweep-66e6cadca0-20261021", "ab_stats.py")
NOISE = os.path.expanduser("~/build-scratch/laptop_noise.jsonl")


def load_figures():
    argv = sys.argv; sys.argv = [argv[0]]
    try:
        src = open(SWEEP_STATS).read().rsplit("\nmain()", 1)[0]
        ns = {}; exec(compile(src, "ab_stats.py", "exec"), ns)
    finally:
        sys.argv = argv
    return ns["figures"]


def read_tsv(path):
    for l in open(path):
        if l.strip() and not l.startswith("#"):
            yield l.rstrip("\n").split("\t")


def label(key):
    text, idx, unit = key
    t = re.sub(r"^RESULT ", "", text); t = re.sub(r" #\d+$", "", t)
    if t.startswith("index API"):
        return "index API " + ("entries p50" if idx == 0 else "first key p50")
    t = t.replace("<N>", "N")
    return (t if idx == 0 else f"{t} [fig {idx}]")[:78]


def noise_samples(lo, hi):
    out = []
    try:
        for l in open(NOISE, errors="replace"):
            m = re.match(r'\{"ts": ([0-9.]+)', l)
            if not m or not (lo <= float(m.group(1)) <= hi):
                continue
            try:
                out.append(json.loads(l))
            except ValueError:
                pass
    except OSError:
        pass
    return out


def main(argv):
    study = os.path.abspath(argv[0]); out = os.path.abspath(argv[1]) if len(argv) > 1 else os.path.join(study, "scan")
    tag = "" if os.path.basename(out) == "scan" else "-" + os.path.basename(out)
    figures = load_figures()
    shas = []  # (sha10, pos, note)
    for c in read_tsv(os.path.join(study, "shas.txt")):
        shas.append((c[0], c[2], c[3] if len(c) > 3 else "-"))
    ref = next(s for s, _, n in shas if n.startswith("REFERENCE"))
    end = next(s for s, _, n in shas if n.startswith("range-end"))
    names = [s for s, _, _ in shas]; pos = {s: p for s, p, _ in shas}
    iref, iend = names.index(ref), names.index(end)
    units = [(c[0], c[1], c[8] if len(c) > 8 else "") for c in read_tsv(os.path.join(study, "sets.tsv"))]
    # a unit this output never ran (a set added for a later sub-scan, or left out by SETS) is not reported
    units = [u for u in units if os.path.isdir(os.path.join(out, f"{u[0]}-jdk{u[1]}"))]
    # runs
    runs = {}  # (unit, sha, round) -> (figs, meta)
    t_lo, t_hi = 1e18, 0
    for set_, jdk, _ in units:
        d = os.path.join(out, f"{set_}-jdk{jdk}")
        for s in names:
            for fn in sorted(os.listdir(d)) if os.path.isdir(d) else []:
                m = re.match(re.escape(s) + r"\.(\d+)\.txt$", fn)
                if not m or int(m.group(1)) < 1:
                    continue
                k = int(m.group(1)); f = os.path.join(d, f"{s}.{k}")
                if not os.path.exists(f + ".meta"):
                    continue
                meta = json.load(open(f + ".meta"))
                figs = {}
                for key, v in figures(f + ".txt").items():
                    figs[(re.sub(r"\s+", " ", key[0]),) + tuple(key[1:])] = v
                runs[((set_, jdk), s, k)] = (figs, meta)
                t_lo = min(t_lo, meta.get("t0", 1e18)); t_hi = max(t_hi, meta.get("t1", 0))
    # a sub-scan (SHAS_ONLY) holds some SHAs only: columns are the scanned SHAs; without the REFERENCE, its first and last SHAs are reference and range end
    present = {s for (_, s, _) in runs}
    names = [s for s in names if s in present] or names
    if ref not in names:
        ref, end = names[0], names[-1]
    elif end not in names:
        end = names[-1]
    iref, iend = names.index(ref), names.index(end)
    samples = noise_samples(t_lo - 10, t_hi + 10) if runs else []
    drops = {}; clean = {}
    for rk, (figs, meta) in runs.items():
        reason = None
        t0, t1 = meta.get("t0"), meta.get("t1")
        if t0 is not None and t1 is not None:
            win = [x for x in samples if t0 - 5 <= x["ts"] <= t1 + 5]
            if any(x.get("noisy") for x in win):
                reason = "noisy"
            elif any((x.get("timed_trees") or 0) >= 2 for x in win):
                reason = "collision"
            elif any((x.get("other_bench_cores") or 0) > 0.5 for x in win):
                reason = "other-bench"
            wall = (t1 - t0) * 1000.0
            if reason is None and wall > 0 and meta.get("throttle_ms", 0) / (wall * meta.get("ncores", 2) / 2.0) > 0.01:
                reason = "throttle"
        if reason:
            drops.setdefault(rk[0], {}).setdefault(reason, 0); drops[rk[0]][reason] += 1
        else:
            clean[rk] = figs
    lines = [f"# Scan {ref}..{end} ({os.path.basename(study)}, out {os.path.basename(out)})", "",
             f"Reference {ref}; step rule: first in-range SHA more than {THR * 100:.0f} % away from the reference that stays away through {end} (see the docstring of score_scan.py). Ratios are SHA / {ref} on the per-SHA median over clean rounds (above 1 = slower).", ""]
    vals = open(os.path.join(out, "values.tsv"), "w"); vals.write("set\tjdk\tsha\tround\tfigure\tvalue_ms_or_unit\tkept\n")
    for (u, s, k), (figs, meta) in sorted(runs.items(), key=lambda x: (x[0][0], names.index(x[0][1]), x[0][2])):
        for key, v in figs.items():
            vals.write(f"{u[0]}\t{u[1]}\t{s}\t{k}\t{label(key)}\t{v}\t{int((u, s, k) in clean)}\n")
    vals.close()
    summary = []
    for (set_, jdk, focus) in units:
        u = (set_, jdk)
        keys = sorted({key for (uu, s, k), figs in clean.items() if uu == u for key in figs})
        lines += [f"## {set_} JDK {jdk}", ""]
        have = {s: sum(1 for (uu, ss, k) in clean if uu == u and ss == s) for s in names}
        lines += ["clean rounds per SHA: " + ", ".join(f"{s} {have[s]}" for s in names), ""]
        if drops.get(u):
            lines += ["dropped runs: " + ", ".join(f"{r} {n}" for r, n in sorted(drops[u].items())), ""]
        if not keys:
            lines += ["(no data)", ""]; continue
        rows = []
        for key in keys:
            per = {}
            for s in names:
                v = [figs[key] for (uu, ss, k), figs in clean.items() if uu == u and ss == s and key in figs]
                if v:
                    per[s] = (statistics.median(v), min(v), max(v), len(v))
            isf = bool(focus) and re.search(focus, key[0]) is not None
            res = {"worse": None, "better": None}
            if ref in per and per[ref][0] > 0:
                r = {s: per[s][0] / per[ref][0] for s in per}
                for dirn, test in (("worse", lambda x: x > 1 + THR), ("better", lambda x: x < 1 - THR)):
                    cand = [s for s in names[iref + 1:iend + 1] if s in per]
                    j = None
                    for idx in range(len(cand) - 1, -1, -1):
                        if test(r[cand[idx]]):
                            j = idx
                        else:
                            break
                    if j is not None:
                        s = cand[j]
                        prev = names[names.index(s) - 1] if names.index(s) > 0 else ref
                        clear = per[s][1] > per[ref][2] if dirn == "worse" else per[s][2] < per[ref][1]
                        res[dirn] = (s, prev, "clear" if clear else "overlap")
            else:
                r = {}
            rows.append((key, isf, per, r, res))
        rows.sort(key=lambda x: (not x[1], label(x[0])))
        # matrix of ratios
        lines += ["| figure | " + " | ".join(f"{s}" for s in names) + " | step (worse) | step (better) |", "|---|" + "---|" * len(names) + "---|---|"]
        lines += ["| | " + " | ".join(f"pos {pos[s]}" for s in names) + " | | |"]
        def fmt_step(x):
            return "-" if not x else f"{x[0]} (after {x[1]}, {x[2]})"
        for key, isf, per, r, res in rows:
            cells = []
            for s in names:
                cells.append("n/a" if s not in per or s not in r else (f"{r[s]:.3f}" + ("" if s != ref else " ref")))
            lines.append(f"| {'**' + label(key) + '** *' if isf else label(key)} | " + " | ".join(cells) + f" | {fmt_step(res['worse'])} | {fmt_step(res['better'])} |")
            if isf:
                summary.append((f"{set_} jdk{jdk}", label(key), res))
        lines += ["", "(* = figure named in the sweep SUMMARY; bold rows first.)", ""]
        # detail of the focus figures
        for key, isf, per, r, res in rows:
            if not isf:
                continue
            lines += [f"### {set_} JDK {jdk}: {label(key)}", "", "| SHA | pos | clean n | median | x ref | min..max |", "|---|---|---|---|---|---|"]
            for s in names:
                if s in per:
                    m, lo, hi, n = per[s]
                    mark = " <- step (worse)" if res["worse"] and res["worse"][0] == s else (" <- step (better)" if res["better"] and res["better"][0] == s else "")
                    lines.append(f"| {s} | {pos[s]} | {n} | {m:.4g} | {r.get(s, float('nan')):.3f} | {lo:.4g}..{hi:.4g} |{mark}")
                else:
                    lines.append(f"| {s} | {pos[s]} | 0 | n/a | n/a | n/a |")
            lines.append("")
    lines += ["## Steps of the focus figures", ""]
    for u, lab, res in summary:
        for dirn in ("worse", "better"):
            if res[dirn]:
                s, prev, cl = res[dirn]
                lines.append(f"- {u}: {lab}: {dirn} step at {s} ({cl}); the commits are `git log --oneline {prev}..{s}`")
        if not res["worse"] and not res["better"]:
            lines.append(f"- {u}: {lab}: no persistent move of more than {THR * 100:.0f} % inside the range")
    lines.append("")
    text = "\n".join(lines)
    open(os.path.join(study, f"SCAN{tag}.md"), "w").write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
