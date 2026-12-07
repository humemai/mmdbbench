#!/usr/bin/env python3
"""REMOVE WHEN: the post4-glue-ab-laptop study (README.md here) is finished and its verdict is folded into the post4 release record.
score.py OUTDIR [--selftest]: turns OUTDIR/ab/<unit>.<arm>.<k>.{txt,meta} into per-figure rounds, runs tools/ab.py --noise on each pair (B vs A, and Z vs A for every figure), writes OUTDIR/ab-score.md (tables and verdicts by the README rule),
OUTDIR/ab.txt (every ab.py output), OUTDIR/weak.txt (one line per weak or invalid gating figure; empty = none) and prints the markdown.
Exit 0 = nothing gating is WEAK or INVALID, 3 = a gating figure is WEAK (the runner tops up until its cap), 5 = a gating figure is INVALID and nothing is WEAK (more rounds do not help), 2 = no readable run.
Arms: A = released 26.11.1.post3 wheel (reference), B = post4 candidate, Z = A again (A/A control, every figure). ab.py ratio = compared arm / A, per-operation time: below 1 = faster than A.

RULE (README sections 3 and 4, written before any timed run; the numbers below are those of the README):
  figure roles   target = a path a candidate PR changes (gating; an improvement may be claimed), guard = a path a PR touches that must not get worse and must decode the same values (gating, no claim),
                 control = a path no PR touches (never gates; B/A whose interval excludes 1.00 is printed as CONTROL-DRIFT and voids nothing), info = reported only.
  INVALID        a COLLISION, an arm whose own tree was not imported, different cpu counts, the A/A not clean (CI excludes 1.00 and the B/A interval overlaps it, or its median is outside [0.97, 1.03]), the output of A or Z
                 different from the generator's expectation (PARITY differ), or a digest that is not stable inside an arm. Rerun, report nothing.
  PARITY-FAIL    B returned or stored other values than A (PARITY differ on B, or its digest differs from A's, each stable inside its arm): the gate fails, no speed is claimed, the speed ratio is still printed.
  WEAK           fewer than 10 clean pairs (B vs A), or a CI wider than 0.10 x its median, or the same two tests failing for the figure's A/A. Rerun (top-up), report nothing.
  valid figures  IMPROVED = CI upper < 0.97 (a claim only for a target; for a guard the name is FASTER and carries no claim); REGRESSION = CI lower > 1.03; SAME = CI inside [0.97, 1.03]; UNRESOLVED = anything else (final).
  ERR / MISSING  no paired run of the figure (a refusal by one arm, with its text, or no run at all): the gate fails for a target or guard; it is not a top-up case.
Gate line (DECISIONS #298): NO-REGRESSION: PASS only when no target or guard figure is REGRESSION, WEAK, INVALID, PARITY-FAIL, ERR or MISSING. The line is not a speed claim."""
import glob
import json
import os
import re
import statistics
import subprocess
import sys
import tempfile

H = os.path.dirname(os.path.abspath(__file__))
AB = os.path.join(H, "../../tools/ab.py")
NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")   # SCORE_NOISE=none: dry runs and the selftest
FIGS = {}   # figure: (unit, role, PR or GUARD): read from figures.tsv, which post4_ab.py --list-figures wrote (README section 2 is printed from the same table)
for line_ in open(os.path.join(H, "figures.tsv")).read().splitlines():
    f_, u_, _w, r_, pr_ = line_.split("\t")
    FIGS[f_] = (u_, r_, pr_)
GATING = tuple(f for f, v in FIGS.items() if v[1] in ("target", "guard"))
EXPECTED = tuple(f for f, v in FIGS.items() if v[1] in ("target", "guard", "control"))
GATE_BAD = ("REGRESSION", "WEAK", "INVALID", "PARITY-FAIL", "PATH-FAIL", "ERR", "MISSING")


