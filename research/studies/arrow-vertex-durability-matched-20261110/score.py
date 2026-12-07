#!/usr/bin/env python3
"""REMOVE WHEN: the arrow-vertex-durability-matched study (README.md here) is finished and its verdict is folded into the post1 release record and the #335 thread.
score.py OUTDIR [--selftest]: turns OUTDIR/ab/<unit>.<arm>.<k>.{txt,meta} into per-figure rounds, runs tools/ab.py --noise on each pair (B vs A, and Z vs A in the two matched units), writes OUTDIR/ab-score.md (tables, the decision table and verdicts by the README rule),
OUTDIR/ab.txt (every ab.py output), OUTDIR/weak.txt (one line per weak, invalid or missing gating figure; empty = none) and prints the markdown. Exit 3 = a gating figure is WEAK or INVALID (the runner tops up until its cap), 0 = ok, 2 = no readable run.
Derived from score.py of bindings-post1-glue-ab-laptop-20261109. Arms: A = released 26.11.1 JVM wheel (reference), B = candidate, Z = A again (A/A control, the matched units only). ab.py ratio = compared arm / A: below 1 = faster than A.

RULE (README.md sections 5 to 8, written before any timed run; the numbers below are those of the README):
  figures      j_<shape>_<call>_<regime>, shape g1 (df, INFO), e2, l3d, sc (ar), regime asis | on | off; unit j_dur_<regime>; GATING = e2, l3d, sc in on and off; ANCHOR (confounded by construction) = e2, l3d, sc in asis
  INVALID      a COLLISION, an arm identity failure, different cpu counts between runs, a digest that differs between runs of one figure, an A/A CI entirely outside [0.97, 1.03], or a regime that is not in force: in the on and off units every run's WAL record
               must show cfg_txwal, db_wal, gb_wal (when a GraphBatch was built) and the observed WAL bytes of the probe and of the measured phase at the regime's value (on: bytes written > 0; off: 0); asis needs the records to exist
  WEAK         fewer than 10 clean pairs, or a CI wider than 0.10 x its median, or the same two tests failing for the unit's A/A (gating figures only)
  WIN          CI upper < 0.90;  NO-CHANGE  CI inside [0.97, 1.03];  REGRESSION  CI lower > 1.03;  GRAY  otherwise (final)
  CONFOUNDED   the anchor figures: printed as DURABILITY-CONFOUNDED with the interval and the WAL records, never WIN or REGRESSION
  INFO         j_g1_df_*, the two WAL-cost rows: ratio, CI and clean pairs only
  decision     per shape from the on and off cells (README section 9): closed = NO-CHANGE or WIN, open = REGRESSION, partial = GRAY, undecided = WEAK, INVALID, ERR, missing. Memory: peak RSS and RssAnon B/A, equal when the CI lies inside [0.90, 1.10], higher when its lower end is above 1.10, lower when its upper end is below 0.90"""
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
NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")   # SCORE_NOISE=none: smoke runs and the selftest
SHAPES = ("g1", "e2", "l3d", "sc")
PRIMARY = ("e2", "l3d", "sc")
REGS = ("asis", "on", "off")
BAND, MEM_BAND = (0.97, 1.03), (0.90, 1.10)
Z_UNITS = ("j_dur_on", "j_dur_off")


def fig_name(shape, reg):
    return f"j_{shape}_{'df' if shape == 'g1' else 'ar'}_{reg}"


GATING = tuple(fig_name(s, r) for r in ("on", "off") for s in PRIMARY)
ANCHOR = tuple(fig_name(s, "asis") for s in PRIMARY)
SHAPE_TEXT = {"g1": "g1 (scalars with strings and a unique index, insert_dataframe)", "e2": "e2 (64-float vector, 2 x 50,000 rows)", "l3d": "l3d (96-float vector, 10 x 10,000 rows)", "sc": "sc (numeric scalars only, 10 x 10,000 rows)"}


def role(fig):
    return "gating" if fig in GATING else ("anchor" if fig in ANCHOR else "info")


