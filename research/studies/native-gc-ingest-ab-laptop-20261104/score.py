#!/usr/bin/env python3
"""REMOVE WHEN: the native-gc-ingest-ab-laptop-20261104 study is finished and its verdict is posted on ArcadeData/arcadedb-python issue 237 / PR 240. score.py OUTDIR: OUTDIR/ab/gcn.<arm>.<k>.{txt,meta} -> per-figure rounds jsonl -> tools/ab.py --noise
-> OUTDIR/ab-score.md (tables + the verdict by the README rule), OUTDIR/ab.txt (every ab.py output), OUTDIR/weak.txt (one line per problem, prefixed INVALID: or WEAK:; empty = clean). Pattern of ../python-gc-ingest-ab-laptop-20261025/score.py and ../json-list-untagged-ab-laptop-20261104/score.py.
Pairs: B (PR 240) vs A, Z (A again) vs A = the A/A control. Ratio compared arm / shipped arm (A): < 1 = the compared arm is faster / smaller. RULE (README.md, pre-written; thresholds of the TA-2 study):
  gating: docs_insert_s (CI upper end <= 0.95), docs_load_s (CI upper end <= 1.00); trade-off gate docs_peak_rss_mib (CI upper end <= 1.10); control ctl_insert_s (caller-disabled load, CI within [0.97, 1.03]); mechanism gate (arm A's median docs_gc_insert_n >= 1:
  a collection runs inside the call, so a pause CAN act). SHIP only if all of these hold; DROP if the insert wall's or the load wall's CI lower end is > 1.00 or the RSS CI lower end is > 1.10; otherwise GRAY. GRAY is final (README: no confirmatory rerun).
INVALID (exit 4, no top-up, rerun the whole study, report nothing): the A/A control (Z/A on docs_insert_s, docs_load_s, ctl_insert_s) with >= 10 pairs whose CI excludes 1.00, a COLLISION, an arm-identity failure in any run output.
WEAK (exit 3, top-up rounds up to the cap, then rerun, report nothing): a gating, RSS or control figure of B with < 10 clean pairs; the insert-wall or the control CI of B wider than 0.10; an RSS CI wider than 0.20 with its upper end above the gate; an A/A figure with < 10 clean pairs. Exit 0 otherwise."""
import glob, json, os, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: synthetic rounds only
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab"); PAIRS = [("B", "PR 240"), ("Z", "A/A")]
INS, LOAD, RSS, CTL, CTLL = "docs_insert_s", "docs_load_s", "docs_peak_rss_mib", "ctl_insert_s", "ctl_load_s"
RATIO_FIG = [INS, LOAD, RSS, CTL, CTLL]; RAW_FIG = ["docs_gc_s", "docs_gc_insert_s", "docs_gc_build_s", "docs_gc_insert_n"]
ROLE = {INS: "gating", LOAD: "gating", RSS: "trade-off gate", CTL: "control", CTLL: "reported"}
BAR_INSERT, BAR_LOAD, BAR_RSS, BAND = 0.95, 1.00, 1.10, (0.97, 1.03)
runs, bad = {}, []
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit(): continue
    arm, k = p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if re.search(r"^INFO FAILED \S+: (arcadedb is|database\.py sha256|insert_many gc_pause_in_source|probe:)", t, re.M): bad.append(f"arm-identity failure in {os.path.basename(f)}")
    if not re.search(r"^CHECK ok nativegc\s*$", t, re.M): continue
    runs[(arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)))
invalid = list(sorted(set(bad))); weak, raw, res = [], [], {}
if not runs: weak.append("no finished run with CHECK ok")
md = ["# ab.py score: native insert_many, library-side pause of the cyclic collector (PR 240) vs main, 1,000,000 dict rows in slices of 100,000\n",
      "ab.py --noise, ABBA, round 0 dropped. Ratio compared arm / shipped arm (A): < 1 means the compared arm is faster (time) or smaller (peak RSS). Z rows = the A/A control (A again). Roles: gating = docs_insert_s (inside the insert_many calls) and docs_load_s (whole loop, rows built too); trade-off gate = peak RSS; control = ctl_insert_s (a load whose caller already disabled the collector); reported = ctl_load_s.\n",
      "| compared arm | figure | role | clean pairs | median ratio | 95% CI | verdict |", "|---|---|---|---|---|---|---|"]
