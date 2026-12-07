#!/usr/bin/env python3
"""REMOVE WHEN: the native-tx-glue-ab-laptop-20261104 study is finished. score.py OUTDIR: OUTDIR/ab/tx.<arm>.<k>.{txt,meta} -> per-figure rounds jsonl -> tools/ab.py --noise -> OUTDIR/ab-score.md (tables + the verdict by the README rule), OUTDIR/ab.txt, OUTDIR/weak.txt (one line per weakness; empty = not weak).
Pairs: B (PR 226) vs A, Z (A again) vs A = the A/A control. Ratio compared arm / shipped arm (A): < 1 = the compared arm is faster. RULE (README.md, pre-written): SHIP when tx_empty_us and tx_begin_commit_us have a 95% CI upper end < 0.90, tx_insert10_us has a CI upper end < 1.03 (no-harm margin, no speed claim) and the CONTROL's CI lies within [0.97, 1.03];
DROP when tx_empty_us or tx_begin_commit_us has a CI lower end > 1.00 or tx_insert10_us a CI lower end > 1.03; otherwise GRAY. Not evaluable = WEAK (exit 3, rerun, never reported): a gating or control figure with < 10 clean pairs or a CI wider than 0.10, the A/A control (Z/A) of any gating or control figure with < 10 pairs or a CI outside [0.95, 1.05], or a COLLISION."""
import glob, json, os, re, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: synthetic rounds only
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab"); PAIRS = [("B", "PR 226"), ("Z", "A/A")]
GATING = ["tx_empty_us", "tx_begin_commit_us", "tx_insert10_us"]; CONTROL = "ctl_query_us"; REPORTED = ["tx_rollback_us", "tx_is_active_us", "tx_insert1_us"]; SPEED_BAR = {"tx_empty_us": 0.90, "tx_begin_commit_us": 0.90, "tx_insert10_us": 1.03}; DROP_BAR = {"tx_empty_us": 1.00, "tx_begin_commit_us": 1.00, "tx_insert10_us": 1.03}; FIG = GATING + [CONTROL] + REPORTED
runs = {}
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit(): continue
    arm, k = p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok txglue\s*$", t, re.M): continue
    runs[(arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)))
weak, raw, res = [], [], {}
md = ["# ab.py score: native transaction shapes, main vs PR 226\n", "ab.py --noise, ABBA, round 0 dropped. Ratio compared arm / shipped arm (A): < 1 means the compared arm is faster. Z rows = the A/A control (A again). Gating: tx_empty_us, tx_begin_commit_us, tx_insert10_us; control: ctl_query_us (a non-transactional point query); the other figures are reported.\n",
      "| compared arm | figure | role | clean pairs | median ratio | 95% CI | verdict |", "|---|---|---|---|---|---|---|"]
for arm, label in PAIRS:
    for name in FIG:
        rows = [{"round": k, "arm": "A" if a == "A" else "B", "value": vals[name], **meta} for (a, k), (vals, meta) in sorted(runs.items(), key=lambda kv: (kv[0][1], kv[0][0])) if a in ("A", arm) and name in vals]
        if not rows: continue
        p = f"{D}/fig-{arm}vA-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
        out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
        raw.append(f"== native {arm} vs A ({label}) {name}\n{out}")
        n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
        ver = (re.search(r"VERDICT: (.*)", out) or [0, "none"])[1]; coll = "COLLISION:" in out
        res[(arm, name)] = (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None, coll)
        role = "gating" if name in GATING else ("control" if name == CONTROL else "reported")
        md.append(f"| {arm} ({label}) | {name} | {role} | {n} | {med.group(1) if med else '-'} | {'[%s, %s]' % (med.group(2), med.group(3)) if med else '-'} | {ver} |")
        if coll: weak.append(f"{arm} {name}: COLLISION (another timed job overlapped; tools/ab.py)")
for name in GATING + [CONTROL]:
    aa = res.get(("Z", name))
    if aa is None or aa[0] < 10 or aa[2] is None: weak.append(f"A/A control {name}: {aa[0] if aa else 0} clean pairs (need 10)")
    elif not (0.95 <= aa[2] and aa[3] <= 1.05): weak.append(f"A/A control {name} not clean: CI [{aa[2]}, {aa[3]}] outside [0.95, 1.05]")
for name in GATING + [CONTROL]:
    r = res.get(("B", name))
    if r is None or r[0] < 10 or r[2] is None: weak.append(f"PR 226 {name}: {r[0] if r else 0} clean pairs (need 10)")
    elif r[3] - r[2] > 0.10: weak.append(f"PR 226 {name}: CI wider than 0.10 ([{r[2]}, {r[3]}])")
g = [res.get(("B", n)) for n in GATING]; c = res.get(("B", CONTROL))
have = all(x and x[2] is not None for x in g) and bool(c and c[2] is not None)
ship = have and all(x[3] < SPEED_BAR[n] for x, n in zip(g, GATING)) and 0.97 <= c[2] and c[3] <= 1.03
drop = have and any(x[2] > DROP_BAR[n] for x, n in zip(g, GATING))
verdict = "SHIP" if ship else ("DROP" if drop else "GRAY")
md += ["", "## Verdict by the rule (generated)", "", "Rule (README.md, written before any timed run): SHIP if tx_empty_us and tx_begin_commit_us have a 95% CI upper end < 0.90, tx_insert10_us < 1.03 and the control CI is within [0.97, 1.03]; DROP if tx_empty_us or tx_begin_commit_us has a CI lower end > 1.00 or tx_insert10_us > 1.03; otherwise GRAY.", "",
       "| figure | role | CI | upper < SHIP bar | lower > DROP bar |", "|---|---|---|---|---|"]
for n in GATING + [CONTROL]:
    r = res.get(("B", n)); sb = SPEED_BAR.get(n); db_ = DROP_BAR.get(n)
    md.append(f"| {n} | {'control' if n == CONTROL else 'gating'} | {'[%.3f, %.3f]' % (r[2], r[3]) if r and r[2] is not None else '-'} | {('yes' if r and r[3] is not None and r[3] < sb else 'no') + f' (< {sb})' if sb else 'control: within [0.97, 1.03] ' + ('yes' if r and r[2] is not None and 0.97 <= r[2] and r[3] <= 1.03 else 'no')} | {('yes' if r and r[2] is not None and r[2] > db_ else 'no') + f' (> {db_})' if db_ else '-'} |")
md += ["", f"**Verdict: {verdict}**" + (" (not reportable while WEAK)" if weak else ""), "", "**Result: " + ("WEAK, not reportable (" + "; ".join(weak) + ")." if weak else "ok (every gating and control figure has >= 10 clean pairs and CI width <= 0.10, the A/A control is clean).") + "**"]
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(x + "\n" for x in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)