def parts_of(fig):
    m = re.match(r"^j_(g1|e2|l3d|sc)_(?:df|ar)_(asis|on|off)$", fig)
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
        r = {"meta": json.load(open(meta)), "val": {}, "dig": {}, "wal": {}, "walstat": {}, "mem": {}}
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
    elif (int(mb) > 0) != want:
        problems.append(f"measured WAL bytes {mb} (regime {reg})")
    return problems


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
        if r["info"].get("tree_ok") != "True" or r["info"].get("backend") != "jvm":
            bad_units[u] = f"arm identity failed in {u} arm {a} round {k} (tree_ok={r['info'].get('tree_ok')}, backend={r['info'].get('backend')})"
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
        prob = sorted({f"arm {a} round {k}: " + "; ".join(pr) for (uu, a, k), r in sorted(runs.items(), key=lambda kv: (kv[0][1], kv[0][2])) if uu == u and fig in r["val"] for pr in [regime_problems(r, fig, reg)] if pr})
        if u in bad_units:
            code, notes = "INVALID", [bad_units[u]]
        elif coll or (za is not None and za[4]):
            code, notes = "INVALID", ["COLLISION"]
        elif len(dig) > 1:
            code, notes = "INVALID", [f"{len(dig)} different digests between runs"]
        elif za is not None and za[1] is not None and (za[3] < BAND[0] or za[2] > BAND[1]):
            code, notes = "INVALID", [f"A/A CI [{za[2]:.3f}, {za[3]:.3f}] lies outside [{BAND[0]}, {BAND[1]}]"]
        elif prob:
            code, notes = "INVALID", [f"WAL regime {reg} not in force in {len(prob)} run(s); first: {prob[0]}"]
        if code is None and rl == "anchor":
            wa, wb = wal_set(u, "A", fig), wal_set(u, "B", fig)
            code, notes = "CONFOUNDED", [f"WAL record A {sorted(wa)} B {sorted(wb)}"]
        if code is None and rl == "gating":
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
    md = ["# ab.py score: matched durability, the released 26.11.1 JVM wheel (A, Z) against the post1 candidate-4 JVM wheel (B), Arrow vertex loads\n",
          f"Kept runs: {len(runs)} (rounds {ncl[0]}..{ncl[-1]}); runs without CHECK ok: {len(excluded)}; cpus seen: {', '.join(cpus)}; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster. Rule: README sections 5 to 9.\n",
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
    md += ["", "## WAL cost of each route (INFO, same arm in two units, paired by round: below 1.00 = the first named condition is faster)\n", "| shape | A with WAL on / A as shipped | B with WAL off / B as shipped |", "|---|---|---|"]

    def ci(st):
        return "-" if st is None or st[1] is None else f"{st[1]:.3f} [{st[2]:.3f}, {st[3]:.3f}] ({st[0]} pairs)"
    for s in PRIMARY:
        a_on = pair(("j_dur_asis", "A", fig_name(s, "asis")), ("j_dur_on", "A", fig_name(s, "on")), f"xA-on-v-asis-{s}")
        b_off = pair(("j_dur_asis", "B", fig_name(s, "asis")), ("j_dur_off", "B", fig_name(s, "off")), f"xB-off-v-asis-{s}")
        md.append(f"| {s} | {ci(a_on)} | {ci(b_off)} |")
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
            return "NOT DECIDED: a matched cell is WEAK, INVALID or missing; rerun before any reading"
        if on == "closed" and off == "closed":
            return "DURABILITY ONLY: with the WAL matched the gap is gone in both regimes; no glue fix on speed"
        if on == "closed" and off == "open":
            return "WAL ON CLOSES, WAL OFF DOES NOT: the conversion costs time that only shows without the WAL; secondary fix target and a missing WAL-off route on insert_arrow"
        if on == "open" and off == "closed":
            return "WAL ON DOES NOT CLOSE, WAL OFF DOES: the candidate's durable path (10,000-row transactions) costs more than the released durable path; fix target is the commit size or transaction path, not the conversion"
        if on == "open" and off == "open":
            return "GLUE: the gap stays with the WAL matched both ways; the Arrow-to-columns conversion is a fix target"
        return "PARTIAL: at least one matched cell is GRAY; read the intervals, no fix is justified on this alone"
    md += ["", "## Decision table (README section 9): speed", "", "| shape | as shipped B/A (anchor) | WAL on both B/A | WAL off both B/A | share of the as-shipped gap explained by the WAL (on) | outcome |", "|---|---|---|---|---|---|"]
    states = {}
    for s in PRIMARY:
        ca, con, coff = cells.get(fig_name(s, "asis")), cells.get(fig_name(s, "on")), cells.get(fig_name(s, "off"))
        cs = lambda c: "-" if c is None or c[1] is None or c[1][1] is None else f"{c[1][1]:.3f} [{c[1][2]:.3f}, {c[1][3]:.3f}] {c[0]}"  # noqa: E731
        share = "-"
        if ca and ca[1] and con and con[1] and ca[1][1] and con[1][1] and ca[1][2] > BAND[1] and ca[1][1] > 1.0 and con[1][1] > 0:
            share = "%.2f" % (1.0 - math.log(con[1][1]) / math.log(ca[1][1]))
        on, off = speed_state(fig_name(s, "on")), speed_state(fig_name(s, "off"))
        states[s] = (on, off)
        md.append(f"| {s} | {cs(ca)} | {cs(con)} | {cs(coff)} | {share} | {outcome(on, off)} |")
    sc_on, sc_off = states.get("sc", ("undecided", "undecided"))
    vec = [states.get(s, ("undecided", "undecided")) for s in ("e2", "l3d")]
    if "undecided" in sc_on + sc_off or any("undecided" in x for x in vec):
        where = "NOT DECIDED (a cell is undecided)"
    elif sc_on == "closed" and sc_off == "closed" and any("open" in x for x in vec):
        where = "VECTOR-SPECIFIC: the numeric-scalar shape is matched in both regimes and a vector shape is not; the cost is the FixedSizeList conversion"
    elif "open" in sc_on + sc_off:
        where = "NOT VECTOR-SPECIFIC: the scalar-only shape is slower too"
    else:
        where = "no vector-specific cost visible"
    md += ["", f"Scalar against vector: {where}.", "", "## Decision table: memory (INFO; equal = CI inside [0.90, 1.10], higher = lower end above 1.10, lower = upper end below 0.90, open = otherwise)", "",
           "| shape | regime | peak RSS B/A [CI] | peak | RssAnon B/A [CI] | anon |", "|---|---|---|---|---|---|"]
    for s in PRIMARY:
        for r in REGS:
            sp, sa = mem.get(fig_name(s, r), (None, None))
            md.append(f"| {s} | {r} | {ci(sp)} | {mem_state(sp)} | {ci(sa)} | {mem_state(sa)} |")
    cnt = {k: sum(1 for c in cells.values() if c[0] == k) for k in ("WIN", "NO-CHANGE", "REGRESSION", "GRAY", "WEAK", "INVALID", "CONFOUNDED", "ERR", "INFO")}
    md += ["", "## Summary", "", ", ".join(f"{k} {v}" for k, v in cnt.items()) + ".", ""]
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
    sys.exit(3 if weak else 0)


def selftest():
    def write_run(d, unit, arm, k, fig, value, wal_obs, mbytes, reg):
        want = reg == "on"
        txt = (f"INFO arm unit={unit} arm={arm} backend=jvm version=x tree_ok=True cpus=2\nRESULT {fig} {value:.6f} s\nRESULT {fig}__hwm_mib 300.0 MiB\nRESULT {fig}__anon_mib 200.0 MiB\n"
               f"WAL {fig} regime={reg} route=insert_columns commit=commit_every=10000 db_wal={want} gb_wal=na cfg_txwal={want} wal_obs={wal_obs}\n"
               f"WALSTAT {fig} probe bytes=1000 pages=2 files=1\nWALSTAT {fig} measured bytes={mbytes} pages=2 files=1\nINFO digest {fig} abcdef0123456789\nCHECK ok {unit}\n")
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
        p3 = subprocess.run([sys.executable, os.path.abspath(__file__), os.path.join(tmp, "nowhere")], capture_output=True, text=True, env=env)
        assert p3.returncode == 2
    print("score selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    else:
        main(os.path.abspath(sys.argv[1]))