for arm, label in PAIRS:
    for name in RATIO_FIG:
        rows = [{"round": k, "arm": "A" if a == "A" else "B", "value": vals[name], **meta} for (a, k), (vals, meta) in sorted(runs.items(), key=lambda kv: (kv[0][1], kv[0][0])) if a in ("A", arm) and name in vals]
        if not rows: continue
        p = f"{D}/fig-{arm}vA-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
        out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
        raw.append(f"== native {arm} vs A ({label}) {name}\n{out}")
        n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
        ver = (re.search(r"VERDICT: (.*)", out) or [0, "none"])[1]; coll = "COLLISION:" in out
        res[(arm, name)] = (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None, coll)
        md.append(f"| {arm} ({label}) | {name} | {ROLE[name]} | {n} | {med.group(1) if med else '-'} | {'[%s, %s]' % (med.group(2), med.group(3)) if med else '-'} | {ver} |")
        if coll: invalid.append(f"{arm} {name}: COLLISION (another timed job overlapped; tools/ab.py)")
def val(arm, name, kmin=1):
    v = [vals[name] for (a, k), (vals, _) in runs.items() if a == arm and k >= kmin and name in vals]
    return (statistics.median(v), min(v), max(v), len(v)) if v else None
fmt = lambda m, d=2: "n/a" if m is None else f"{m[0]:.{d}f} [{m[1]:.{d}f}-{m[2]:.{d}f}]"
md += ["", "## Raw medians per arm (rounds >= 1; min-max in brackets; the docs_gc_* figures are informational: the mechanism reading)", "",
       "| arm | runs | insert s | load s | peak RSS MiB | control insert s | Python GC s (all) | GC s inside insert_many | collections inside insert_many | GC s while building rows |", "|---|---|---|---|---|---|---|---|---|---|"]
for arm in "ABZ":
    mi = val(arm, INS)
    if mi is None: continue
    md.append(f"| {arm} | {mi[3]} | {fmt(mi)} | {fmt(val(arm, LOAD))} | {fmt(val(arm, RSS), 0)} | {fmt(val(arm, CTL))} | {fmt(val(arm, 'docs_gc_s'), 3)} | {fmt(val(arm, 'docs_gc_insert_s'), 3)} | {fmt(val(arm, 'docs_gc_insert_n'), 0)} | {fmt(val(arm, 'docs_gc_build_s'), 3)} |")
# A/A control: clean = >= 10 pairs and the CI of Z/A contains 1.00
def clean(r): return bool(r and r[0] >= 10 and r[2] is not None and r[2] <= 1.0 <= r[3])
for nm in (INS, LOAD, CTL):
    r = res.get(("Z", nm))
    if r is None or r[0] < 10: weak.append(f"A/A control ({nm}): {r[0] if r else 0} clean pairs (need 10)")
    elif not clean(r): invalid.append(f"A/A control ({nm}) not clean: CI [{r[2]}, {r[3]}] excludes 1.00 (the arms' positions or the machine bias the ratio)")
wi, wl, rr, wc = (res.get(("B", x)) for x in (INS, LOAD, RSS, CTL))
for nm, r in ((INS, wi), (LOAD, wl), (RSS, rr), (CTL, wc)):
    if r is None or r[0] < 10 or r[2] is None: weak.append(f"PR 240 {nm}: {r[0] if r else 0} clean pairs (need 10)")
