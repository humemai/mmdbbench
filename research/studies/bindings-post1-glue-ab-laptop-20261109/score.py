#!/usr/bin/env python3
"""REMOVE WHEN: the bindings-post1-glue-ab-laptop study (README.md here) is finished and its verdict is folded into the post1 release record.
score.py OUTDIR [--selftest]: turns OUTDIR/ab/<unit>.<arm>.<k>.{txt,meta} into per-figure rounds, runs tools/ab.py --noise on each pair (B vs A, and Z vs A in the gating units), writes OUTDIR/ab-score.md (tables and verdicts by the README rule),
OUTDIR/ab.txt (every ab.py output), OUTDIR/weak.txt (one line per weak or invalid gating or control figure; empty = none) and prints the markdown. Exit 3 = something gating or control is WEAK or INVALID (the runner tops up until its cap), 0 = ok, 2 = no readable run.
Arms: A = released 26.11.1 wheel (reference), B = candidate, Z = A again (A/A control, gating units only). ab.py ratio = compared arm / A: below 1 = faster than A.

RULE (README.md sections 3 and 4, written before any timed run; the numbers below are those of the README):
  INVALID    a COLLISION, a run whose arm identity failed (tree not imported, wrong backend), different cpu counts between runs, a digest that differs between runs of one figure, a WAL record that differs on a WAL-matched control, or an A/A CI entirely outside [0.97, 1.03]
  WEAK       fewer than 10 clean pairs, or a CI wider than 0.10 x its median, or the same two tests failing for the unit's A/A (gating and control figures only)
  CONFOUNDED a vertex figure (df, ar) whose WAL route of A and B differs or is not known on both sides: printed with its interval, never WIN or REGRESSION
  WIN        CI upper < 0.90;  NO-CHANGE  CI inside [0.97, 1.03];  REGRESSION  CI lower > 1.03;  GRAY  otherwise (final)
  INFO figures: ratio, CI and clean pairs only, no verdict name. Resource rows (peak RSS, RssAnon, bytes per row) are INFO and never gate (#240 point 11).
  ERR / MISSING: no run of an arm produced the figure; counts as a failure of the release-gate line when the figure is gating or control.
Release-gate line: NO-REGRESSION PASS only when no gating or control figure is REGRESSION, WEAK, INVALID, ERR or MISSING."""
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
NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")   # SCORE_NOISE=none: smoke runs and the selftest
SH = ("g1", "e2", "l3d")
PATHS = ("to_arrow", "to_columns", "to_dataframe")
LABELS = ("100k", "1M")
GATING = ("n_li_par", "n_li_date", "j_li_par", "n_create_batched", "n_update_batched", "n_edge_batched")
CONTROL = ("n_li_seq", "j_li_num") + tuple(f"{p}_{s}_cv" for p in "nj" for s in SH)
CONFOUND = tuple(f"{p}_{s}_{k}" for p in "nj" for s, k in (("g1", "df"), ("e2", "ar"), ("l3d", "ar")))
INFO = ("j_li_impar", "n_create_tx") + tuple(f"{p}_{x}_{lb}" for p in "nj" for x in PATHS for lb in LABELS)
Z_UNITS = ("n_li_par", "n_li_date", "n_rowops", "j_li_par")
PRS = {"n_li_par": "#325", "n_li_date": "#316 #333", "j_li_par": "#324 #334", "n_create_batched": "#317 #329", "n_update_batched": "#317 #329", "n_edge_batched": "#317 #329", "n_create_tx": "#317 #329",
       "j_li_impar": "#318 #330", "n_li_seq": "control", "j_li_num": "control"}


def role(fig):
    if fig in GATING:
        return "gating"
    if fig in CONTROL:
        return "control"
    if fig in CONFOUND:
        return "confounded"
    return "info"


def pr_of(fig):
    if fig in PRS:
        return PRS[fig]
    if fig in CONFOUND:
        return "#319 #335"
    if fig.endswith("_cv"):
        return "control (#318 #330 on g1)"
    return "#331" if fig.startswith("n_to_") else "control of #331"


