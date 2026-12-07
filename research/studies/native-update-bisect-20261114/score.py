#!/usr/bin/env python3
"""REMOVE WHEN: the native-update-bisect study (README.md here) is finished and its verdict is folded into ArcadeData/arcadedb-python#400.
score.py OUTDIR [--selftest]: turns OUTDIR/ab/<unit>.<arm>.<k>.{txt,meta} into per-figure rounds, runs tools/ab.py --noise on each pair (X vs A for X in B, C, D; Z vs A for every figure; and the adjacent pairs C vs B, D vs C for the update figures),
writes OUTDIR/ab-score.md (tables, verdicts and the BISECT block by the README rule), OUTDIR/ab.txt (every ab.py output), OUTDIR/weak.txt (one line per weak or invalid gating figure; empty = none) and prints the markdown.
Exit 0 = nothing gating is WEAK or INVALID, 3 = a gating figure is WEAK (the runner tops up until its cap), 5 = a gating figure is INVALID and nothing is WEAK (more rounds do not help), 2 = no readable run.
Arms: A = native 26.11.1 (reference), B = the post1 stand-in, C = 26.11.1.post2, D = 26.11.1.post3, Z = A again (A/A control, every figure). ab.py ratio = compared arm / reference, per-operation latency: below 1 = faster than the reference.

RULE (README sections 3 and 4, written before any timed run):
  roles        subject = n_cmd_update (20,000 operations; n_cmd_update_1k is the confirmation at the cell's own 1,000), control = n_cmd_insert, n_cmd_read, n_cmd_delete (and the _1k ones), info = every _mean, n_cmd_update_notx, the memory figures.
               Gating figures: subject and control. Info never gates.
  valid figure at least 10 clean pairs (X vs A), the 95 percent interval no wider than 0.10 x its median, the A/A (Z vs A) with at least 10 clean pairs, an interval no wider than 0.10 x its median and an interval that contains 1.00
               (or, when it does not, a median inside [0.97, 1.03] with the X/A interval entirely outside it), no COLLISION, and every arm's digest equal to A's.
  names        SLOWER = valid, the interval excludes 1.00 and the median is above 1.03; FASTER = the same below 0.97; SAME = the interval inside [0.97, 1.03]; UNRESOLVED = valid and none of these (final);
               PARITY-FAIL = an arm's table state differs from A's or the generator's; WEAK = fewer than 10 clean pairs, an interval wider than 0.10 x its median or a failing A/A at the round cap (rerun, report nothing);
               INVALID = COLLISION, arm identity failed, different cpu counts, the A/A not clean, A's own output different from the generator's, a digest not stable inside an arm (rerun, report nothing); ERR, MISSING = no paired run.
  ONSET        the first arm in release order B, C, D whose n_cmd_update is SLOWER while none of its three controls is SLOWER or FASTER; an arm whose update is SLOWER and a control also moved is a GLOBAL SHIFT (not an update-specific onset);
               a WEAK or INVALID control makes the arm INCONCLUSIVE. Adjacent arms DIFFER when the interval of the per-round ratio of the later to the earlier arm excludes 1.00 with its median beyond 3 percent.
UNIT n_crudcell (README amendment 2026-11-14): the same roles and rule with the suffix _cell (subject n_cmd_update_cell, controls n_cmd_insert_cell, n_cmd_read_cell, n_cmd_delete_cell; info n_cmd_neworder_cell, n_cmd_payment_cell, n_cell_build_s). Only the units found in OUTDIR are scored and gated (OUT=ab2 holds n_crudcell only).
VARIANT spread (README amendment 6, recognised by a wheel.txt that starts with "variant spread "): eight arms A, Z (= A again), P (post3 published) and six builds of one commit, P B E F G H (B = R0, E to H = R1 to R4), each read against A
  (ratio, 95 percent interval, clean pairs, kit names); the block "SPREAD READING" prints the spread statistic (range, counts slower than A by more than 5, 15 and 30 percent), the controls judged the same way (a control that moves more than the update is listed),
  the proposed release-smoke limit rule with the share of the six it would reject, and one reading: 1 NOT A BUILD EFFECT (the six agree within the A/A band), 2 BUILD EFFECT (slowest against fastest DIFFER by the kit's rule), 3 MIXED (default), or NO READING (a cell is not valid).
"""
import glob
import json
import math
import os
import re
import statistics
import subprocess
import sys
import tempfile

H = os.path.dirname(os.path.abspath(__file__))
AB = os.path.join(H, "../../tools/ab.py")
NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")   # SCORE_NOISE=none: dry runs and the selftest
UNITS = {"n_crud": "", "n_crud1k": "_1k", "n_crudcell": "_cell"}
OPS_TXT = {"n_crud": "20,000", "n_crud1k": "1,000", "n_crudcell": "1,000, after the cell's load and OLTP warm-up"}
ARMS = ("B", "C", "D")
ARM_NAME = {"A": "26.11.1", "B": "26.11.1.post1 (CI build of the tag)", "C": "26.11.1.post2", "D": "26.11.1.post3", "Z": "26.11.1 again (A/A)"}
# README amendment 5: the arm-set variant "rebuild" (env-rebuild.sh) is recognised by its wheel.txt, which names the CI-built post3 wheel as arm B; its arms and readings are registered in the README before any run.
CI_P3_SHA = "c0ac931747cde1ec58bbc50be27c5fb9b116da2129bd7849cf017c2a60a494f8"
SPREAD_ARMS = ("P", "B", "E", "F", "G", "H")   # the six builds of one commit, in the registered order of the table
SPREAD_LABEL = {"P": "PyPI post3", "B": "R0", "E": "R1", "F": "R2", "G": "R3", "H": "R4"}
SPREAD_F = 1.03   # the safety factor of the release-smoke rule: the SAME line of README section 3, fixed before the data
SPREAD_GRID = (1.00, 1.03, 1.05, 1.10, 1.15, 1.30)
SPREAD_Q = (0.05, 0.15, 0.30)
VARIANT_NAMES = {"A": "26.11.1 published", "B": "26.11.1.post3 CI-BUILT (run 43520464492)", "C": "26.11.1.post3 PUBLISHED", "D": "26.11.1.post2 published", "Z": "26.11.1 again (A/A)"}
FIGS = {}   # figure: (unit, role)
for u_, s_ in UNITS.items():
    for op_ in ("insert", "read", "delete"):
        FIGS[f"n_cmd_{op_}{s_}"] = (u_, "control")
    FIGS[f"n_cmd_update{s_}"] = (u_, "subject")
    for op_ in ("insert", "read", "update", "delete"):
        FIGS[f"n_cmd_{op_}{s_}_mean"] = (u_, "info")