if wi and wi[2] is not None and wi[3] - wi[2] > 0.10: weak.append(f"PR 240 {INS}: CI wider than 0.10 ([{wi[2]}, {wi[3]}])")
if wc and wc[2] is not None and wc[3] - wc[2] > 0.10: weak.append(f"PR 240 {CTL}: CI wider than 0.10 ([{wc[2]}, {wc[3]}])")
if rr and rr[2] is not None and rr[3] > BAR_RSS and rr[3] - rr[2] > 0.20: weak.append(f"PR 240 {RSS}: gate unresolved (CI [{rr[2]}, {rr[3]}] wider than 0.20 and above {BAR_RSS:.2f}: noise, not a verdict)")
have = all(x and x[2] is not None for x in (wi, wl, rr, wc))
c1 = bool(have and wi[0] >= 10 and wi[3] <= BAR_INSERT); c2 = bool(have and wl[0] >= 10 and wl[3] <= BAR_LOAD); c3 = bool(have and rr[0] >= 10 and rr[3] <= BAR_RSS)
c4 = bool(have and wc[0] >= 10 and BAND[0] <= wc[2] and wc[3] <= BAND[1])
mech = val("A", "docs_gc_insert_n"); c5 = bool(mech and mech[0] >= 1)
ship = c1 and c2 and c3 and c4 and c5
drop = bool(have and (wi[2] > 1.0 or wl[2] > 1.0 or rr[2] > BAR_RSS))
verdict = "SHIP" if ship else ("DROP" if drop else "GRAY")
noeff = bool(have and BAND[0] <= wi[2] and wi[3] <= BAND[1] and BAND[0] <= wl[2] and wl[3] <= BAND[1])
cf = lambda r: "-" if not r or r[2] is None else "[%.3f, %.3f]" % (r[2], r[3])
yn = lambda b: "pass" if b else "FAIL"
md += ["", "## Verdict by the rule (generated)", "",
       f"Rule (README.md, written before any timed run): SHIP only if (1) docs_insert_s CI upper end <= {BAR_INSERT:.2f}, (2) docs_load_s CI upper end <= {BAR_LOAD:.2f}, (3) docs_peak_rss_mib CI upper end <= {BAR_RSS:.2f}, (4) the control ctl_insert_s CI within [{BAND[0]}, {BAND[1]}], "
       f"(5) the mechanism is present (arm A's median collections inside insert_many >= 1); DROP if the insert or load CI lower end > 1.00 or the RSS CI lower end > {BAR_RSS:.2f}; otherwise GRAY (final, no rerun). INVALID or WEAK: nothing is reported.", "",
       "| gate | figure | CI | result |", "|---|---|---|---|",
       f"| 1 | {INS} | {cf(wi)} ({wi[0] if wi else 0} pairs) | {yn(c1)} |", f"| 2 | {LOAD} | {cf(wl)} ({wl[0] if wl else 0} pairs) | {yn(c2)} |", f"| 3 | {RSS} | {cf(rr)} ({rr[0] if rr else 0} pairs) | {yn(c3)} |",
       f"| 4 | {CTL} (control) | {cf(wc)} ({wc[0] if wc else 0} pairs) | {yn(c4)} |", f"| 5 | collections inside insert_many on A (median [min-max]) | {fmt(mech, 0)} | {yn(c5)} |",
       f"| A/A | Z/A on {INS}, {LOAD}, {CTL} | {cf(res.get(('Z', INS)))}; {cf(res.get(('Z', LOAD)))}; {cf(res.get(('Z', CTL)))} | {'clean' if all(clean(res.get(('Z', n))) for n in (INS, LOAD, CTL)) else 'NOT clean'} |", ""]
note = ""
if verdict == "GRAY" and noeff: note = " (no effect: the insert and load CIs lie inside the equivalence band [0.97, 1.03])"
if verdict == "GRAY" and not c5 and have: note += " (mechanism absent: no collection runs inside the native call, so a pause cannot act)"
action = {"SHIP": "ship: the PR leaves draft, docs get the native sentence, merge on green (DECISIONS #239)", "DROP": "do not ship: close the PR, the default stays", "GRAY": "do not ship: speed is the only motive (DECISIONS #239), the default stays, close the PR; GRAY is final"}[verdict]
status = "INVALID" if invalid else ("WEAK" if weak else "ok")
md += [f"**Verdict: {verdict}**{note}; action: {action}" + (" (not reportable while " + status + ")" if status != "ok" else ""), "",
       "**Result: " + (("INVALID, nothing reportable, rerun the whole study (" + "; ".join(invalid + weak) + ").") if invalid else ("WEAK, not reportable (" + "; ".join(weak) + ").") if weak else "ok (every gating, RSS and control figure has >= 10 clean pairs, the widths are within the rule, the A/A control is clean).") + "**"]
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw))
open(f"{O}/weak.txt", "w").write("".join("INVALID: " + x + "\n" for x in invalid) + "".join("WEAK: " + x + "\n" for x in weak))
print("\n".join(md)); sys.exit(4 if invalid else (3 if weak else 0))