def unit_of(fig):
    if fig in ("n_create_batched", "n_update_batched", "n_edge_batched", "n_create_tx"):
        return "n_rowops"
    m = re.match(r"^([nj])_(g1|e2|l3d)_(cv|df|ar)$", fig)
    if m:
        return f"{m.group(1)}_vtx_{'cv' if m.group(3) == 'cv' else 'df'}"
    m = re.match(r"^([nj])_(to_arrow|to_columns|to_dataframe)_", fig)
    if m:
        return f"{m.group(1)}_read"
    return fig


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
        r = {"meta": json.load(open(meta)), "val": {}, "dig": {}, "wal": {}, "mem": {}}
        for m in re.finditer(r"^RESULT (\S+) (\S+) \S+", t, re.M):
            r["val"][m.group(1)] = float(m.group(2))
        for m in re.finditer(r"^INFO digest (\S+) (\S+)", t, re.M):
            r["dig"][m.group(1)] = m.group(2)
        for m in re.finditer(r"^WAL (\S+) route=(\S+) commit=(\S+) db_wal=(\S+)", t, re.M):
            r["wal"][m.group(1)] = (m.group(2), m.group(3), m.group(4))
        for m in re.finditer(r"^MEM (\S+) (\{.*\})$", t, re.M):
            r["mem"][m.group(1)] = json.loads(m.group(2))
        m = re.search(r"^INFO arm (.*)$", t, re.M)
        r["info"] = dict(x.split("=", 1) for x in m.group(1).split() if "=" in x) if m else {}
        runs[(unit, arm, k)] = r
    return runs, errs, excluded