def parse(D):
    runs, errs, excluded = {}, {}, []
    for meta in sorted(glob.glob(D + "/*.meta")):
        p = os.path.basename(meta)[:-5].split(".")
        if len(p) != 3 or not p[2].isdigit():
            continue
        unit, arm, k = p[0], p[1], int(p[2])
        f = meta[:-5] + ".txt"
        if not os.path.exists(f):
            continue
        t = open(f, errors="replace").read()
        for m in re.finditer(r"^ERR (\S+) (.*)$", t, re.M):
            errs.setdefault((m.group(1), "A" if arm == "Z" else arm), m.group(2)[:160])
        if not re.search(r"^CHECK ok " + re.escape(unit) + r"\s*$", t, re.M):
            excluded.append(f"{unit} arm {arm} round {k}: no CHECK ok")
            continue
        r = {"meta": json.load(open(meta)), "val": {}, "par": {}, "mem": {}}
        for m in re.finditer(r"^RESULT (\S+) (\S+) \S+", t, re.M):
            r["val"][m.group(1)] = float(m.group(2))
        for m in re.finditer(r"^PARITY (\S+) (ok|differ) (\S+) (.*)$", t, re.M):
            r["par"][m.group(1)] = (m.group(2), m.group(3), m.group(4)[:160])
        for m in re.finditer(r"^MEM (\S+) (\{.*\})$", t, re.M):
            r["mem"][m.group(1)] = json.loads(m.group(2))
        m = re.search(r"^INFO arm (.*)$", t, re.M)
        r["info"] = dict(x.split("=", 1) for x in m.group(1).split() if "=" in x) if m else {}
        runs[(unit, arm, k)] = r
    return runs, errs, excluded


def aa_state(za, ba):
    """ok | weak | invalid for the A/A (Z vs A) of one figure; ba = the B vs A tuple of the same figure."""
    if za is None or za[1] is None or za[0] < 10 or (za[3] - za[2]) > 0.10 * za[1]:
        return "weak"
    if za[2] <= 1.0 <= za[3]:
        return "ok"
    outside = ba is not None and ba[1] is not None and (ba[2] > za[3] or ba[3] < za[2]) and 0.97 <= za[1] <= 1.03
    return "ok" if outside else "invalid"


def probe_state(O, unit, fig):
    """ok | (code, text): the PATHCHECK lines of OUT/probe/<unit>.A.txt and <unit>.B.txt (post4_ab.py --probe, README section 7). A failing on A = the row or the harness is wrong (INVALID); B failing = the candidate did not exercise the path the row claims (PATH-FAIL); no probe line = INVALID."""
    res = {}
    for arm in ("A", "B"):
        f = os.path.join(O, "probe", f"{unit}.{arm}.txt")
        t = open(f, errors="replace").read() if os.path.exists(f) else ""
        m = re.search(r"^PATHCHECK " + re.escape(fig) + r" (ok|FAIL) (\S+)", t, re.M)
        res[arm] = (m.group(1), m.group(2)) if m else None
    for arm, code in (("A", "INVALID"), ("B", "PATH-FAIL")):
        if res[arm] is None:
            return ("INVALID", f"no probe line for arm {arm} (run probe.sh)")
        if res[arm][0] == "FAIL":
            return (code, f"probe of arm {arm}: " + res[arm][1].replace("_", " "))
    return "ok"