FIGS["n_cmd_update_notx"] = ("n_crud", "info")
FIGS["n_cmd_update_notx_mean"] = ("n_crud", "info")
for f_ in ("n_cmd_neworder_cell", "n_cmd_payment_cell"):
    FIGS[f_] = ("n_crudcell", "info")
    FIGS[f_ + "_mean"] = ("n_crudcell", "info")
FIGS["n_cell_build_s"] = ("n_crudcell", "info")
GATING_ALL = tuple(f for f, v in FIGS.items() if v[1] in ("subject", "control"))
GATE_BAD = ("WEAK", "INVALID", "PARITY-FAIL", "ERR", "MISSING")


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
        m = re.search(r"^INFO engine_settings (.*)$", t, re.M)
        r["settings"] = m.group(1)[:120] if m else "-"
        runs[(unit, arm, k)] = r
    return runs, errs, excluded


def aa_state(za, xa):
    """ok | weak | invalid for the A/A (Z vs A) of one figure; xa = the X vs A tuple of the same figure."""
    if za is None or za[1] is None or za[0] < 10 or (za[3] - za[2]) > 0.10 * za[1]:
        return "weak"
    if za[2] <= 1.0 <= za[3]:
        return "ok"
    outside = xa is not None and xa[1] is not None and (xa[2] > za[3] or xa[3] < za[2]) and 0.97 <= za[1] <= 1.03
    return "ok" if outside else "invalid"


def name_of(med, lo, hi):
    if lo > 1.0 and med > 1.03:
        return "SLOWER"
    if hi < 1.0 and med < 0.97:
        return "FASTER"
    if lo >= 0.97 and hi <= 1.03:
        return "SAME"
    return "UNRESOLVED"