def main(O):
    D = os.path.join(O, "ab")
    runs, errs, excluded = parse(D)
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

    def wal_set(unit, arm, fig):
        return {r["wal"][fig] for (u, a, k), r in runs.items() if u == unit and (a == arm or (arm == "A" and a == "Z")) and fig in r["wal"]}

    figs = sorted({n for r in runs.values() for n in r["val"] if "__" not in n})
    cpus = sorted({r["info"].get("cpus", "?") for r in runs.values()})
    bad_units = {}
    for (u, a, k), r in runs.items():
        want = "native" if u.startswith("n_") else "jvm"
        if r["info"].get("tree_ok") != "True" or r["info"].get("backend") != want:
            bad_units[u] = f"arm identity failed in {u} arm {a} round {k} (tree_ok={r['info'].get('tree_ok')}, backend={r['info'].get('backend')})"
    if len(cpus) > 1:
        for u in {u for (u, a, k) in runs}:
            bad_units.setdefault(u, f"runs saw different cpu counts {cpus}")
    weak, cells, regress = [], {}, []   # regress: gating or control figures with verdict REGRESSION (release-line failures that are not WEAK or INVALID)
    for fig in figs:
        u, rl = unit_of(fig), role(fig)
        ba = stats(u, "B", fig)
        za = stats(u, "Z", fig) if u in Z_UNITS else None
        if ba is None:
            who = [x for x in ("A", "B") if (fig, x) in errs]
            code, note = ("ERR", "; ".join(f"{x}: {errs[(fig, x)]}" for x in who) or "no paired runs")
            cells[fig] = (code, None, note, rl)
            if rl in ("gating", "control"):
                weak.append(f"{fig}: ERR {note}")
            continue
        n, med, lo, hi, coll = ba
        dig = {r["dig"][fig] for (uu, a, k), r in runs.items() if uu == u and fig in r["dig"]}
        notes, code = [], None
        if u in bad_units:
            code, notes = "INVALID", [bad_units[u]]
        elif coll or (za is not None and za[4]):
            code, notes = "INVALID", ["COLLISION"]
        elif len(dig) > 1:
            code, notes = "INVALID", [f"{len(dig)} different digests between runs"]
        elif za is not None and za[1] is not None and (za[3] < 0.97 or za[2] > 1.03):
            code, notes = "INVALID", [f"A/A CI [{za[2]:.3f}, {za[3]:.3f}] lies outside [0.97, 1.03]"]
        wa, wb = wal_set(u, "A", fig), wal_set(u, "B", fig)
        amend = ""
        known = bool(wa) and bool(wb) and all(not ("unknown" in x[2] or x[0].startswith("unknown")) for x in wa | wb)
        explicit = bool(wa) and wa == wb and all(x[0].startswith("graph_batch;use_wal=True") for x in wa)   # amendment 1
        if code is None and rl == "control" and explicit and not known:
            amend = "; WAL flag of the database unreadable on both arms, identical records with use_wal=True passed explicitly: treated as matched (amendment 1, 2026-11-10)"
        elif code is None and rl == "control" and (wa or wb) and (wa != wb or not known):
            code, notes = "INVALID", [f"WAL record differs or is unknown on a WAL-matched control: A {sorted(wa)} B {sorted(wb)}"]
        if code is None and rl == "confounded" and (wa != wb or not known):
            code, notes = "CONFOUNDED", [f"WAL record A {sorted(wa)} B {sorted(wb)}"]
        if code is None and rl != "info":
            if med is None or n < 10:
                notes.append(f"{n} clean pairs (< 10)")
            elif hi - lo > 0.10 * med:
                notes.append(f"CI [{lo:.3f}, {hi:.3f}] wider than 0.10 x median {med:.3f}")
            if za is not None and (za[1] is None or za[0] < 10 or za[3] - za[2] > 0.10 * za[1]):
                notes.append(f"A/A has {za[0]} clean pairs or a CI wider than 0.10 x its median")
            if notes:
                code = "WEAK"
        if code is None:
            if rl == "info":
                code = "INFO"
            elif hi < 0.90:
                code = "WIN"
            elif lo >= 0.97 and hi <= 1.03:
                code = "NO-CHANGE"
            elif lo > 1.03:
                code = "REGRESSION"
            else:
                code = "GRAY"
        cells[fig] = (code, (n, med, lo, hi), "; ".join(notes) + amend, rl, za)
        if code == "REGRESSION" and rl in ("gating", "control"):
            regress.append(fig)
        if code in ("WEAK", "INVALID") and rl != "info" and not (rl == "confounded" and code == "WEAK"):
            weak.append(f"{fig}: {code} {'; '.join(notes)}")
    expected = [f for f in GATING + CONTROL if f not in cells]
    for f in expected:
        weak.append(f"{f}: MISSING (no run produced it)")
    gate_fail = sorted({x.split(":")[0] for x in weak} | set(regress))
    ncl = sorted({k for (u, a, k) in runs})
    md = ["# ab.py score: the released 26.11.1 wheels (A, Z) against the post1 candidate (B), the glue-fix figures\n",
          f"Kept runs: {len(runs)} (rounds {ncl[0]}..{ncl[-1]}); runs without CHECK ok: {len(excluded)}; cpus seen: {', '.join(cpus)}; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster. Rule: README sections 3 and 4.\n",
          "## Verdicts (B/A median [95% CI], clean pairs, A/A = Z/A)\n", "| figure | role | PR | A median s | B median s | B/A [CI] | pairs | A/A [CI] | verdict | note |", "|---|---|---|---|---|---|---|---|---|---|"]
    for fig in figs:
        c = cells[fig]
        u = unit_of(fig)
        a_s, b_s = med_abs(u, "A", fig), med_abs(u, "B", fig)
        f3 = lambda x: "-" if x is None else ("%.3f" % x if x < 100 else "%.1f" % x)  # noqa: E731
        if c[1] is None or c[1][1] is None:
            md.append(f"| {fig} | {c[3]} | {pr_of(fig)} | {f3(a_s)} | {f3(b_s)} | - | - | - | {c[0]} | {c[2]} |")
            continue
        n, med, lo, hi = c[1]
        za = c[4]
        zs = "-" if za is None or za[1] is None else f"{za[1]:.3f} [{za[2]:.3f}, {za[3]:.3f}]"
        label = "DURABILITY-CONFOUNDED" if c[0] == "CONFOUNDED" else c[0]
        md.append(f"| {fig} | {c[3]} | {pr_of(fig)} | {f3(a_s)} | {f3(b_s)} | {med:.3f} [{lo:.3f}, {hi:.3f}] | {n} | {zs} | {label} | {c[2]} |")
    md += ["", "## WAL records of the vertex figures (read in an untimed probe before the measured calls; route, commit, database WAL flag)\n", "| figure | A | B |", "|---|---|---|"]
    for fig in figs:
        wa, wb = wal_set(unit_of(fig), "A", fig), wal_set(unit_of(fig), "B", fig)
        if wa or wb:
            md.append(f"| {fig} | {'; '.join(sorted(' '.join(x) for x in wa)) or '-'} | {'; '.join(sorted(' '.join(x) for x in wb)) or '-'} |")
    md += ["", "## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per loaded row (median over rounds >= 1)\n",
           "| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/row | B anon B/row | A cgroup anon growth MiB | B cgroup anon growth MiB |", "|---|---|---|---|---|---|---|---|---|---|---|"]

    def mem_med(u, arm, fig, key):
        v = []
        for (uu, a, k), r in runs.items():
            if uu == u and a == arm and k >= 1 and fig in r["mem"]:
                x = r["mem"][fig]
                x = x.get("cg", {}).get("anon") if key == "cg_anon" else x.get(key)
                if x is not None:
                    v.append(x)
        return statistics.median(v) if v else None

    def ci(st):
        return "-" if st is None or st[1] is None else f"{st[1]:.3f} [{st[2]:.3f}, {st[3]:.3f}]"
    g = lambda x: "-" if x is None else "%.1f" % x  # noqa: E731
    for fig in figs:
        u = unit_of(fig)
        sp, sa = stats(u, "B", fig + "__hwm_mib"), stats(u, "B", fig + "__anon_mib")
        md.append(f"| {fig} | {g(med_abs(u, 'A', fig + '__hwm_mib'))} | {g(med_abs(u, 'B', fig + '__hwm_mib'))} | {ci(sp)} | {g(med_abs(u, 'A', fig + '__anon_mib'))} | {g(med_abs(u, 'B', fig + '__anon_mib'))} | {ci(sa)} | "
                  f"{g(mem_med(u, 'A', fig, 'anon_b_per_row'))} | {g(mem_med(u, 'B', fig, 'anon_b_per_row'))} | {g(mem_med(u, 'A', fig, 'cg_anon'))} | {g(mem_med(u, 'B', fig, 'cg_anon'))} |")
    cnt = {k: sum(1 for c in cells.values() if c[0] == k) for k in ("WIN", "NO-CHANGE", "REGRESSION", "GRAY", "WEAK", "INVALID", "CONFOUNDED", "ERR", "INFO")}
    md += ["", "## Summary", "", ", ".join(f"{k} {v}" for k, v in cnt.items()) + ".", "", f"NO-REGRESSION: {'PASS' if not gate_fail else 'FAIL (' + ', '.join(gate_fail) + ')'} (gating and control figures only; not a speed claim)", ""]
    md += ["Runs without CHECK ok (kept on disk, left out of every figure):", ""] + (["- " + x for x in excluded[:40]] or ["- none"])
    md += ["", "**Result: " + (f"WEAK or INVALID ({len(weak)} item(s); first: " + "; ".join(weak[:5]) + "), not reportable until rerun." if weak else "ok (every gating and control figure has a verdict that is not WEAK or INVALID).") + "**"]
    md.append("ok" if not weak else f"WEAK {len(weak)}")
    with open(f"{O}/ab-score.md", "w") as fh:
        fh.write("\n".join(md) + "\n")
    with open(f"{O}/ab.txt", "w") as fh:
        fh.write("\n".join(raw))
    with open(f"{O}/weak.txt", "w") as fh:
        fh.write("".join(w + "\n" for w in weak))
    print("\n".join(md))
    sys.exit(3 if weak else 0)


