#!/usr/bin/env python3
"""REMOVE WHEN: the arrow-vector-fix-ab study (README.md here) is finished and its verdict is folded into the post1/post2 release record and the #347 thread.
score.py OUTDIR [--selftest]: turns OUTDIR/ab/<unit>.<arm>.<k>.{txt,meta} into per-figure rounds, runs tools/ab.py --noise on each pair (B vs A, and Z vs A in the two matched units), writes OUTDIR/ab-score.md (tables, the decision table and verdicts by the README rule),
OUTDIR/ab.txt (every ab.py output), OUTDIR/weak.txt (one line per weak, invalid or missing gating figure; empty = none) and prints the markdown. Exit 3 = a gating figure is WEAK or INVALID (the runner tops up until its cap), 0 = ok, 2 = no readable run.
Derived from score.py of bindings-post1-glue-ab-laptop-20261109. Arms: A = released 26.11.1 JVM wheel (reference), B = the vector-conversion fix tree (9914e93), Z = A again (A/A control, both units); `--reference` prints the probe's own figures (reference/probe-ab-score.md) as a markdown table. ab.py ratio = compared arm / A: below 1 = faster than A.

RULE (README.md sections 5 to 8, written before any timed run; the numbers below are those of the README):
  figures      j_<shape>_<call>_<regime>, shape g1 (df, INFO), e2, l3d, sc (ar), regime on | off; unit j_dur_<regime>; GATING = e2, l3d, sc in on and off (the decision reads e2 and l3d; sc is the non-vector control with its probe role); no anchor
  INVALID      a COLLISION, an arm identity failure, different cpu counts between runs, a digest that differs between runs of one figure, an A/A CI entirely outside [0.97, 1.03], or a regime that is not in force: in the on and off units every run's WAL record
               must show cfg_txwal, db_wal, gb_wal (when a GraphBatch was built) and the observed WAL bytes of the probe and of the measured phase at the regime's value (on: bytes written > 0, or < 0 only with a WAL file rotation in the phase, amendment 1a; off: exactly 0); or B did not take the matrix route (ROUTE record of e2 and l3d: convert=0, matrix>=1, f32_taken>=1), or the fix function is present on A or Z or absent on B
  WEAK         fewer than 10 clean pairs, or a CI wider than 0.10 x its median, or the same two tests failing for the unit's A/A (gating figures only); AMENDMENT 1b (README section 15): the width clauses are waived for a cell whose whole B/A CI lies beyond a
               verdict bound (hi < 0.90 or lo > 1.03), the pair counts stay, and the A/A CI must contain 1.00 or lie inside [0.90, 1.10] (weak_notes)
  WIN          CI upper < 0.90;  NO-CHANGE  CI inside [0.97, 1.03];  REGRESSION  CI lower > 1.03;  GRAY  otherwise (final)
  CONFOUNDED   not used: this study has no anchor
  INFO         j_g1_df_*: ratio, CI and clean pairs only
  decision     per shape (e2, l3d) from the on and off cells, then over both shapes (README section 8; undecided beats open beats closed-in-both beats read-the-cells): closed = NO-CHANGE or WIN, open = REGRESSION, partial = GRAY, undecided = WEAK, INVALID, ERR, missing. Memory: peak RSS and RssAnon B/A, equal when the CI lies inside [0.90, 1.10], higher when its lower end is above 1.10, lower when its upper end is below 0.90"""
import glob
import hashlib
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
SHAPES = ("g1", "e2", "l3d", "sc")
PRIMARY = ("e2", "l3d", "sc")
REGS = ("on", "off")
BAND, MEM_BAND = (0.97, 1.03), (0.90, 1.10)
WIN_BOUND = 0.90
Z_UNITS = ("j_dur_on", "j_dur_off")
REF = os.path.join(H, "reference", "probe-ab-score.md")   # the matched-durability probe's ab-score.md, a frozen read-only copy (a DIFFERENT study: B = post1 candidate-4)


def reference():
    """{figure: {a, b, ba, pairs, verdict, peak, anon}} read from the probe's ab-score.md (its Verdicts and Resource profile tables) by position of the table columns; {} when the copy is missing."""
    out = {}
    if not os.path.exists(REF):
        return out
    section = ""
    for line in open(REF, errors="replace"):
        if line.startswith("## "):
            section = line[3:].strip()
            continue
        if not line.startswith("| j_"):
            continue
        c = [x.strip() for x in line.strip().strip("|").split("|")]
        if section.startswith("Verdicts") and len(c) >= 8:
            out.setdefault(c[0], {}).update(a=c[2], b=c[3], ba=c[4], pairs=c[5], verdict=c[7])
        elif section.startswith("Resource profile") and len(c) >= 7:
            out.setdefault(c[0], {}).update(peak=c[3], anon=c[6])
    return out


