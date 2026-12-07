#!/usr/bin/env python3
"""REMOVE WHEN: the native-streaming-ab-laptop-20261104 study is finished. score.py OUTDIR: OUTDIR/ab/sb.<arm>.<k>.{txt,meta} -> per-figure rounds jsonl -> tools/ab.py --noise -> OUTDIR/ab-score.md (tables + the verdict by the README rule), OUTDIR/ab.txt, OUTDIR/weak.txt (one line per weakness; empty = not weak).
Pairs: B (PR 242) vs A, Z (A again) vs A = the A/A control. Ratio compared arm / shipped arm (A): < 1 = the compared arm is smaller or faster. RULE (README.md, pre-written): GATING = rss_ijb_mib (headline), wall_ijb_s (guard), first_batch_ms (guard). SHIP when rss_ijb_mib's 95% CI upper end is < 1.00, the upper ends of wall_ijb_s and first_batch_ms are <= 1.05, and the CONTROL ctl_tolist_small_us CI lies within [0.97, 1.03]; DROP when the rss CI lower end is > 1.00 or a guard's CI lower end is > 1.05; otherwise GRAY.
Not evaluable = WEAK (exit 3, rerun, never reported): a gating or control figure with < 10 clean pairs or a CI wider than 0.10, the A/A control (Z/A on the control figure) not clean (< 10 pairs or its CI excludes 1.00), or a COLLISION."""
import glob, json, os, re, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: synthetic rounds only
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab"); PAIRS = [("B", "PR 242"), ("Z", "A/A")]
GATING = ["rss_ijb_mib", "wall_ijb_s", "first_batch_ms"]; LIMIT = {"rss_ijb_mib": 1.00, "wall_ijb_s": 1.05, "first_batch_ms": 1.05}; CONTROL = "ctl_tolist_small_us"; REPORTED = ["rssd_ijb_mib"]; FIG = GATING + [CONTROL] + REPORTED
runs = {}
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit(): continue
    arm, k = p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok streaming\s*$", t, re.M): continue
    runs[(arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)))
weak, raw, res = [], [], {}
md = ["# ab.py score: native iter_json_batches at 1M rows, main vs PR 242\n", "ab.py --noise, ABBA, round 0 dropped. Ratio compared arm / shipped arm (A): < 1 means the compared arm is smaller (RSS) or faster. Z rows = the A/A control (A again). Gating: rss_ijb_mib (peak VmHWM of a 1M-row iter_json_batches, headline), wall_ijb_s and first_batch_ms (guards); control: to_list of 100 rows; rssd_ijb_mib (peak minus the RSS before the read) is reported.\n",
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
aa = res.get(("Z", CONTROL)); aa_ok = bool(aa and aa[0] >= 10 and aa[2] is not None and aa[2] <= 1.0 <= aa[3])
if aa is None or aa[0] < 10: weak.append(f"A/A control: {aa[0] if aa else 0} clean pairs on {CONTROL} (need 10)")
elif not aa_ok: weak.append(f"A/A control not clean: CI [{aa[2]}, {aa[3]}] excludes 1.00")
for name in GATING + [CONTROL]:
    r = res.get(("B", name))
    if r is None or r[0] < 10 or r[2] is None: weak.append(f"PR 242 {name}: {r[0] if r else 0} clean pairs (need 10)")
    elif r[3] - r[2] > 0.10: weak.append(f"PR 242 {name}: CI wider than 0.10 ([{r[2]}, {r[3]}])")
g = [res.get(("B", n)) for n in GATING]; c = res.get(("B", CONTROL))
have = all(x and x[2] is not None for x in g) and bool(c and c[2] is not None)
ship = have and all((x[3] < LIMIT[n]) if n == "rss_ijb_mib" else (x[3] <= LIMIT[n]) for x, n in zip(g, GATING)) and 0.97 <= c[2] and c[3] <= 1.03
drop = have and any(x[2] > LIMIT[n] for x, n in zip(g, GATING))
verdict = "SHIP" if ship else ("DROP" if drop else "GRAY")
md += ["", "## Verdict by the rule (generated)", "", "Rule (README.md, written before any timed run): SHIP if rss_ijb_mib CI upper end < 1.00, wall_ijb_s and first_batch_ms CI upper ends <= 1.05, and the control CI within [0.97, 1.03]; DROP if the rss CI lower end > 1.00 or a guard CI lower end > 1.05; otherwise GRAY.", "",
       "| figure | role | CI | passes (upper end) | clearly worse (lower end) |", "|---|---|---|---|---|"]
for n in GATING + [CONTROL]:
    r = res.get(("B", n)); lim = LIMIT.get(n)
    pa = "-" if r is None or r[3] is None else ("n/a" if lim is None else ("yes" if (r[3] < lim if n == "rss_ijb_mib" else r[3] <= lim) else "no"))
    cw = "-" if r is None or r[2] is None else ("n/a" if lim is None else ("yes" if r[2] > lim else "no"))
    md.append(f"| {n} | {'control' if n == CONTROL else 'gating'} | {'[%.3f, %.3f]' % (r[2], r[3]) if r and r[2] is not None else '-'} | {pa} | {cw} |")
md += ["", f"**Verdict: {verdict}**" + (" (not reportable while WEAK)" if weak else ""), "", "**Result: " + ("WEAK, not reportable (" + "; ".join(weak) + ")." if weak else "ok (every gating and control figure has >= 10 clean pairs and CI width <= 0.10, the A/A control is clean).") + "**"]
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(x + "\n" for x in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)