def main(O):
    D = os.path.join(O, "ab")
    runs, errs, excluded = parse(D)
    UF = os.path.join(O, "units.txt")
    units_run = set(open(UF).read().split()) if os.path.exists(UF) else {u for (u, a, k) in runs}
    expected = tuple(f for f in EXPECTED if FIGS[f][0] in units_run)
    gating_expected = tuple(f for f in GATING if FIGS[f][0] in units_run)
    if not runs:
        print(f"score.py: no readable run in {D} (zero runs with CHECK ok): refusing")
        sys.exit(2)
    raw = []

    def stats(unit, cmp_arm, name):
        rows = []
        for (u, a, k), r in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])):
            if u == unit and a in ("A", cmp_arm) and name in r["val"]:
                rows.append({"round": k, "arm": "A" if a == "A" else "B", "value": r["val"][name], **r["meta"]})
        if not any(x["arm"] == "B" for x in rows) or not any(x["arm"] == "A" for x in rows):
            return None
        p = f"{D}/fig-{unit}-{cmp_arm}vA-{name}.jsonl"
        with open(p, "w") as fh:
            fh.write("\n".join(json.dumps(x) for x in rows) + "\n")
        out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
        raw.append(f"== {unit} {cmp_arm} vs A {name}\n{out}")
        n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1])
        med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
        return (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None, "COLLISION:" in out)

    def med_abs(unit, arm, name):
        v = [r["val"][name] for (u, a, k), r in runs.items() if u == unit and a == arm and k >= 1 and name in r["val"]]
        return statistics.median(v) if v else None

    def parity_of(unit, arms, fig):
        return {r["par"][fig] for (u, a, k), r in runs.items() if u == unit and a in arms and fig in r["par"]}

    figs = sorted({n for r in runs.values() for n in r["val"] if "__" not in n} | {f for (f, _a) in errs})
    cpus = sorted({r["info"].get("cpus", "?") for r in runs.values()})
    commits = sorted({f"{r['info'].get('backend')}:{('B' if a == 'B' else 'A')}:{r['info'].get('version')}:{r['info'].get('commit')}" for (u, a, k), r in runs.items()})
    bad_units = {}
    for (u, a, k), r in runs.items():
        want = "native" if u.startswith("n_") else "jvm"
        if r["info"].get("tree_ok") != "True" or r["info"].get("backend") != want:
            bad_units[u] = f"arm identity failed in {u} arm {a} round {k} (tree_ok={r['info'].get('tree_ok')}, backend={r['info'].get('backend')})"
    if len(cpus) > 1:
        for u in {u for (u, a, k) in runs}:
            bad_units.setdefault(u, f"runs saw different cpu counts {cpus}")
    weak, cells = [], {}
    for fig in figs:
        u, rl, pr = FIGS.get(fig, (None, "info", "?"))
        if u is None:
            u = next((uu for (uu, a, k), r in runs.items() if fig in r["val"] or fig in r["par"]), fig)
        ba = stats(u, "B", fig)
        za = stats(u, "Z", fig)
        if ba is None:
            who = [x for x in ("A", "B") if (fig, x) in errs]
            note = "; ".join(f"{x}: {errs[(fig, x)]}" for x in who) or "no paired runs"
            cells[fig] = ("ERR", None, note, rl, pr, za)
            continue
        n, med, lo, hi, coll = ba
        pa, pb = parity_of(u, ("A", "Z"), fig), parity_of(u, ("B",), fig)
        notes, code = [], None
        if u in bad_units:
            code, notes = "INVALID", [bad_units[u]]
        elif coll or (za is not None and za[4]):
            code, notes = "INVALID", ["COLLISION"]
        elif any(x[0] == "differ" for x in pa):
            code, notes = "INVALID", ["the released wheel's output differs from the generator's expectation (harness or post2 finding): " + "; ".join(sorted({x[2] for x in pa if x[0] == "differ"})[:2])]
        elif len({x[1] for x in pa}) > 1 or len({x[1] for x in pb}) > 1:
            code, notes = "INVALID", ["the output digest is not stable inside an arm"]
        elif rl != "control":
            st = aa_state(za, ba)
            if st == "invalid":
                code, notes = "INVALID", [f"A/A CI [{za[2]:.3f}, {za[3]:.3f}] excludes 1.00 and the B/A interval does not lie outside it"]
        if code is None and rl != "info":
            ps = probe_state(O, u, fig)
            if ps != "ok":
                code, notes = ps[0], [ps[1]]
        if code is None and pb and ({x[1] for x in pb} != {x[1] for x in pa} or any(x[0] == "differ" for x in pb)):
            code, notes = "PARITY-FAIL", ["B differs from A: " + "; ".join(sorted({x[2] for x in pb if x[0] == "differ"})[:2]) + f" (digests A {sorted({x[1] for x in pa})} B {sorted({x[1] for x in pb})})"]
        if code is None:
            if med is None or n < 10:
                notes.append(f"{n} clean pairs (< 10)")
            elif hi - lo > 0.10 * med:
                notes.append(f"CI [{lo:.3f}, {hi:.3f}] wider than 0.10 x median {med:.3f}")
            if rl != "control" and aa_state(za, ba) == "weak":
                notes.append("A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median")
            if notes:
                code = "WEAK"
        if code is None:
            gating = rl in ("target", "guard")
            if rl == "info":
                code = "INFO"
            elif hi < 0.97:
                code = "IMPROVED" if rl == "target" else "FASTER"
                if rl == "guard":
                    notes.append("guard: no claim")
            elif lo > 1.03:
                code = "REGRESSION" if gating else "SLOWER"
            elif lo >= 0.97 and hi <= 1.03:
                code = "SAME"
            else:
                code = "UNRESOLVED"
            if rl == "control" and (lo > 1.0 or hi < 1.0):
                notes.append("CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing)")
        cells[fig] = (code, (n, med, lo, hi), "; ".join(notes), rl, pr, za)
        if rl in ("target", "guard") and code in ("WEAK", "INVALID") and u in units_run:
            weak.append(f"{fig}: {code} {'; '.join(notes)}")
    gate_fail = sorted({f for f in gating_expected if f in cells and cells[f][0] in GATE_BAD} | {f for f in gating_expected if f not in cells})
    n_weak = sum(1 for w in weak if ": WEAK" in w)
    ncl = sorted({k for (u, a, k) in runs})
    md = ["# ab.py score: the released 26.11.1.post3 wheels (A, Z) against the post4 candidate (B), the glue figures\n",
          f"Kept runs: {len(runs)} (rounds {ncl[0]}..{ncl[-1]}); runs without CHECK ok: {len(excluded)}; cpus seen: {', '.join(cpus)}; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.\n",
          "Wheels seen (backend:arm:version:commit; arm A also covers Z): " + ", ".join(commits) + "\n",
          "## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)\n", "| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    f3 = lambda x: "-" if x is None else ("%.3f" % x if x < 100 else "%.1f" % x)  # noqa: E731
    for fig in figs:
        c = cells[fig]
        u = FIGS.get(fig, (None,))[0] or next((uu for (uu, a, k), r in runs.items() if fig in r["val"]), fig)
        a_s, b_s, z_s = med_abs(u, "A", fig), med_abs(u, "B", fig), med_abs(u, "Z", fig)
        if c[1] is None or c[1][1] is None:
            md.append(f"| {fig} | {c[3]} | {c[4]} | {f3(a_s)} | {f3(b_s)} | {f3(z_s)} | - | - | - | {c[0]} | {c[2]} |")
            continue
        n, med, lo, hi = c[1]
        za = c[5]
        zs = "-" if za is None or za[1] is None else f"{za[1]:.3f} [{za[2]:.3f}, {za[3]:.3f}]"
        md.append(f"| {fig} | {c[3]} | {c[4]} | {f3(a_s)} | {f3(b_s)} | {f3(z_s)} | {med:.3f} [{lo:.3f}, {hi:.3f}] | {n} | {zs} | {c[0]} | {c[2]} |")
    miss = [f for f in expected if f not in cells]
    for f in miss:
        md.append(f"| {f} | {FIGS[f][1]} | {FIGS[f][2]} | - | - | - | - | - | - | MISSING | no run produced it |")
    md += ["", "## Parity (decoded values and stored values, A and Z against B; the digest is of the text in the run files)\n", "| figure | A and Z | B |", "|---|---|---|"]
    def ptext(ps):
        return "; ".join(sorted(x[0] + " " + x[1] for x in ps)) or "-"
    for fig in figs:
        u = FIGS.get(fig, (None,))[0] or fig
        pa, pb = parity_of(u, ("A", "Z"), fig), parity_of(u, ("B",), fig)
        if pa or pb:
            md.append(f"| {fig} | {ptext(pa)} | {ptext(pb)} |")
    md += ["", "## Claims by PR (an improvement may be claimed only on a figure named IMPROVED; nothing here is about the paper's cells)\n", "| PR | IMPROVED (claim allowed) | not IMPROVED (no claim) |", "|---|---|---|"]
    for pr in sorted({v[2] for f, v in FIGS.items() if v[1] in ("target", "guard") and v[0] in units_run}):
        mine = [f for f, v in FIGS.items() if v[2] == pr and v[1] in ("target", "guard") and v[0] in units_run]
        yes = [f for f in mine if f in cells and cells[f][0] == "IMPROVED"]
        no = [f"{f} ({cells[f][0] if f in cells else 'MISSING'})" for f in mine if f not in yes]
        md.append(f"| {pr} | {', '.join(yes) or '-'} | {', '.join(no) or '-'} |")
    md += ["", "## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)\n",
           "| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |", "|---|---|---|---|---|---|---|---|---|"]

    def mem_med(u, arm, fig, key):
        v = []
        for (uu, a, k), r in runs.items():
            if uu == u and a == arm and k >= 1 and fig in r["mem"] and r["mem"][fig].get(key) is not None:
                v.append(r["mem"][fig][key])
        return statistics.median(v) if v else None

    def ci(st):
        return "-" if st is None or st[1] is None else f"{st[1]:.3f} [{st[2]:.3f}, {st[3]:.3f}]"
    g = lambda x: "-" if x is None else "%.1f" % x  # noqa: E731
    for fig in figs:
        u = FIGS.get(fig, (None,))[0] or fig
        sp, sa = stats(u, "B", fig + "__hwm_mib"), stats(u, "B", fig + "__anon_mib")
        md.append(f"| {fig} | {g(med_abs(u, 'A', fig + '__hwm_mib'))} | {g(med_abs(u, 'B', fig + '__hwm_mib'))} | {ci(sp)} | {g(med_abs(u, 'A', fig + '__anon_mib'))} | {g(med_abs(u, 'B', fig + '__anon_mib'))} | {ci(sa)} | "
                  f"{g(mem_med(u, 'A', fig, 'anon_b_per_op'))} | {g(mem_med(u, 'B', fig, 'anon_b_per_op'))} |")
    names = ("IMPROVED", "FASTER", "SAME", "UNRESOLVED", "REGRESSION", "SLOWER", "PARITY-FAIL", "PATH-FAIL", "WEAK", "INVALID", "ERR", "MISSING", "INFO")
    cnt = {k: sum(1 for c in cells.values() if c[0] == k) for k in names}
    cnt["MISSING"] = len(miss)
    drift = sorted(f for f, c in cells.items() if c[3] == "control" and "CONTROL-DRIFT" in c[2])
    md += ["", "## Summary", "", ", ".join(f"{k} {v}" for k, v in cnt.items()) + ".", "", f"NO-REGRESSION: {'PASS' if not gate_fail else 'FAIL (' + ', '.join(gate_fail) + ')'} (target and guard figures; PATH-FAIL = the candidate did not exercise the path the figure\'s row claims; not a speed claim)", "",
           f"CONTROL: {'drift reported on ' + ', '.join(drift) + ' (voids nothing)' if drift else 'no control interval excludes 1.00'}", ""]
    md += ["Runs without CHECK ok (kept on disk, left out of every figure):", ""] + (["- " + x for x in excluded[:40]] or ["- none"])
    md += ["", "**Result: " + (f"WEAK or INVALID ({len(weak)} item(s); first: " + "; ".join(weak[:5]) + "), not reportable until rerun." if weak else "ok (every gating figure has a verdict that is not WEAK or INVALID).") + "**"]
    md.append("ok" if not weak else f"WEAK {len(weak)}")
    with open(f"{O}/ab-score.md", "w") as fh:
        fh.write("\n".join(md) + "\n")
    with open(f"{O}/ab.txt", "w") as fh:
        fh.write("\n".join(raw))
    with open(f"{O}/weak.txt", "w") as fh:
        fh.write("".join(w + "\n" for w in weak))
    print("\n".join(md))
    sys.exit(3 if n_weak else (5 if weak else 0))


def selftest():
    def put(d, unit, arm, k, vals, parity):
        be = "native" if unit.startswith("n_") else "jvm"
        lines = [f"INFO arm unit={unit} arm={arm} backend={be} version=x commit=x tree_ok=True cpus=2"]
        lines += [f"RESULT {f} {v:.6f} us" for f, v in vals.items()]
        for f, (st, dg) in parity.items():
            lines += [f"PARITY {f} {st} {dg} -", f"INFO digest {f} {dg}"]
        lines.append(f"CHECK ok {unit}")
        with open(f"{d}/{unit}.{arm}.{k}.txt", "w") as fh:
            fh.write("\n".join(lines) + "\n")
        with open(f"{d}/{unit}.{arm}.{k}.meta", "w") as fh:
            fh.write(json.dumps({"t0": 1.0 + k, "t1": 2.0 + k, "pkg_c": 60, "throttle_ms": 0, "ncores": 2}))

    with tempfile.TemporaryDirectory() as tmp:
        d = os.path.join(tmp, "ab")
        os.makedirs(d)
        os.makedirs(os.path.join(tmp, "probe"))
        for k in range(13):
            for arm in "ABZ":
                jit = 0.01 * (k % 3)   # Z has the jitter of A, so the A/A ratio is exactly 1.000 and the figures below test the verdict names, not the noise
                put(d, "n_rep", arm, k, {"n_rep_point": (8.0 if arm == "B" else 10.0) + jit, "n_rep_sc_100": 10.0 + jit, "n_rep_ctl_cmd": (10.6 if arm == "B" else 10.0) + jit, "n_rep_vec_100": 10.0 + jit},
                    {"n_rep_point": ("ok", "aaaa"), "n_rep_sc_100": ("differ", "bbbb") if arm == "B" else ("ok", "aaaa"), "n_rep_ctl_cmd": ("ok", "cccc"), "n_rep_vec_100": ("ok", "dddd")})
        for k in range(4):   # too few pairs: WEAK
            for arm in "ABZ":
                put(d, "n_rep", arm, 100 + k, {"n_rep_vec_1": 10.0 + 0.01 * (k % 3)}, {"n_rep_vec_1": ("ok", "eeee")})
        for arm in "AB":   # probe files: n_rep_vec_100 fails on B only
            with open(os.path.join(tmp, "probe", f"n_rep.{arm}.txt"), "w") as fh:
                for f in ("n_rep_point", "n_rep_sc_100", "n_rep_ctl_cmd", "n_rep_vec_1"):
                    fh.write(f"PATHCHECK {f} ok - expect={arm}\n")
                fh.write("PATHCHECK n_rep_vec_100 " + ("FAIL string_at_never_called expect=B\n" if arm == "B" else "ok - expect=A\n"))
        with open(os.path.join(tmp, "units.txt"), "w") as fh:
            fh.write("n_rep\n")
        env = dict(os.environ, SCORE_NOISE="none")
        p = subprocess.run([sys.executable, os.path.abspath(__file__), tmp], capture_output=True, text=True, env=env)
        row = {}
        for x in p.stdout.splitlines():   # the first table of the output is the verdict table
            if x.startswith("| n_") or x.startswith("| j_"):
                row.setdefault(x.split("|")[1].strip(), x)
        assert " IMPROVED " in row["n_rep_point"], p.stdout[-3000:] + p.stderr[-1000:]
        assert " PARITY-FAIL " in row["n_rep_sc_100"], row["n_rep_sc_100"]
        assert "CONTROL-DRIFT" in row["n_rep_ctl_cmd"], row["n_rep_ctl_cmd"]
        assert " PATH-FAIL " in row["n_rep_vec_100"], row["n_rep_vec_100"]
        assert " WEAK " in row["n_rep_vec_1"], row["n_rep_vec_1"]
        assert "NO-REGRESSION: FAIL" in p.stdout and p.returncode == 3, (p.returncode, p.stdout[-800:])
        assert "n_rep_vec_1: WEAK" in open(os.path.join(tmp, "weak.txt")).read()
        assert "n_rep_vec_100" in p.stdout.split("NO-REGRESSION:")[1].split("\n")[0]
        p2 = subprocess.run([sys.executable, os.path.abspath(__file__), os.path.join(tmp, "nowhere")], capture_output=True, text=True, env=env)
        assert p2.returncode == 2
    print("score selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    else:
        main(os.path.abspath(sys.argv[1]))