def reference_table():
    """The probe's own figures for the units of this study, as a markdown table (generated, never typed). Printed by `score.py --reference`."""
    ref = reference()
    sha = hashlib.sha256(open(REF, "rb").read()).hexdigest() if os.path.exists(REF) else "missing"
    lines = [f"Source: `reference/probe-ab-score.md`, a copy of `../arrow-vertex-durability-matched-20261110/ab/ab-score.md` (sha256 `{sha}`), read by script.", "",
             "| figure | A median s | B median s | B/A [CI] | pairs | verdict | peak RSS B/A [CI] | RssAnon B/A [CI] |", "|---|---|---|---|---|---|---|---|"]
    for s in ("e2", "l3d", "sc", "g1"):
        for r in ("on", "off"):
            f = fig_name(s, r)
            x = ref.get(f)
            if x is None or "ba" not in x:
                lines.append(f"| `{f}` | - | - | - | - | missing | - | - |")
                continue
            lines.append(f"| `{f}` | {x['a']} | {x['b']} | {x['ba']} | {x['pairs']} | {x['verdict']} | {x.get('peak', '-')} | {x.get('anon', '-')} |")
    return "\n".join(lines)


def fig_name(shape, reg):
    return f"j_{shape}_{'df' if shape == 'g1' else 'ar'}_{reg}"


GATING = tuple(fig_name(s, r) for r in ("on", "off") for s in PRIMARY)
ANCHOR = ()
SHAPE_TEXT = {"g1": "g1 (scalars with strings and a unique index, insert_dataframe)", "e2": "e2 (64-float vector, 2 x 50,000 rows)", "l3d": "l3d (96-float vector, 10 x 10,000 rows)", "sc": "sc (numeric scalars only, 10 x 10,000 rows)"}


def role(fig):
    return "gating" if fig in GATING else ("anchor" if fig in ANCHOR else "info")


def parts_of(fig):
    m = re.match(r"^j_(g1|e2|l3d|sc)_(?:df|ar)_(on|off)$", fig)
    return (m.group(1), m.group(2)) if m else (None, None)


def unit_of(fig):
    s, r = parts_of(fig)
    return f"j_dur_{r}" if r else fig


def kv(text):
    return dict(x.split("=", 1) for x in text.split() if "=" in x)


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
        r = {"meta": json.load(open(meta)), "val": {}, "dig": {}, "wal": {}, "walstat": {}, "mem": {}, "route": {}}
        for m in re.finditer(r"^RESULT (\S+) (\S+) \S+", t, re.M):
            r["val"][m.group(1)] = float(m.group(2))
        for m in re.finditer(r"^INFO digest (\S+) (\S+)", t, re.M):
            r["dig"][m.group(1)] = m.group(2)
        for m in re.finditer(r"^WAL (\S+) (.*)$", t, re.M):
            r["wal"][m.group(1)] = kv(m.group(2))
        for m in re.finditer(r"^WALSTAT (\S+) (probe|measured) (.*)$", t, re.M):
            r["walstat"][(m.group(1), m.group(2))] = kv(m.group(3))
        for m in re.finditer(r"^MEM (\S+) (\{.*\})$", t, re.M):
            r["mem"][m.group(1)] = json.loads(m.group(2))
        for m in re.finditer(r"^ROUTE (\S+) (.*)$", t, re.M):
            r["route"][m.group(1)] = kv(m.group(2))
        m = re.search(r"^INFO arm (.*)$", t, re.M)
        r["info"] = kv(m.group(1)) if m else {}
        runs[(unit, arm, k)] = r
    return runs, errs, excluded


def regime_problems(r, fig, reg):
    """What the run's own records say against the regime of its unit: [] when the regime is in force (asis: only that the records exist and the WAL was observable)."""
    w, ms, mp = r["wal"].get(fig), r["walstat"].get((fig, "measured")), r["walstat"].get((fig, "probe"))
    if w is None or ms is None or mp is None:
        return ["no WAL record"]
    if reg == "asis":
        return ["WAL not observable (wal_obs unknown)"] if w.get("wal_obs") == "unknown" else []
    want = reg == "on"
    problems = []
    for key, ok in (("cfg_txwal", w.get("cfg_txwal") == str(want)), ("db_wal", w.get("db_wal") == str(want)), ("gb_wal", w.get("gb_wal") in (str(want), "na")), ("wal_obs", w.get("wal_obs") == ("on" if want else "off"))):
        if not ok:
            problems.append(f"{key}={w.get(key)} (regime {reg})")
    mb = ms.get("bytes")
    if mb is None or not re.fullmatch(r"-?\d+", mb):
        problems.append("measured WAL bytes unreadable")
    elif want:
        problems.extend(on_bytes_problems(int(mb), ms))
    elif int(mb) != 0:
        problems.append(f"measured WAL bytes {mb} (regime {reg})")
    return problems


def rotated(ms):
    """Evidence that a WAL file was rotated inside the measured phase: more than one txlog file at its end, or the engine's logFiles counter moved (README section 15, amendment 1a)."""
    def num(k):
        v = ms.get(k)
        return int(v) if v is not None and re.fullmatch(r"-?\d+", v) else None
    return (num("files") or 0) >= 2 or (num("logfiles") or 0) >= 1


def on_bytes_problems(b, ms):
    """The measured WAL byte delta with the WAL on (amendment 1a): above 0 is in force; below 0 is accepted only with evidence of a WAL file rotation (the engine's counter dips while a retired file waits for its drop); 0 or an unexplained negative is not."""
    if b > 0 or (b < 0 and rotated(ms)):
        return []
    return [f"measured WAL bytes {b} (regime on)" + ("" if b == 0 else " without a WAL file rotation (files < 2, logfiles < 1)")]


