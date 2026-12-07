#!/usr/bin/env python3
"""REMOVE WHEN: the insert-many-temporal-ab-laptop-20261104 study is finished. score.py OUTDIR: OUTDIR/ab/ins.<arm>.<k>.{txt,meta} -> per-figure rounds jsonl -> tools/ab.py --noise -> OUTDIR/ab-score.md (tables + the verdict by the README rule),
OUTDIR/ab.txt ('== <wheel> <arm> vs A <figure>' blocks; night_score.sh reads it), OUTDIR/weak.txt (one line per weakness; empty = not weak). Pattern of ../native-commitsize-ab-laptop-20261025/score.py; the 20261025 score.py with ONE wheel (native; the JVM wheel ships the tagged path since ArcadeData/arcadedb-python#82).
Pairs (native): B (PR 218) vs A, Z (A again) vs A = the A/A control. The shipped arm is labelled A in ab.py's input, the compared arm B: ratio B/A < 1 = the compared arm is faster (load_s, insert_s) or smaller (peak_rss_mib).
RULE (README.md, written before any timed run), per wheel: the PR 218 WINS when ALL hold: (1) wall: >= 10 clean pairs and the UPPER end of the 95% CI of the B/A load_s ratio < 0.90; (2) peak RSS: the UPPER end of the 95% CI of the B/A peak_rss_mib ratio <= 1.10;
(3) A/A clean: the Z/A load_s pair has >= 10 clean pairs and its 95% CI contains 1.00; (4) no COLLISION. Evaluable (not weak) = every wall figure has >= 10 clean pairs and a CI width <= 0.10 and the A/A control is clean. Evaluable and not all of (1)-(4): DO NOT SHIP.
Not evaluable: WEAK (exit 3: rerun, never report)."""
import glob, json, os, re, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: synthetic rounds only
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab"); WL = ("ins",); WNAME = {"ins": "native"}; PAIRS = [("B", "PR 218"), ("Z", "A/A")]; FIG = ["load_s", "peak_rss_mib", "insert_s", "ctl_load_s"]  # ctl_load_s (same rows without ts, columnar entry) is reported, not gating
runs = {}
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit(): continue
    wl, arm, k = p[0], p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok insertmany\s*$", t, re.M): continue
    runs[(wl, arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)))
weak, raw, res = [], [], {}
md = ["# ab.py score: native insert_many with a datetime per row, main vs PR 218\n", "ab.py --noise, ABBA, round 0 dropped. Ratio compared arm / shipped arm (A): < 1 means the compared arm is faster (load_s, insert_s) or smaller (peak_rss_mib). Z rows = the A/A control (A again).\n",
      "| build | compared arm | figure | gate | clean pairs | median ratio | 95% CI | verdict |", "|---|---|---|---|---|---|---|---|"]
for wl in WL:
    for arm, label in PAIRS:
        for name in FIG:
            rows = [{"round": k, "arm": "A" if a == "A" else "B", "value": vals[name], **meta} for (w, a, k), (vals, meta) in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])) if w == wl and a in ("A", arm) and name in vals]
            if not rows: continue
            p = f"{D}/fig-{wl}-{arm}vA-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
            out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
            raw.append(f"== {WNAME[wl]} {arm} vs A ({label}) {name}\n{out}")
            n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
            ver = (re.search(r"VERDICT: (.*)", out) or [0, "none"])[1]; coll = "COLLISION:" in out
            res[(wl, arm, name)] = (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None, coll)
            md.append(f"| {WNAME[wl]} | {arm} ({label}) | {name} | {'yes' if name == 'load_s' else ''} | {n} | {med.group(1) if med else '-'} | {'[%s, %s]' % (med.group(2), med.group(3)) if med else '-'} | {ver} |")
            if coll and name == "load_s": weak.append(f"{WNAME[wl]} {arm} {name}: COLLISION (another timed job overlapped; tools/ab.py)")
md += ["", "## Verdict by the rule (generated)", "", "Rule (README.md, written before any timed run): per wheel the PR 218 wins when (1) B/A load_s: >= 10 clean pairs and the CI upper end < 0.90; (2) B/A peak_rss_mib CI upper end <= 1.10; (3) the A/A control has >= 10 clean pairs and its CI contains 1.00; (4) no COLLISION. Weak = not evaluable: rerun.", "",
       "| build | wall pairs | wall CI | 1 wall < 0.90 | RSS CI | 2 RSS <= 1.10 | A/A pairs, CI | 3 A/A | result |", "|---|---|---|---|---|---|---|---|---|"]
final = []
for wl in WL:
    w = res.get((wl, "B", "load_s")); r = res.get((wl, "B", "peak_rss_mib")); aa = res.get((wl, "Z", "load_s"))
    aa_ok = bool(aa and aa[0] >= 10 and aa[2] is not None and aa[2] <= 1.0 <= aa[3])
    if aa is None or aa[0] < 10: weak.append(f"{WNAME[wl]} A/A control: {aa[0] if aa else 0} clean pairs (need 10)")
    elif not aa_ok: weak.append(f"{WNAME[wl]} A/A control not clean: CI [{aa[2]}, {aa[3]}] excludes 1.00")
    if w is None or w[0] < 10: weak.append(f"{WNAME[wl]} PR 218: {w[0] if w else 0} clean pairs on load_s (need 10)")
    elif w[3] - w[2] > 0.10: weak.append(f"{WNAME[wl]} PR 218: load_s CI wider than 0.10 ([{w[2]}, {w[3]}])")
    if r is None or r[0] < 10: weak.append(f"{WNAME[wl]} PR 218: {r[0] if r else 0} clean pairs on peak_rss_mib (need 10)")
    c1 = bool(w and w[0] >= 10 and w[3] is not None and w[3] < 0.90); c2 = bool(r and r[3] is not None and r[3] <= 1.10); coll = any(res.get((wl, x, n), (0, 0, 0, 0, False))[4] for x in ("B", "Z") for n in FIG)
    ok = c1 and c2 and aa_ok and not coll; final.append((wl, ok))
    md.append(f"| {WNAME[wl]} | {w[0] if w else 0} | {'[%.3f, %.3f]' % (w[2], w[3]) if w and w[2] is not None else '-'} | {'pass' if c1 else 'FAIL'} | {'[%.3f, %.3f]' % (r[2], r[3]) if r and r[2] is not None else '-'} | {'pass' if c2 else 'FAIL'} | "
              f"{aa[0] if aa else 0}, {'[%.3f, %.3f]' % (aa[2], aa[3]) if aa and aa[2] is not None else '-'} | {'clean' if aa_ok else 'NOT clean'} | {'**B WINS (ship)**' if ok else 'do not ship'} |")
md.append("")
for wl, ok in final: md.append(f"- {WNAME[wl]}: " + ("PR 218 wins by the rule: SHIP." if ok else "DO NOT SHIP (if the result line below says ok), otherwise inconclusive: rerun."))
md.append("\n**Result: " + ("WEAK, not reportable (" + "; ".join(weak) + ")." if weak else "ok (every wall figure has >= 10 clean pairs and CI width <= 0.10, the A/A controls are clean).") + "**")
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(x + "\n" for x in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)