def main(O):
    global ARM_NAME, ARMS
    wheel_txt = ""
    try:
        wheel_txt = open(os.path.join(O, "wheel.txt")).read()
    except OSError:
        pass
    spread = wheel_txt.startswith("variant spread ")
    variant = (not spread) and f" B {CI_P3_SHA} " in wheel_txt
    if variant:
        ARM_NAME = VARIANT_NAMES
    if spread:
        ARMS = SPREAD_ARMS
        shas = dict(re.findall(r"(?:^| )([AZPBEFGH]) ([0-9a-f]{64})(?= )", wheel_txt))
        ARM_NAME = {"A": "26.11.1 published", "Z": "26.11.1 again (A/A)"}
        for x_ in SPREAD_ARMS:
            ARM_NAME[x_] = f"post3 commit, {SPREAD_LABEL[x_]}" + (f", wheel {shas[x_][:12]}" if x_ in shas else "")
    D = os.path.join(O, "ab")
    runs, errs, excluded = parse(D)
    if not runs:
        print(f"score.py: no readable run in {D} (zero runs with CHECK ok): refusing")
        sys.exit(2)
    present = {u for (u, a, k) in runs}   # only the units this OUT holds are scored and gated (ab2 holds n_crudcell only)
    units_p = {u: s for u, s in UNITS.items() if u in present}
    GATING = tuple(f for f in GATING_ALL if FIGS[f][0] in present)
    raw = []

    def stats(unit, cmp_arm, ref_arm, name):
        rows = []
        for (u, a, k), r in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])):
            if u == unit and a in (ref_arm, cmp_arm) and name in r["val"]:
                rows.append({"round": k, "arm": "A" if a == ref_arm else "B", "value": r["val"][name], **r["meta"]})
        if not any(x["arm"] == "B" for x in rows) or not any(x["arm"] == "A" for x in rows):
            return None
        p = f"{D}/fig-{unit}-{cmp_arm}v{ref_arm}-{name}.jsonl"
        with open(p, "w") as fh:
            fh.write("\n".join(json.dumps(x) for x in rows) + "\n")
        out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
        raw.append(f"== {unit} {cmp_arm} vs {ref_arm} {name}\n{out}")
        n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1])
        med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
        return (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None, "COLLISION:" in out)

    def med_abs(unit, arm, name):
        v = [r["val"][name] for (u, a, k), r in runs.items() if u == unit and a == arm and k >= 1 and name in r["val"]]
        return statistics.median(v) if v else None

    def parity_of(unit, arms, fig):
        return {r["par"][fig] for (u, a, k), r in runs.items() if u == unit and a in arms and fig in r["par"]}

    figs = sorted({n for r in runs.values() for n in r["val"] if "__" not in n} | {f for (f, _a) in errs}, key=lambda f: (f not in FIGS, list(FIGS).index(f) if f in FIGS else 0, f))
    cpus = sorted({r["info"].get("cpus", "?") for r in runs.values()})
    seen = sorted({f"{a}:{r['info'].get('version')}:{r['info'].get('commit')}" for (u, a, k), r in runs.items()})
    settings = sorted({f"{a}:{r['settings']}" for (u, a, k), r in runs.items()})[:5]
    bad_units = {}
    for (u, a, k), r in runs.items():
        if r["info"].get("tree_ok") != "True" or r["info"].get("backend") != "native":
            bad_units[u] = f"arm identity failed in {u} arm {a} round {k} (tree_ok={r['info'].get('tree_ok')}, backend={r['info'].get('backend')})"
    if len(cpus) > 1:
        for u in {u for (u, a, k) in runs}:
            bad_units.setdefault(u, f"runs saw different cpu counts {cpus}")
    cells, weak = {}, []
    for fig in figs:
        u, rl = FIGS.get(fig, (None, "info"))
        if u is None:
            u = next((uu for (uu, a, k), r in runs.items() if fig in r["val"] or fig in r["par"]), fig)
        za = stats(u, "Z", "A", fig)
        pa = parity_of(u, ("A", "Z"), fig)
        for x in ARMS:
            xa = stats(u, x, "A", fig)
            if xa is None:
                who = [y for y in ("A", x) if (fig, y) in errs]
                cells[(x, fig)] = ("ERR", None, "; ".join(f"{y}: {errs[(fig, y)]}" for y in who) or "no paired runs", rl, za)
                continue
            n, med, lo, hi, coll = xa
            px = parity_of(u, (x,), fig)
            notes, code = [], None
            if u in bad_units:
                code, notes = "INVALID", [bad_units[u]]
            elif coll or (za is not None and za[4]):
                code, notes = "INVALID", ["COLLISION"]
            elif any(p[0] == "differ" for p in pa):
                code, notes = "INVALID", ["the output of A differs from the generator's expectation (harness or 26.11.1 finding): " + "; ".join(sorted({p[2] for p in pa if p[0] == "differ"})[:2])]
            elif len({p[1] for p in pa}) > 1 or len({p[1] for p in px}) > 1:
                code, notes = "INVALID", ["the output digest is not stable inside an arm"]
            elif rl != "info" and aa_state(za, xa) == "invalid":
                code, notes = "INVALID", [f"A/A CI [{za[2]:.3f}, {za[3]:.3f}] excludes 1.00 and the X/A interval does not lie outside it"]
            if code is None and px and ({p[1] for p in px} != {p[1] for p in pa} or any(p[0] == "differ" for p in px)):
                code, notes = "PARITY-FAIL", ["differs from A: " + "; ".join(sorted({p[2] for p in px if p[0] == "differ"})[:2]) + f" (digests A {sorted({p[1] for p in pa})} {x} {sorted({p[1] for p in px})})"]
            if code is None:
                if med is None or n < 10:
                    notes.append(f"{n} clean pairs (< 10)")
                elif hi - lo > 0.10 * med:
                    notes.append(f"CI [{lo:.3f}, {hi:.3f}] wider than 0.10 x median {med:.3f}")
                if rl != "info" and aa_state(za, xa) == "weak":
                    notes.append("A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median")
                if notes:
                    code = "WEAK"
            if code is None:
                code = "INFO:" + name_of(med, lo, hi) if rl == "info" else name_of(med, lo, hi)
            cells[(x, fig)] = (code, (n, med, lo, hi), "; ".join(notes), rl, za)
            if rl in ("subject", "control") and code in ("WEAK", "INVALID"):
                weak.append(f"{fig} {x}: {code} {'; '.join(notes)}")
    gate_fail = sorted({f"{f} {x}" for f in GATING for x in ARMS if (x, f) in cells and cells[(x, f)][0] in GATE_BAD} | {f"{f} {x}" for f in GATING for x in ARMS if (x, f) not in cells})
    n_weak = sum(1 for w in weak if ": WEAK" in w)
    ncl = sorted({k for (u, a, k) in runs})
    f3 = lambda x: "-" if x is None else ("%.3f" % x if x < 100 else "%.1f" % x)  # noqa: E731
    md = [("# ab.py score: native UPDATE through command(), VARIANT rebuild (README amendment 5): A and Z = 26.11.1 published, B = post3 CI-BUILT, C = post3 PUBLISHED, D = post2 published\n" if variant else "# ab.py score: native UPDATE through command(), the published wheels 26.11.1 (A, Z), post1 stand-in (B), post2 (C), post3 (D)\n"),
          f"Kept runs: {len(runs)} (rounds {ncl[0]}..{ncl[-1]}); runs without CHECK ok: {len(excluded)}; cpus seen: {', '.join(cpus)}; ab.py --noise, ABBA, round 0 dropped. X/A below 1.00 = the arm is faster (latency per operation). Rule: README sections 3 and 4.\n",
          "Wheels seen (arm:version:commit): " + ", ".join(seen) + "\n", "txWalFlush as the engine reported it (arm:text): " + "; ".join(settings) + "\n",
          "## Verdicts (X/A median of the per-round ratios [95% CI] and clean pairs, per arm; A/A = Z/A)\n", "| figure | role | A median us | Z median us | A/A [CI] | " + " | ".join(f"{x} median us | {x}/A [CI] (pairs) | {x} verdict" for x in ARMS) + " |", "|---|---|---|---|---|" + "---|---|---|" * len(ARMS)]
    if spread:
        md[0] = "# ab.py score: native UPDATE through command(), VARIANT spread (README amendment 6): A and Z = 26.11.1 published, P = post3 PUBLISHED, B E F G H = four more builds of the same post3 commit plus the CI build of run 43520464492 (R0)\n"
    for fig in figs:
        u, rl = FIGS.get(fig, (None, "info"))
        u = u or next((uu for (uu, a, k), r in runs.items() if fig in r["val"]), fig)
        za = next((cells[(x, fig)][4] for x in ARMS if (x, fig) in cells and cells[(x, fig)][4] is not None), None)
        zs = "-" if za is None or za[1] is None else f"{za[1]:.3f} [{za[2]:.3f}, {za[3]:.3f}]"
        row = f"| {fig} | {rl} | {f3(med_abs(u, 'A', fig))} | {f3(med_abs(u, 'Z', fig))} | {zs} |"
        for x in ARMS:
            c = cells.get((x, fig))
            if c is None or c[1] is None or c[1][1] is None:
                row += f" {f3(med_abs(u, x, fig))} | - | {c[0] if c else 'MISSING'}{(' ' + c[2]) if c and c[2] else ''} |"
            else:
                n, med, lo, hi = c[1]
                row += f" {f3(med_abs(u, x, fig))} | {med:.3f} [{lo:.3f}, {hi:.3f}] ({n}) | {c[0]}{(' ' + c[2]) if c[2] else ''} |"
        md.append(row)
    miss = [f for f in GATING if not any((x, f) in cells for x in ARMS)]
    for f in miss:
        md.append(f"| {f} | {FIGS[f][1]} | - | - | - |" + " - | - | MISSING |" * len(ARMS))
    md += ["", "## Parity (the table after each phase, a scan of ckey, pkey, qty, against the generator; digest of the text in the run files)\n", "| figure | A and Z | " + " | ".join(ARMS) + " |", "|---|---|" + "---|" * len(ARMS)]
    ptext = lambda ps: "; ".join(sorted(x[0] + " " + x[1] for x in ps)) or "-"  # noqa: E731
    for fig in sorted({f for r in runs.values() for f in r["par"]}):
        u = FIGS.get(fig, (None,))[0] or next((uu for (uu, a, k), r in runs.items() if fig in r["par"]), fig)
        md.append(f"| {fig} | {ptext(parity_of(u, ('A', 'Z'), fig))} | " + " | ".join(ptext(parity_of(u, (x,), fig)) for x in ARMS) + " |")
    # ------------------------------------------------------------ the bisect block
    md += ["", ("## SPREAD READING (README amendment 6: six builds of one commit; the release-order onset rule does not apply to this arm set)\n" if spread else "## VARIANT READING (README amendment 5: the release-order onset rule does not apply to this arm set)\n" if variant else "## BISECT (the rule of the README: onset = the first arm whose update is SLOWER while no control moved)\n")]

    def classify(unit_sfx, x):
        up = cells.get((x, "n_cmd_update" + unit_sfx))
        ctl = [cells.get((x, f"n_cmd_{op}{unit_sfx}")) for op in ("insert", "read", "delete")]
        if up is None or up[0] in GATE_BAD:
            return "INCONCLUSIVE (update figure " + (up[0] if up else "MISSING") + ")"
        if any(c is None or c[0] in GATE_BAD for c in ctl):
            return "INCONCLUSIVE (a control is " + "/".join(sorted({c[0] if c else 'MISSING' for c in ctl if c is None or c[0] in GATE_BAD})) + ")"
        moved = [f"n_cmd_{op}{unit_sfx}" for op, c in zip(("insert", "read", "delete"), ctl) if c[0] in ("SLOWER", "FASTER")]
        if up[0] == "SLOWER":
            return "GLOBAL SHIFT (update SLOWER, controls moved: " + ", ".join(moved) + ")" if moved else "UPDATE-ONLY SLOWER"
        return up[0] + (" (controls moved: " + ", ".join(moved) + ")" if moved else "")
    def spread_block(unit, sfx):
        """README amendment 6: the lines of the block and the one reading line, from the cells of the six builds against A."""
        fu = "n_cmd_update" + sfx
        out = []
        cell = lambda x, fig: cells.get((x, fig))  # noqa: E731
        bad = [f"{x} {cell(x, fu)[0] if cell(x, fu) else 'MISSING'}" for x in ARMS if cell(x, fu) is None or cell(x, fu)[0] in GATE_BAD or cell(x, fu)[1] is None or cell(x, fu)[1][1] is None]
        za_ = stats(unit, "Z", "A", fu)
        if za_ is None or za_[1] is None:
            bad.append("the A/A (Z vs A) has no pairs")
        if bad:
            return out, "SPREAD NO READING (a cell is not valid: " + "; ".join(bad) + ")"
        r = {x: cell(x, fu)[1][1] for x in ARMS}
        lo_ = {x: cell(x, fu)[1][2] for x in ARMS}
        hi_ = {x: cell(x, fu)[1][3] for x in ARMS}
        nm_ = {x: cell(x, fu)[0] for x in ARMS}
        up_, w_ = za_[3], za_[3] - za_[2]
        srt = sorted(ARMS, key=lambda x: r[x])
        fast, slow = srt[0], srt[-1]
        d_ = r[slow] - r[fast]
        out += ["", f"**Spread statistic** (the update figure {fu}; ratio = median of the per-round ratios X/A, 95 percent interval, clean pairs; the table above lists each build)\n",
                f"- A/A band (Z vs A): {za_[1]:.3f} [{za_[2]:.3f}, {za_[3]:.3f}] ({za_[0]} pairs), width W = {w_:.3f}",
                f"- range of the six medians: min {r[fast]:.3f} (arm {fast}, {SPREAD_LABEL[fast]}) to max {r[slow]:.3f} (arm {slow}, {SPREAD_LABEL[slow]}); spread D = max - min = {d_:.3f}"]
        for q in SPREAD_Q:
            bm = [x for x in ARMS if r[x] > 1 + q]
            bc = [x for x in ARMS if lo_[x] > 1 + q]
            out.append(f"- slower than 26.11.1 by more than {round(q * 100)} percent: {len(bm)} of {len(ARMS)} by the median ({', '.join(bm) or 'none'}); {len(bc)} of {len(ARMS)} with the whole interval above ({', '.join(bc) or 'none'})")
        ext = stats(unit, slow, fast, fu)
        extname = name_of(ext[1], ext[2], ext[3]) if ext is not None and ext[1] is not None else "NO PAIRS"
        out.append(f"- slowest against fastest build (arm {slow} against arm {fast}, same rounds): " + ("no pairs" if extname == "NO PAIRS" else f"{ext[1]:.3f} [{ext[2]:.3f}, {ext[3]:.3f}] ({ext[0]} pairs) {'DIFFER' if extname in ('SLOWER', 'FASTER') else extname}"))
        out += ["", "**Controls** (judged the same way: ratio X/A [interval] and the kit's name; a control that moves more than the update on an arm is listed, not hidden)\n", "| figure | " + " | ".join(ARMS) + " | range of the six medians | slower than A by more than 5 percent |", "|---|" + "---|" * (len(ARMS) + 2)]
        flags = []
        for op in ("insert", "read", "delete"):
            fc = f"n_cmd_{op}{sfx}"
            cs = {x: cell(x, fc) for x in ARMS}
            row = f"| {fc} |"
            meds = []
            for x in ARMS:
                c = cs[x]
                if c is None or c[1] is None or c[1][1] is None:
                    row += f" {c[0] if c else 'MISSING'} |"
                    continue
                meds.append(c[1][1])
                row += f" {c[1][1]:.3f} [{c[1][2]:.3f}, {c[1][3]:.3f}] {c[0]} |"
                if c[0] in ("SLOWER", "FASTER") and abs(math.log(c[1][1])) > abs(math.log(r[x])):
                    flags.append(f"arm {x} ({SPREAD_LABEL[x]}): {fc} {c[1][1]:.3f} {c[0]} moves more than the update {r[x]:.3f} {nm_[x]}")
            row += (f" {min(meds):.3f} to {max(meds):.3f} | {sum(1 for m in meds if m > 1.05)} of {len(meds)} |" if meds else " - | - |")
            out.append(row)
        out += ["", "Control notes: " + ("none" if not flags else ""), *[f"- CONTROL MOVED MORE THAN UPDATE: {f}" for f in flags]]
        lim = up_ * SPREAD_F
        rj = [x for x in ARMS if r[x] > lim]
        rc = [x for x in ARMS if lo_[x] > lim]
        rp = [x for x in ARMS if hi_[x] > lim]
        out += ["", "**Release-smoke limit rule** (proposed form, fixed before the data: reject a build when its update ratio against the baseline, the median of the per-round ratios in this cell unit with this kit, is above L = U x f; U = the upper edge of the A/A interval, f = " + f"{SPREAD_F:.2f}" + ", the SAME line of README section 3, not tuned on these data)\n",
                f"- U = {up_:.3f}, L = U x {SPREAD_F:.2f} = {lim:.3f}: the limit would have rejected {len(rj)} of {len(ARMS)} builds by the median ({', '.join(rj) or 'none'}), {len(rc)} of {len(ARMS)} with the whole interval above L ({', '.join(rc) or 'none'}), {len(rp)} of {len(ARMS)} with any of the interval above L ({', '.join(rp) or 'none'})",
                "- the same count for other factors f (L = U x f; by the median): " + "; ".join(f"f = {f:.2f}: {sum(1 for x in ARMS if r[x] > up_ * f)} of {len(ARMS)}" for f in SPREAD_GRID),
                "- the six medians in order: " + ", ".join(f"{x} {r[x]:.3f}" for x in srt)]
        gaps = [(r[srt[i + 1]] - r[srt[i]], srt[i], srt[i + 1]) for i in range(len(srt) - 1)]
        gmax = max(gaps)
        out.append(f"- largest gap between neighbouring medians: {gmax[0]:.3f}, between arm {gmax[1]} ({r[gmax[1]]:.3f}) and arm {gmax[2]} ({r[gmax[2]]:.3f}); a limit anywhere inside that gap rejects the same builds")
        out.append("- what this cannot say: six builds are a sample, not a distribution; one commit, one host, one process state; the tolerance (how slow a shipped build may be) is a release decision, the study only counts what each limit would have rejected")
        pn, bn = nm_["P"], nm_["B"]
        out.append(f"- replication of the single draws of mini-ab2 (README amendment 5: the published post3 wheel read SLOWER, the CI build of run 43520464492 read SAME): now P {pn}, B (R0) {bn}" + (" (replicated)" if pn == "SLOWER" and bn == "SAME" else " (NOT replicated as read: the draws or the host state differ from that run; read the table, do not average the runs)"))
        names = ", ".join(f"{x} {nm_[x]}" for x in ARMS)
        if d_ <= w_:
            rd = f"SPREAD READING 1: NOT A BUILD EFFECT (the six builds agree within the A/A band: D {d_:.3f} <= W {w_:.3f}; names: {names}; the speed goes with the commit, not with the build)"
        elif extname == "SLOWER":
            rd = f"SPREAD READING 2: BUILD EFFECT (builds of one commit differ: the slowest, arm {slow}, is SLOWER than the fastest, arm {fast}, by the kit's DIFFER rule; D {d_:.3f} > W {w_:.3f}; names: {names})"
        else:
            rd = f"SPREAD READING 3: MIXED (D {d_:.3f} > W {w_:.3f} but the slowest build against the fastest is {extname}; names: {names})"
        return out, rd
    verdict_lines = {}
    for unit, sfx in units_p.items():
        md.append(f"**{unit}** ({OPS_TXT[unit]} operations per figure)\n")
        md += ["| arm | wheel | n_cmd_update" + sfx + " X/A [CI] | classification |", "|---|---|---|---|"]
        cls = {}
        for x in ARMS:
            c = cells.get((x, "n_cmd_update" + sfx))
            ci = "-" if c is None or c[1] is None or c[1][1] is None else f"{c[1][1]:.3f} [{c[1][2]:.3f}, {c[1][3]:.3f}]"
            cls[x] = classify(sfx, x)
            md.append(f"| {x} | {ARM_NAME[x]} | {ci} | {cls[x]} |")
        if spread:
            sb, verdict_lines[unit] = spread_block(unit, sfx)
            md += sb + ["", verdict_lines[unit], ""]
            continue
        onset = next((x for x in ARMS if cls[x] == "UPDATE-ONLY SLOWER"), None)
        later = [x for x in ARMS if onset and ARMS.index(x) > ARMS.index(onset)]
        mono = all(cls[x] in ("UPDATE-ONLY SLOWER",) or cls[x].startswith("GLOBAL") for x in later)
        verdict_lines[unit] = (f"ONSET: {onset} ({ARM_NAME[onset]})" + ("" if mono else "; NON-MONOTONIC: a later arm is " + "; ".join(f"{x} {cls[x]}" for x in later if cls[x] != "UPDATE-ONLY SLOWER")) if onset
                               else "ONSET: none (no arm is UPDATE-ONLY SLOWER: " + "; ".join(f"{x} {cls[x]}" for x in ARMS) + ")")
        if variant:   # the readings of README amendment 5, written before any run of the variant
            fig_u = "n_cmd_update" + sfx
            nm = {x: (cells.get((x, fig_u)) or ("MISSING",))[0] for x in ("B", "C", "D")}
            st_cb = stats(unit, "C", "B", fig_u)
            cb = name_of(st_cb[1], st_cb[2], st_cb[3]) if st_cb is not None and st_cb[1] is not None else "NO PAIRS"
            if any(v in GATE_BAD or v == "MISSING" for v in nm.values()) or cb == "NO PAIRS":
                rd_ = "NO READING (a cell is WEAK, INVALID, ERR or MISSING)"
            elif nm["C"] != "SLOWER" or nm["D"] != "SLOWER":
                rd_ = f"NO READING (the published wheels did not both reproduce mini-ab1: post3 published {nm['C']}, post2 published {nm['D']})"
            elif nm["B"] == "SLOWER" and cb == "SAME":
                rd_ = "READING 1: NOT A BUILD EFFECT (the CI build of the post3 commit is as slow as the published wheel)"
            elif nm["B"] == "SAME" and cb == "SLOWER":
                rd_ = "READING 2: BUILD EFFECT (the published post3 wheel is slower than the CI build of the same commit, which is as fast as 26.11.1)"
            else:
                rd_ = f"READING 3: MIXED (CI-built post3 against 26.11.1: {nm['B']}; published against CI-built post3: {cb}): read the three adjacent lines"
            verdict_lines[unit] = f"VARIANT {rd_}"
        md += ["", verdict_lines[unit], "", "Adjacent arms (the per-round ratio of the later to the earlier arm, update figure; DIFFER = the interval excludes 1.00 and the median is beyond 3 percent):\n", "| pair | later/earlier [CI] (pairs) | |", "|---|---|---|"]
        for ref, cmp_ in (("A", "B"), ("B", "C"), ("C", "D")):
            st = stats(unit, cmp_, ref, "n_cmd_update" + sfx)
            if st is None or st[1] is None:
                md.append(f"| {cmp_} vs {ref} | - | no pairs |")
                continue
            n, med, lo, hi, coll = st
            nm = name_of(med, lo, hi)
            md.append(f"| {cmp_} ({ARM_NAME[cmp_]}) vs {ref} ({ARM_NAME[ref]}) | {med:.3f} [{lo:.3f}, {hi:.3f}] ({n}) | {'DIFFER' if nm in ('SLOWER', 'FASTER') else nm}{' COLLISION' if coll else ''} |")
        md.append("")
    pr_file = os.path.join(H, "prs-between.txt")
    md += ["PRs between the adjacent arms (listed by `prs_between.sh` from the git history of the bindings, first-parent merges; file prs-between.txt; read the section of the range the onset or a DIFFER line names):\n", "```"]
    md += (["(variant: the PR ranges of the release order do not apply to this arm set)"] if variant or spread else open(pr_file).read().splitlines() if os.path.exists(pr_file) else ["prs-between.txt is missing"]) + ["```", ""]
    md += ["## Resource profile (INFO, never gating): process readings between phases; X/A of the peak RSS and of RssAnon at the end of the phase, with their ab.py intervals; anon growth per operation (median over rounds >= 1)\n",
           "| figure | arm | A peak MiB | X peak MiB | peak X/A [CI] | A anon MiB | X anon MiB | anon X/A [CI] | X anon B/op |", "|---|---|---|---|---|---|---|---|---|"]
    g = lambda x: "-" if x is None else "%.1f" % x  # noqa: E731
    ci = lambda st: "-" if st is None or st[1] is None else f"{st[1]:.3f} [{st[2]:.3f}, {st[3]:.3f}]"  # noqa: E731
    for fig in [f for f in FIGS if FIGS[f][1] != "info" or f == "n_cmd_update_notx"]:
        u = FIGS[fig][0]
        if not any(fig + "__hwm_mib" in r["val"] for r in runs.values()):
            continue
        for x in ARMS:
            v = [r["mem"][fig]["anon_b_per_op"] for (uu, a, k), r in runs.items() if uu == u and a == x and k >= 1 and fig in r["mem"] and r["mem"][fig].get("anon_b_per_op") is not None]
            md.append(f"| {fig} | {x} | {g(med_abs(u, 'A', fig + '__hwm_mib'))} | {g(med_abs(u, x, fig + '__hwm_mib'))} | {ci(stats(u, x, 'A', fig + '__hwm_mib'))} | {g(med_abs(u, 'A', fig + '__anon_mib'))} | {g(med_abs(u, x, fig + '__anon_mib'))} | "
                      f"{ci(stats(u, x, 'A', fig + '__anon_mib'))} | {g(statistics.median(v) if v else None)} |")
    names = ("SLOWER", "FASTER", "SAME", "UNRESOLVED", "PARITY-FAIL", "WEAK", "INVALID", "ERR")
    cnt = {k: sum(1 for (x, f), c in cells.items() if FIGS.get(f, (0, "info"))[1] != "info" and c[0] == k) for k in names}
    md += ["", "## Summary", "", "Gating cells (subject and controls, arms " + ", ".join(ARMS) + "): " + ", ".join(f"{k} {v}" for k, v in cnt.items()) + ".", "", "GATE: " + ("complete (no gating cell is WEAK, INVALID, PARITY-FAIL, ERR or MISSING)" if not gate_fail else "INCOMPLETE (" + ", ".join(gate_fail) + ")"), ""]
    md += [f"{u}: {v}" for u, v in verdict_lines.items()] + ["", "Runs without CHECK ok (kept on disk, left out of every figure):", ""] + (["- " + x for x in excluded[:40]] or ["- none"])
    md += ["", "**Result: " + (f"WEAK or INVALID ({len(weak)} item(s); first: " + "; ".join(weak[:5]) + "), not reportable until rerun." if weak else "ok (every gating cell has a verdict that is not WEAK or INVALID).") + "**"]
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
    def put(d, unit, arm, k, vals, digest="aaaa"):
        sfx = UNITS[unit]
        lines = [f"INFO arm unit={unit} arm={arm} backend=native version=x commit=x tree_ok=True cpus=2"]
        lines += [f"RESULT {f} {v:.6f} us" for f, v in vals.items()]
        for f in vals:
            if not f.endswith("_mean"):
                lines += [f"PARITY {f} ok {digest} -", f"INFO digest {f} {digest}"]
        lines.append(f"CHECK ok {unit}")
        with open(f"{d}/{unit}.{arm}.{k}.txt", "w") as fh:
            fh.write("\n".join(lines) + "\n")
        with open(f"{d}/{unit}.{arm}.{k}.meta", "w") as fh:
            fh.write(json.dumps({"t0": 1.0 + k, "t1": 2.0 + k, "pkg_c": 60, "throttle_ms": 0, "ncores": 2}))
        return sfx

    with tempfile.TemporaryDirectory() as tmp:
        d = os.path.join(tmp, "ab")
        os.makedirs(d)
        for k in range(13):
            for arm in "ABCDZ":
                jit = 0.01 * (k % 3)   # Z has the jitter of A, so the A/A ratio is exactly 1.000 and the figures test the verdict names, not the noise
                up = 84.0 * (1.26 if arm in "CD" else 1.0) + jit
                put(d, "n_crud", arm, k, {"n_cmd_insert": 89.0 + jit, "n_cmd_read": 50.0 + jit, "n_cmd_update": up, "n_cmd_delete": 180.0 + jit, "n_cmd_update_notx": 70.0 + jit})
                put(d, "n_crud1k", arm, k, {"n_cmd_insert_1k": 89.0 + jit, "n_cmd_read_1k": 50.0 + jit, "n_cmd_update_1k": 84.0 + jit, "n_cmd_delete_1k": 180.0 * (1.3 if arm == "B" else 1.0) + jit})
                put(d, "n_crudcell", arm, k, {"n_cmd_insert_cell": 89.0 + jit, "n_cmd_read_cell": 50.0 + jit, "n_cmd_update_cell": 84.0 * (1.3 if arm in "BCD" else 1.0) + jit, "n_cmd_delete_cell": 180.0 + jit, "n_cmd_neworder_cell": 300.0 + jit})
        env = dict(os.environ, SCORE_NOISE="none")
        p = subprocess.run([sys.executable, os.path.abspath(__file__), tmp], capture_output=True, text=True, env=env)
        assert "ONSET: C (26.11.1.post2)" in p.stdout, p.stdout[-3500:] + p.stderr[-1500:]
        assert "ONSET: none" in p.stdout and "GLOBAL SHIFT" not in p.stdout.split("**n_crud1k**")[0], p.stdout[-3500:]
        row = next(x for x in p.stdout.splitlines() if x.startswith("| n_cmd_update |"))
        assert "SLOWER" in row and "1.260" in row, row
        assert "| C (26.11.1.post2) vs B" in p.stdout and "DIFFER" in p.stdout
        assert "n_crudcell: ONSET: B (" in p.stdout and "n_cmd_update_cell" in p.stdout, p.stdout[-3500:]
        p2 = subprocess.run([sys.executable, os.path.abspath(__file__), os.path.join(tmp, "nowhere")], capture_output=True, text=True, env=env)
        assert p2.returncode == 2
        d2 = os.path.join(tmp, "only", "ab")   # an OUT that holds the cell unit alone (ab2): the absent units are neither scored nor gated
        os.makedirs(d2)
        for k in range(13):
            for arm in "ABCDZ":
                jit = 0.01 * (k % 3)
                put(d2, "n_crudcell", arm, k, {"n_cmd_insert_cell": 89.0 + jit, "n_cmd_read_cell": 50.0 + jit, "n_cmd_update_cell": 84.0 + jit, "n_cmd_delete_cell": 180.0 + jit})
        p3 = subprocess.run([sys.executable, os.path.abspath(__file__), os.path.join(tmp, "only")], capture_output=True, text=True, env=env)
        assert p3.returncode == 0 and "GATE: complete" in p3.stdout and "n_crudcell: ONSET: none" in p3.stdout and "**n_crud**" not in p3.stdout, p3.stdout[-2500:] + p3.stderr[-1500:]
        for tag, bf, cd, want in (("v2", 1.0, 1.3, "READING 2:"), ("v1", 1.3, 1.3, "READING 1:"), ("v3", 1.15, 1.3, "READING 3:"), ("v0", 1.0, 1.0, "NO READING")):   # the variant: B (CI-built), C and D (published) against A
            dv = os.path.join(tmp, tag, "ab")
            os.makedirs(dv)
            with open(os.path.join(tmp, tag, "wheel.txt"), "w") as fh:
                fh.write(f"A x B {CI_P3_SHA} C y D z isolate q units n_crudcell:ABCDZ")
            for k in range(13):
                for arm in "ABCDZ":
                    jit = 0.01 * (k % 3)
                    put(dv, "n_crudcell", arm, k, {"n_cmd_insert_cell": 89.0 + jit, "n_cmd_read_cell": 50.0 + jit, "n_cmd_update_cell": 84.0 * (bf if arm == "B" else cd if arm in "CD" else 1.0) + jit, "n_cmd_delete_cell": 180.0 + jit})
            pv = subprocess.run([sys.executable, os.path.abspath(__file__), os.path.join(tmp, tag)], capture_output=True, text=True, env=env)
            assert pv.returncode == 0 and "VARIANT " + want in pv.stdout and "ONSET:" not in pv.stdout and "26.11.1.post3 CI-BUILT" in pv.stdout, (tag, pv.stdout[-2500:] + pv.stderr[-1500:])
        def spread_case(tag, mult, read_extra=None, drop=None):
            dv = os.path.join(tmp, tag, "ab")
            os.makedirs(dv)
            with open(os.path.join(tmp, tag, "wheel.txt"), "w") as fh:
                fh.write("variant spread " + " ".join(f"{a} {i + 10:064x}" for i, a in enumerate("AZPBEFGH")) + " isolate q units n_crudcell:AZPBEFGH cell_isolate z")
            for k in range(15):
                for arm in "AZPBEFGH":
                    if arm == drop:
                        continue
                    jit = 0.01 * (k % 3)
                    put(dv, "n_crudcell", arm, k, {"n_cmd_insert_cell": 89.0 + jit, "n_cmd_read_cell": (50.0 + jit) * (read_extra or {}).get(arm, 1.0), "n_cmd_update_cell": 84.0 * mult.get(arm, 1.0) + jit, "n_cmd_delete_cell": 180.0 + jit})
            return subprocess.run([sys.executable, os.path.abspath(__file__), os.path.join(tmp, tag)], capture_output=True, text=True, env=env)
        s1 = spread_case("s1", {x: 1.3 for x in "PBEFGH"})
        assert s1.returncode == 0 and "SPREAD READING 1: NOT A BUILD EFFECT" in s1.stdout and "ONSET:" not in s1.stdout and "6 of 6 by the median" in s1.stdout and "GATE: complete" in s1.stdout, s1.stdout[-3500:] + s1.stderr[-1500:]
        s2 = spread_case("s2", {"P": 1.32, "B": 0.98, "E": 1.0, "F": 1.02, "G": 1.28, "H": 1.0}, {"G": 1.4})
        assert s2.returncode == 0 and "SPREAD READING 2: BUILD EFFECT" in s2.stdout, s2.stdout[-3500:] + s2.stderr[-1500:]
        assert "more than 5 percent: 2 of 6 by the median (P, G)" in s2.stdout and "more than 30 percent: 1 of 6 by the median (P)" in s2.stdout and "would have rejected 2 of 6 builds by the median (P, G)" in s2.stdout, s2.stdout[-3500:]
        assert "CONTROL MOVED MORE THAN UPDATE: arm G (R3): n_cmd_read_cell" in s2.stdout and "slowest against fastest build (arm P against arm B" in s2.stdout, s2.stdout[-3500:]
        s3 = spread_case("s3", {"P": 1.0, "B": 1.012, "E": 1.02, "F": 1.01, "G": 1.0, "H": 1.005})
        assert s3.returncode == 0 and "SPREAD READING 3: MIXED" in s3.stdout and "Control notes: none" in s3.stdout, s3.stdout[-3500:] + s3.stderr[-1500:]
        s4 = spread_case("s4", {"P": 1.3}, None, "H")
        assert "SPREAD NO READING" in s4.stdout and "H ERR" in s4.stdout and "SPREAD READING" not in s4.stdout.replace("SPREAD READING (README", ""), s4.stdout[-3500:] + s4.stderr[-1500:]
    print("score selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    else:
        main(os.path.abspath(sys.argv[1]))