def weak_notes(n, med, lo, hi, za):
    """WEAK reasons of a gating cell ([] = not weak). Amendment 1b: when the whole B/A CI lies beyond a verdict bound (hi < 0.90 or lo > 1.03) the claim does not depend on the CI width, so both width clauses are waived for that cell;
    the pair counts (at least 10 clean pairs, B vs A and A/A) stay, and the A/A CI must then contain 1.00 or lie inside [0.90, 1.10]. Every other cell keeps the clauses of README section 5 unchanged."""
    notes = []
    beyond = med is not None and lo is not None and (hi < WIN_BOUND or lo > BAND[1])
    if med is None or n < 10:
        notes.append(f"{n} clean pairs (< 10)")
    elif not beyond and hi - lo > 0.10 * med:
        notes.append(f"CI [{lo:.3f}, {hi:.3f}] wider than 0.10 x median {med:.3f}")
    if za is not None:
        if za[1] is None or za[0] < 10:
            notes.append(f"A/A has {za[0]} clean pairs (< 10) or no ratio")
        elif beyond:
            if not (za[2] <= 1.0 <= za[3] or (za[2] >= MEM_BAND[0] and za[3] <= MEM_BAND[1])):
                notes.append(f"A/A CI [{za[2]:.3f}, {za[3]:.3f}] neither contains 1.00 nor lies inside [0.90, 1.10]")
        elif za[3] - za[2] > 0.10 * za[1]:
            notes.append(f"A/A CI wider than 0.10 x its median ({za[0]} clean pairs)")
    return notes


def route_problems(r, fig, arm):
    """B must take the matrix route in the vector shapes: the ROUTE record of e2 and l3d shows convert=0, matrix>=1, f32_taken>=1 (README section 6). Other shapes and arms: nothing required."""
    shape, _ = parts_of(fig)
    if arm != "B" or shape not in ("e2", "l3d"):
        return []
    v = r["route"].get(fig)
    if v is None:
        return ["no ROUTE record"]
    try:
        ok = int(v["convert"]) == 0 and int(v["matrix"]) >= 1 and int(v["f32_taken"]) >= 1
    except (KeyError, ValueError):
        return ["ROUTE record unreadable"]
    return [] if ok else [f"B did not take the matrix route (convert={v.get('convert')} matrix={v.get('matrix')} f32_taken={v.get('f32_taken')})"]