def selftest():
    with tempfile.TemporaryDirectory() as tmp:
        d = os.path.join(tmp, "ab")
        os.makedirs(d)
        for k in range(13):
            for arm, base in (("A", 10.0), ("B", 5.0), ("Z", 10.0)):
                v = base + 0.01 * ((k + (1 if arm == "Z" else 0)) % 3)
                with open(f"{d}/n_li_par.{arm}.{k}.txt", "w") as fh:
                    fh.write(f"INFO arm unit=n_li_par arm={arm} backend=native version=x tree_ok=True cpus=2\nRESULT n_li_par {v:.6f} s\nRESULT n_li_par__hwm_mib 300.0 MiB\nRESULT n_li_par__anon_mib 200.0 MiB\n"
                             f"INFO digest n_li_par abcdef0123456789\nCHECK ok n_li_par\n")
                with open(f"{d}/n_li_par.{arm}.{k}.meta", "w") as fh:
                    fh.write(json.dumps({"t0": 1.0 + k, "t1": 2.0 + k, "pkg_c": 60, "throttle_ms": 0, "ncores": 2}))
        env = dict(os.environ, SCORE_NOISE="none")
        p = subprocess.run([sys.executable, os.path.abspath(__file__), tmp], capture_output=True, text=True, env=env)
        line = [x for x in p.stdout.splitlines() if x.startswith("| n_li_par |")]
        assert line and " WIN " in line[0], p.stdout[-3000:] + p.stderr[-1000:]
        assert p.returncode == 3, p.returncode   # the controls are missing: weak.txt lists them
        assert "n_li_seq: MISSING" in open(os.path.join(tmp, "weak.txt")).read()
        os.remove(os.path.join(d, "n_li_par.A.3.txt"))
        p2 = subprocess.run([sys.executable, os.path.abspath(__file__), os.path.join(tmp, "nowhere")], capture_output=True, text=True, env=env)
        assert p2.returncode == 2
    print("score selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    else:
        main(os.path.abspath(sys.argv[1]))