def main(O):
    D = os.path.join(O, "ab")
    runs, errs, excluded = parse(D)
    if not runs:
        print(f"score.py: no readable run in {D} (zero runs with CHECK ok): refusing")
        sys.exit(2)
    raw = []

    def rows_of(unit, arm, name, label):
        return [{"round": k, "arm": label, "value": r["val"][name], **r["meta"]} for (u, a, k), r in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])) if u == unit and a == arm and name in r["val"]]

    def pair(ref, cmp_, tag):
        """ab.py over two (unit, arm, figure) series, ref labelled A and cmp labelled B, paired by round: (clean pairs, median, lo, hi, collision) or None."""
        rows = rows_of(ref[0], ref[1], ref[2], "A") + rows_of(cmp_[0], cmp_[1], cmp_[2], "B")
        if not any(x["arm"] == "B" for x in rows) or not any(x["arm"] == "A" for x in rows):
            return None
        rows.sort(key=lambda x: (x["round"], x["arm"]))
        p = f"{D}/fig-{tag}.jsonl"
        with open(p, "w") as fh:
            fh.write("\n".join(json.dumps(x) for x in rows) + "\n")
        res = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
        raw.append(f"== {tag}\n{res}")
        n = int((re.search(r"clean pairs (\d+)", res) or [0, 0])[1])
        med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", res)
        return (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None, "COLLISION:" in res)

    def stats(unit, cmp_arm, name):
        return pair((unit, "A", name), (unit, cmp_arm, name), f"{unit}-{cmp_arm}vA-{name}")

    def med_abs(unit, arm, name):
        v = [r["val"][name] for (u, a, k), r in runs.items() if u == unit and a == arm and k >= 1 and name in r["val"]]
        return statistics.median(v) if v else None

    def wal_set(unit, arm, fig):
        return {(w.get("route"), w.get("commit"), w.get("db_wal"), w.get("gb_wal"), w.get("wal_obs")) for (u, a, k), r in runs.items() if u == unit and (a == arm or (arm == "A" and a == "Z"))
                for w in [r["wal"].get(fig)] if w}

    figs = sorted({n for r in runs.values() for n in r["val"] if "__" not in n})
    cpus = sorted({r["info"].get("cpus", "?") for r in runs.values()})
    bad_units = {}
    for (u, a, k), r in runs.items():
        want_f32 = "present" if a == "B" else "absent"
        if r["info"].get("tree_ok") != "True" or r["info"].get("backend") != "jvm" or r["info"].get("df_ok") != "True" or r["info"].get("f32") != want_f32:
            bad_units[u] = (f"arm identity failed in {u} arm {a} round {k} (tree_ok={r['info'].get('tree_ok')}, backend={r['info'].get('backend')}, df_ok={r['info'].get('df_ok')}, "
                            f"f32={r['info'].get('f32')}, wanted {want_f32})")
    if len(cpus) > 1:
        for u in {u for (u, a, k) in runs}:
            bad_units.setdefault(u, f"runs saw different cpu counts {cpus}")
    weak, cells = [], {}
    for fig in figs:
        u, rl = unit_of(fig), role(fig)
        shape, reg = parts_of(fig)
        ba = stats(u, "B", fig)
        za = stats(u, "Z", fig) if u in Z_UNITS else None
        if ba is None:
            who = [x for x in ("A", "B") if (fig, x) in errs]
            note = "; ".join(f"{x}: {errs[(fig, x)]}" for x in who) or "no paired runs"
            cells[fig] = ("ERR", None, note, rl, None)
            if rl != "info":
                weak.append(f"{fig}: ERR {note}")
            continue
        n, med, lo, hi, coll = ba
        dig = {r["dig"][fig] for (uu, a, k), r in runs.items() if uu == u and fig in r["dig"]}
        notes, code = [], None
        prob = sorted({f"arm {a} round {k}: " + "; ".join(pr) for (uu, a, k), r in sorted(runs.items(), key=lambda kv: (kv[0][1], kv[0][2])) if uu == u and fig in r["val"] for pr in [regime_problems(r, fig, reg) + route_problems(r, fig, a)] if pr})
        if u in bad_units:
            code, notes = "INVALID", [bad_units[u]]
        elif coll or (za is not None and za[4]):
            code, notes = "INVALID", ["COLLISION"]
        elif len(dig) > 1:
            code, notes = "INVALID", [f"{len(dig)} different digests between runs"]
        elif za is not None and za[1] is not None and (za[3] < BAND[0] or za[2] > BAND[1]):
            code, notes = "INVALID", [f"A/A CI [{za[2]:.3f}, {za[3]:.3f}] lies outside [{BAND[0]}, {BAND[1]}]"]
        elif prob:
            code, notes = "INVALID", [f"WAL regime {reg} not in force or the fix route not taken in {len(prob)} run(s); first: {prob[0]}"]
        if code is None and rl == "anchor":
            wa, wb = wal_set(u, "A", fig), wal_set(u, "B", fig)
            code, notes = "CONFOUNDED", [f"WAL record A {sorted(wa)} B {sorted(wb)}"]
        if code is None and rl == "gating":
            notes.extend(weak_notes(n, med, lo, hi, za))
            if notes:
                code = "WEAK"
        if code is None:
            if rl == "info":
                code = "INFO"
            elif hi < 0.90:
                code = "WIN"
            elif lo >= BAND[0] and hi <= BAND[1]:
                code = "NO-CHANGE"
            elif lo > BAND[1]:
                code = "REGRESSION"
            else:
                code = "GRAY"
        cells[fig] = (code, (n, med, lo, hi), "; ".join(notes), rl, za)
        if code in ("WEAK", "INVALID") and rl == "gating":
            weak.append(f"{fig}: {code} {'; '.join(notes)}")
    for f in GATING:
        if f not in cells:
            weak.append(f"{f}: MISSING (no run produced it)")
    ncl = sorted({k for (u, a, k) in runs})
    f3 = lambda x: "-" if x is None else ("%.3f" % x if x < 100 else "%.1f" % x)  # noqa: E731
    md = ["# ab.py score: the vector-conversion fix tree (B, commit 9914e93) against the released 26.11.1 JVM wheel (A, Z), Arrow vertex loads, WAL matched both ways\n",
          f"Kept runs: {len(runs)} (rounds {ncl[0]}..{ncl[-1]}); runs without CHECK ok: {len(excluded)}; cpus seen: {', '.join(cpus)}; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the fix is faster. Rule: README sections 5 to 9, amended by section 15 (amendment 1).\n",
          "## Verdicts (B/A median [95% CI], clean pairs, A/A = Z/A)\n", "| figure | role | A median s | B median s | B/A [CI] | pairs | A/A [CI] | verdict | note |", "|---|---|---|---|---|---|---|---|---|"]
    for fig in figs:
        c = cells[fig]
        u = unit_of(fig)
        a_s, b_s = med_abs(u, "A", fig), med_abs(u, "B", fig)
        if c[1] is None or c[1][1] is None:
            md.append(f"| {fig} | {c[3]} | {f3(a_s)} | {f3(b_s)} | - | - | - | {c[0]} | {c[2]} |")
            continue
        n, med, lo, hi = c[1]
        za = c[4]
        zs = "-" if za is None or za[1] is None else f"{za[1]:.3f} [{za[2]:.3f}, {za[3]:.3f}]"
        label = "DURABILITY-CONFOUNDED" if c[0] == "CONFOUNDED" else c[0]
        md.append(f"| {fig} | {c[3]} | {f3(a_s)} | {f3(b_s)} | {med:.3f} [{lo:.3f}, {hi:.3f}] | {n} | {zs} | {label} | {c[2]} |")
    def ci(st):
        return "-" if st is None or st[1] is None else f"{st[1]:.3f} [{st[2]:.3f}, {st[3]:.3f}] ({st[0]} pairs)"
    md += ["", "## WAL records (read in an untimed probe before the measured calls; route, commit, database flag, GraphBatch flag, observed WAL, with the bytes the engine wrote in the probe and in the measured phase, median of rounds >= 1)\n",
           "| figure | A | B | A WAL bytes probe / measured | B WAL bytes probe / measured |", "|---|---|---|---|---|"]

    def wbytes(u, arm, fig, which):
        v = [int(r["walstat"][(fig, which)]["bytes"]) for (uu, a, k), r in runs.items() if uu == u and a == arm and k >= 1 and (fig, which) in r["walstat"] and re.fullmatch(r"-?\d+", r["walstat"][(fig, which)].get("bytes", ""))]
        return statistics.median(v) if v else None
    for fig in figs:
        u = unit_of(fig)
        wa, wb = wal_set(u, "A", fig), wal_set(u, "B", fig)
        if wa or wb:
            md.append(f"| {fig} | {'; '.join(sorted(' '.join(str(y) for y in x) for x in wa)) or '-'} | {'; '.join(sorted(' '.join(str(y) for y in x) for x in wb)) or '-'} | "
                      f"{f3(wbytes(u, 'A', fig, 'probe'))} / {f3(wbytes(u, 'A', fig, 'measured'))} | {f3(wbytes(u, 'B', fig, 'probe'))} / {f3(wbytes(u, 'B', fig, 'measured'))} |")
    md += ["", "## Route records (the same untimed 500-row probe: core.convert_python_to_java calls, FloatVectors.Matrix constructions, dataframe._float32_matrix calls and takes; A and Z have no _float32_matrix; medians over all runs of the arm)\n",
           "| figure | A convert / matrix | B convert / matrix | B f32 calls / taken |", "|---|---|---|---|"]

    def route_med(u, arm, fig, key):
        v = [int(r["route"][fig][key]) for (uu, a, k), r in runs.items() if uu == u and (a == arm or (arm == "A" and a == "Z")) and fig in r["route"] and re.fullmatch(r"\d+", r["route"][fig].get(key, ""))]
        return statistics.median(v) if v else None
    for fig in figs:
        u = unit_of(fig)
        md.append(f"| {fig} | {f3(route_med(u, 'A', fig, 'convert'))} / {f3(route_med(u, 'A', fig, 'matrix'))} | {f3(route_med(u, 'B', fig, 'convert'))} / {f3(route_med(u, 'B', fig, 'matrix'))} | "
                  f"{f3(route_med(u, 'B', fig, 'f32_calls'))} / {f3(route_med(u, 'B', fig, 'f32_taken'))} |")
    md += ["", "## Resource profile (INFO): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per loaded row and the JVM heap committed at the end (medians over rounds >= 1)\n",
           "| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/row | B anon B/row | A JVM heap committed MiB | B JVM heap committed MiB | A JVM heap used MiB | B JVM heap used MiB |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]

    def mem_med(u, arm, fig, getter):
        v = []
        for (uu, a, k), r in runs.items():
            if uu == u and a == arm and k >= 1 and fig in r["mem"]:
                x = getter(r["mem"][fig])
                if x is not None:
                    v.append(x)
        return statistics.median(v) if v else None
    g = lambda x: "-" if x is None else "%.1f" % x  # noqa: E731
    mem = {}
    for fig in figs:
        u = unit_of(fig)
        sp, sa = stats(u, "B", fig + "__hwm_mib"), stats(u, "B", fig + "__anon_mib")
        mem[fig] = (sp, sa)
        md.append(f"| {fig} | {g(med_abs(u, 'A', fig + '__hwm_mib'))} | {g(med_abs(u, 'B', fig + '__hwm_mib'))} | {ci(sp)} | {g(med_abs(u, 'A', fig + '__anon_mib'))} | {g(med_abs(u, 'B', fig + '__anon_mib'))} | {ci(sa)} | "
                  f"{g(mem_med(u, 'A', fig, lambda x: x.get('anon_b_per_row')))} | {g(mem_med(u, 'B', fig, lambda x: x.get('anon_b_per_row')))} | "
                  f"{g(mem_med(u, 'A', fig, lambda x: x.get('jvm', {}).get('heap_committed_mib')))} | {g(mem_med(u, 'B', fig, lambda x: x.get('jvm', {}).get('heap_committed_mib')))} | "
                  f"{g(mem_med(u, 'A', fig, lambda x: x.get('jvm', {}).get('heap_used_mib')))} | {g(mem_med(u, 'B', fig, lambda x: x.get('jvm', {}).get('heap_used_mib')))} |")

    def speed_state(fig):
        c = cells.get(fig)
        if c is None or c[0] in ("WEAK", "INVALID", "ERR"):
            return "undecided"
        return {"NO-CHANGE": "closed", "WIN": "closed", "REGRESSION": "open", "GRAY": "partial"}.get(c[0], "undecided")

    def mem_state(st):
        if st is None or st[1] is None or st[0] < 10:
            return "undecided"
        return "equal" if st[2] >= MEM_BAND[0] and st[3] <= MEM_BAND[1] else ("higher" if st[2] > MEM_BAND[1] else ("lower" if st[3] < MEM_BAND[0] else "open"))

    def outcome(on, off):
        if "undecided" in (on, off):
            return "NOT DECIDED: a matched cell is WEAK, INVALID, ERR or missing; rerun, report nothing"
        if "open" in (on, off):
            return "OPEN: the fix does not close the gap in this shape; B/A and its interval are the answer to how far it moved"
        if on == "closed" and off == "closed":
            return "CLOSED in both regimes"
        return "READ THE CELL: one matched cell is closed and the other is GRAY; no claim"
    ref = reference()
    cs = lambda c: "-" if c is None or c[1] is None or c[1][1] is None else f"{c[1][1]:.3f} [{c[1][2]:.3f}, {c[1][3]:.3f}] {c[0]}"  # noqa: E731
    md += ["", "## Decision table (README section 8): speed (e2 and l3d decide; closed = NO-CHANGE or WIN, open = REGRESSION, partial = GRAY, undecided = WEAK, INVALID, ERR or missing)", "",
           "| shape | WAL on both B/A | WAL off both B/A | outcome |", "|---|---|---|---|"]
    states = {}
    for s in PRIMARY:
        on, off = speed_state(fig_name(s, "on")), speed_state(fig_name(s, "off"))
        states[s] = (on, off)
        md.append(f"| {s} | {cs(cells.get(fig_name(s, 'on')))} | {cs(cells.get(fig_name(s, 'off')))} | {outcome(on, off)} |")
    flat = [x for s in ("e2", "l3d") for x in states.get(s, ("undecided", "undecided"))]
    if "undecided" in flat:
        overall = "NOT DECIDED (a gating cell of e2 or l3d is WEAK, INVALID, ERR or missing): rerun, report nothing"
    elif "open" in flat:
        overall = "THE FIX DOES NOT CLOSE THE GAP: at least one matched cell of e2 or l3d is a REGRESSION; its B/A and interval are the answer to how far B/A moved (the REFERENCE below is a different study: no claim from it)"
    elif all(x == "closed" for x in flat):
        overall = "FIX CONFIRMED: e2 and l3d are closed in both WAL regimes; ship it in post2"
    else:
        overall = "READ THE CELLS: no cell of e2 or l3d is open and not all four are closed; no claim"
    sc_on, sc_off = states.get("sc", ("undecided", "undecided"))
    md += ["", f"**Decision (e2 and l3d, WAL on and off): {overall}.**", "",
           f"Control sc (non-vector, probe role gating, not part of the decision): WAL on {sc_on}, WAL off {sc_off}. g1 is INFO.", "",
           "## REFERENCE: the matched-durability probe's own B/A for the same units (a DIFFERENT study: B was the post1 candidate-4 JVM wheel, another day, its own A/A; read from reference/probe-ab-score.md by script; NO cross-study claim is made from this table)", "",
           "| figure | probe B/A [CI] (pairs) | probe verdict | this study B/A [CI] (pairs) | this study verdict |", "|---|---|---|---|---|"]
    for fig in figs:
        x, c = ref.get(fig), cells.get(fig)
        px = "-" if x is None or "ba" not in x else f"{x['ba']} ({x['pairs']})"
        tx = "-" if c is None or c[1] is None or c[1][1] is None else f"{c[1][1]:.3f} [{c[1][2]:.3f}, {c[1][3]:.3f}] ({c[1][0]})"
        md.append(f"| {fig} | {px} | {'-' if x is None else x.get('verdict', '-')} | {tx} | {'-' if c is None else c[0]} |")
    md += ["", "## Decision table: memory (INFO; equal = CI inside [0.90, 1.10], higher = lower end above 1.10, lower = upper end below 0.90, open = otherwise; the probe's REFERENCE peak and RssAnon B/A of the same cell beside it, a different study)", "",
           "| shape | regime | peak RSS B/A [CI] | peak | RssAnon B/A [CI] | anon | probe REFERENCE peak B/A | probe REFERENCE anon B/A |", "|---|---|---|---|---|---|---|---|"]
    for s in PRIMARY:
        for r in REGS:
            sp, sa = mem.get(fig_name(s, r), (None, None))
            x = ref.get(fig_name(s, r)) or {}
            md.append(f"| {s} | {r} | {ci(sp)} | {mem_state(sp)} | {ci(sa)} | {mem_state(sa)} | {x.get('peak', '-')} | {x.get('anon', '-')} |")
    cnt = {k: sum(1 for c in cells.values() if c[0] == k) for k in ("WIN", "NO-CHANGE", "REGRESSION", "GRAY", "WEAK", "INVALID", "CONFOUNDED", "ERR", "INFO")}
    md += ["", "## Summary", "", ", ".join(f"{k} {v}" for k, v in cnt.items()) + ".", ""]
    md += ["Runs without CHECK ok (kept on disk, left out of every figure):", ""] + (["- " + x for x in excluded[:40]] or ["- none"])
    md += ["", "**Result: " + (f"WEAK or INVALID ({len(weak)} item(s); first: " + "; ".join(weak[:5]) + "), not reportable until rerun." if weak else "ok (every gating figure has a verdict that is not WEAK or INVALID).") + "**"]
    md.append("ok" if not weak else f"WEAK {len(weak)}")
    if os.environ.get("SCORE_LABEL"):
        md.insert(0, "**" + os.environ["SCORE_LABEL"] + "**\n")
    with open(f"{O}/ab-score.md", "w") as fh:
        fh.write("\n".join(md) + "\n")
    with open(f"{O}/ab.txt", "w") as fh:
        fh.write("\n".join(raw))
    with open(f"{O}/weak.txt", "w") as fh:
        fh.write("".join(w + "\n" for w in weak))
    print("\n".join(md))
    sys.exit(3 if weak else 0)


def selftest():
    def write_run(d, unit, arm, k, fig, value, wal_obs, mbytes, reg, convert=0, files=1, logfiles=None):
        want = reg == "on"
        txt = (f"INFO arm unit={unit} arm={arm} backend=jvm tree_ok=True df_ok=True f32={'present' if arm == 'B' else 'absent'} version=x cpus=2\nRESULT {fig} {value:.6f} s\nRESULT {fig}__hwm_mib 300.0 MiB\nRESULT {fig}__anon_mib 200.0 MiB\n"
               f"WAL {fig} regime={reg} route=insert_columns commit=commit_every=10000 db_wal={want} gb_wal=na cfg_txwal={want} wal_obs={wal_obs}\n"
               f"ROUTE {fig} rows=500 convert={convert if arm == 'B' else 0} matrix={1 if arm == 'B' else 0} f32_calls={1 if arm == 'B' else 'na'} f32_taken={1 if arm == 'B' else 'na'}\n"
               f"WALSTAT {fig} probe bytes=1000 pages=2 files=1\nWALSTAT {fig} measured bytes={mbytes} pages=2 files={files}{'' if logfiles is None else f' logfiles={logfiles}'}\nINFO digest {fig} abcdef0123456789\nCHECK ok {unit}\n")
        with open(f"{d}/{unit}.{arm}.{k}.txt", "w") as fh:
            fh.write(txt)
        with open(f"{d}/{unit}.{arm}.{k}.meta", "w") as fh:
            fh.write(json.dumps({"t0": 1.0 + k, "t1": 2.0 + k, "pkg_c": 60, "throttle_ms": 0, "ncores": 2}))
    env = dict(os.environ, SCORE_NOISE="none")
    with tempfile.TemporaryDirectory() as tmp:
        d = os.path.join(tmp, "ab")
        os.makedirs(d)
        fig = fig_name("e2", "on")
        for k in range(13):
            for arm, base in (("A", 10.0), ("B", 10.1), ("Z", 10.0)):
                write_run(d, "j_dur_on", arm, k, fig, base + 0.01 * ((k + (1 if arm == "Z" else 0)) % 3), "on", 5000, "on")
        p = subprocess.run([sys.executable, os.path.abspath(__file__), tmp], capture_output=True, text=True, env=env)
        line = [x for x in p.stdout.splitlines() if x.startswith(f"| {fig} |")]
        assert line and " NO-CHANGE " in line[0], p.stdout[-3000:] + p.stderr[-1000:]
        assert p.returncode == 3, p.returncode   # the other gating figures are missing
        assert "j_l3d_ar_on: MISSING" in open(os.path.join(tmp, "weak.txt")).read()
        write_run(d, "j_dur_on", "B", 4, fig, 10.1, "off", 0, "on")   # a run whose regime is not in force: the figure is INVALID
        p2 = subprocess.run([sys.executable, os.path.abspath(__file__), tmp], capture_output=True, text=True, env=env)
        line2 = [x for x in p2.stdout.splitlines() if x.startswith(f"| {fig} |")]
        assert line2 and " INVALID " in line2[0] and "not in force" in line2[0], p2.stdout[-3000:]
        write_run(d, "j_dur_on", "B", 4, fig, 10.1, "on", -5000, "on", files=2)   # amendment 1a: a negative byte count with a WAL file rotation is not a regime failure
        pn = subprocess.run([sys.executable, os.path.abspath(__file__), tmp], capture_output=True, text=True, env=env)
        ln = [x for x in pn.stdout.splitlines() if x.startswith(f"| {fig} |")]
        assert ln and " INVALID " not in ln[0] and " NO-CHANGE " in ln[0], pn.stdout[-3000:]
        write_run(d, "j_dur_on", "B", 4, fig, 10.1, "on", -5000, "on", files=1)   # the same negative count without a rotation: INVALID
        pm = subprocess.run([sys.executable, os.path.abspath(__file__), tmp], capture_output=True, text=True, env=env)
        lm = [x for x in pm.stdout.splitlines() if x.startswith(f"| {fig} |")]
        assert lm and " INVALID " in lm[0] and "without a WAL file rotation" in lm[0], pm.stdout[-3000:]
        write_run(d, "j_dur_on", "B", 4, fig, 10.1, "on", 0, "on", files=1, logfiles=0)   # zero bytes with the WAL on: INVALID
        pz = subprocess.run([sys.executable, os.path.abspath(__file__), tmp], capture_output=True, text=True, env=env)
        lz = [x for x in pz.stdout.splitlines() if x.startswith(f"| {fig} |")]
        assert lz and " INVALID " in lz[0], pz.stdout[-3000:]
        write_run(d, "j_dur_on", "B", 4, fig, 10.1, "on", -5000, "on", files=1, logfiles=1)   # a rotation seen by the logFiles counter alone is accepted
        pl = subprocess.run([sys.executable, os.path.abspath(__file__), tmp], capture_output=True, text=True, env=env)
        ll = [x for x in pl.stdout.splitlines() if x.startswith(f"| {fig} |")]
        assert ll and " INVALID " not in ll[0], pl.stdout[-3000:]
        assert regime_problems({"wal": {"f": {"cfg_txwal": "False", "db_wal": "False", "gb_wal": "na", "wal_obs": "off"}}, "walstat": {("f", "measured"): {"bytes": "-5", "files": "0"}, ("f", "probe"): {"bytes": "0"}}}, "f", "off")
        assert not regime_problems({"wal": {"f": {"cfg_txwal": "False", "db_wal": "False", "gb_wal": "na", "wal_obs": "off"}}, "walstat": {("f", "measured"): {"bytes": "0", "files": "0"}, ("f", "probe"): {"bytes": "0"}}}, "f", "off")
        write_run(d, "j_dur_on", "B", 4, fig, 10.1, "on", 5000, "on")   # round 4 restored
        write_run(d, "j_dur_on", "B", 5, fig, 10.1, "on", 5000, "on", convert=500)   # a B run that converted per row: the fix route is not taken
        p4 = subprocess.run([sys.executable, os.path.abspath(__file__), tmp], capture_output=True, text=True, env=env)
        line4 = [x for x in p4.stdout.splitlines() if x.startswith(f"| {fig} |")]
        assert line4 and " INVALID " in line4[0] and "matrix route" in line4[0], p4.stdout[-3000:]
        ref = reference()
        assert all(ref.get(fig_name(s, r), {}).get("ba") for s in SHAPES for r in REGS), sorted(ref)
        p3 = subprocess.run([sys.executable, os.path.abspath(__file__), os.path.join(tmp, "nowhere")], capture_output=True, text=True, env=env)
        assert p3.returncode == 2
    # amendment 1b: the width clauses are waived only when the whole B/A CI lies beyond a verdict bound; the pair counts and the A/A condition stay
    z_ok = (20, 1.04, 0.98, 1.19, False)
    assert weak_notes(20, 0.25, 0.20, 0.29, z_ok) == []            # WIN side, wide CI, A/A contains 1.00: not weak
    assert weak_notes(20, 1.40, 1.20, 1.60, z_ok) == []            # REGRESSION side, wide CI: not weak
    assert weak_notes(20, 1.50, 1.04, 2.00, z_ok) == []            # CI lower bound just above 1.03: beyond
    assert weak_notes(20, 1.00, 0.90, 1.10, z_ok)                  # a CI around 1.00 keeps the width clause
    assert weak_notes(20, 0.95, 0.80, 1.05, (20, 1.0, 0.99, 1.01, False)) and "wider" in weak_notes(20, 0.95, 0.80, 1.05, (20, 1.0, 0.99, 1.01, False))[0]   # not beyond (hi >= 0.90): width clause stays
    assert any("clean pairs" in x for x in weak_notes(9, 0.25, 0.20, 0.29, z_ok))              # fewer than 10 pairs stays WEAK
    assert any("A/A has 9" in x for x in weak_notes(20, 0.25, 0.20, 0.29, (9, 1.0, 0.99, 1.01, False)))   # fewer than 10 A/A pairs stays WEAK
    assert any("neither contains" in x for x in weak_notes(20, 0.25, 0.20, 0.29, (20, 1.10, 1.02, 1.20, False)))   # A/A CI [1.02, 1.20]: not 1.00, not inside [0.90, 1.10]
    assert weak_notes(20, 0.25, 0.20, 0.29, (20, 1.05, 1.01, 1.09, False)) == []                  # A/A CI inside [0.90, 1.10] without 1.00: accepted
    assert any("A/A CI wider" in x for x in weak_notes(20, 1.00, 0.97, 1.03, (20, 1.0, 0.90, 1.10, False)))   # not beyond: the A/A width clause stays
    with tempfile.TemporaryDirectory() as tmp2:   # end to end: a WIN with a CI wider than 0.10 x its median is WIN, not WEAK
        d2 = os.path.join(tmp2, "ab")
        os.makedirs(d2)
        fig2 = fig_name("e2", "on")
        for k in range(13):
            for arm in ("A", "Z", "B"):
                v = 2.5 + 0.35 * (((k * 7) % 5) - 2) / 2.0 if arm == "B" else 10.0 + 0.01 * ((k + (1 if arm == "Z" else 0)) % 3)
                write_run(d2, "j_dur_on", arm, k, fig2, v, "on", 5000, "on")
        p5 = subprocess.run([sys.executable, os.path.abspath(__file__), tmp2], capture_output=True, text=True, env=env)
        l5 = [x for x in p5.stdout.splitlines() if x.startswith(f"| {fig2} |")]
        assert l5 and " WIN " in l5[0], p5.stdout[-3000:]
    print("score selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    elif "--reference" in sys.argv:
        print(reference_table())
    else:
        main(os.path.abspath(sys.argv[1]))
