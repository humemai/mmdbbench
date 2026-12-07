#!/usr/bin/env python3
"""REMOVE WHEN: the durability-wal-ab-laptop study is finished. score.py OUTDIR: turns OUTDIR/ab/<unit>.<arm>.<k>.{txt,meta} into per-figure rounds jsonl, runs tools/ab.py --noise on each, writes OUTDIR/ab-score.md (tables and the verdicts by the README rule),
OUTDIR/ab.txt (every ab.py output, '== <unit> <figure> <pair>' blocks: night_score.sh reads it) and OUTDIR/weak.txt (one line per weakness; empty = not weak). Exit 3 when weak, 0 otherwise.
Units: oltp-native, oltp-jvm (arms A B C E Z), bulk-native, bulk-jvm (arms A B C D E F Z); each unit is scored on its own (a wheel is a family). In ab.py's labels the reference arm A is its "A", the compared arm X is its "B": "median ratio B vs A" = X / A, so < 1 means
the arm is faster / smaller than the default (rate figures enter with --higher-is-better, which makes ab.py print reference/compared, i.e. the cost ratio). Control: arm Z is the compared arm (Z / A).
RULE (README.md, written before any timed run). Verdict classes of a ratio X/A with 95% CI [lo, hi]: better (hi < 1/1.10: more than 10% faster/smaller), worse (lo > 1.10), same (lo >= 1/1.10 and hi <= 1.10), unclear. A GATING figure of a candidate is complete when it has >= 10 clean pairs
(ab.py: round 0, noise, THROTTLE, TEMP, OTHER-BENCH, COLLISION drops) and its CI is decided (class better or worse) or narrow (width <= 0.10, or <= 0.10 x the median where the ratio is far from 1), the unit's A/A (Z vs A) has >= 10 clean pairs and a CI that contains 1.00 or lies inside
0.97..1.03, and there is no COLLISION. Otherwise WEAK (weak.txt, not reportable). A candidate is RECOMMENDED for a pattern only when its speed figure (oltp: transactions/s, bulk: load wall) is `better`, the engine documents it as safe for the pattern (DOCSAFE, README) and no gating figure of that
candidate is `worse`; `better` without the documentation is a documented trade-off (interval quoted). Arm B on a unit where the WAL files are still written (the setting was not honored) is reported as such, not scored. All JVM runs of a unit must report the same maximum heap."""
import glob, json, os, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: no noise log
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
T, R = "time", "rate"  # R: higher is better (ab.py --higher-is-better)
OLTP = [("oltp_tx_s", R, True, "transactions/s"), ("oltp_commit_p50_ms", T, True, "commit p50 ms"), ("oltp_commit_p99_ms", T, True, "commit p99 ms"), ("oltp_commit_mean_ms", T, False, "commit mean ms"), ("oltp_tx_p50_ms", T, False, "tx p50 ms"),
        ("oltp_tx_p99_ms", T, False, "tx p99 ms"), ("oltp_wall_s", T, False, "loop wall s"), ("oltp_cpu_s", T, False, "process CPU s"), ("oltp_peak_rss_mib", T, False, "peak RSS MiB"), ("oltp_close_s", T, False, "clean close s")]
BULK = [("docs_load_s", T, True, "load wall s"), ("docs_peak_rss_mib", T, True, "peak RSS MiB"), ("docs_insert_s", T, False, "insert_many s"), ("docs_close_s", T, False, "clean close s"), ("docs_total_s", T, False, "load + close s"), ("docs_db_mib", T, False, "database MiB")]
FIGS = {"oltp": OLTP, "bulk": BULK}; SPEED = {"oltp": "oltp_tx_s", "bulk": "docs_load_s"}; CAND = {"oltp": "BCE", "bulk": "BCDEF"}
UNITS = [f"{w}-{h}" for w in ("oltp", "bulk") for h in ("native", "jvm")]
NAME = {"B": "B WAL off", "C": "C fsync (yes_full)", "D": "D maxPageRAM big", "E": "E fdatasync (yes_nometadata)", "F": "F maxPageRAM small"}
# documented by the engine / bindings as safe for the pattern (README, "Safety documentation"): the stricter WAL levels and the sizing knobs; WAL off is documented as losing acknowledged commits on a crash
DOCSAFE = {("oltp", "B"): False, ("bulk", "B"): False, **{(w, x): True for w in ("oltp", "bulk") for x in "CE"}, ("bulk", "D"): True, ("bulk", "F"): True}
runs = {}  # (unit, arm, k) -> (values, meta)
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit() or p[0] not in UNITS: continue
    u, arm, k = p[0], p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok " + u.split("-")[0] + r"\s*$", t, re.M): continue
    runs[(u, arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)))
weak, raw, res, md = [], [], {}, []
def run_ab(rows, rate, tag):
    p = f"{D}/fig-{tag}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
    out = subprocess.run([sys.executable, AB, p] + (["--higher-is-better"] if rate else []) + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
    n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); m = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
    return out, n, (float(m.group(1)), float(m.group(2)), float(m.group(3))) if m else None, "COLLISION:" in out
def compare(u, name, rate, ref, arm, tag):
    rows = [{"round": k, "arm": "A" if a == ref else "B", "value": v[name], **m} for (w, a, k), (v, m) in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])) if w == u and a in (ref, arm) and name in v]
    if not rows: return "", 0, None, False
    out, n, ci, coll = run_ab(rows, rate, f"{u}-{name}-{tag}"); raw.append(f"== {u} {name} {arm} vs {ref}\n{out}"); return out, n, ci, coll
def cls(ci):
    if ci is None: return "unclear"
    if ci[2] < 1 / 1.10: return "better"
    if ci[1] > 1.10: return "worse"
    return "same" if ci[1] >= 1 / 1.10 and ci[2] <= 1.10 else "unclear"
def complete(n, ci): return n >= 10 and ci is not None and (cls(ci) in ("better", "worse") or ci[2] - ci[1] <= 0.10 or ci[2] - ci[1] <= 0.10 * ci[0])
def band(ci): return ci is not None and (ci[1] <= 1.0 <= ci[2] or (ci[1] >= 0.97 and ci[2] <= 1.03))
def med(u, arm, name):
    v = [runs[(u, arm, k)][0][name] for (w, a, k) in runs if w == u and a == arm and k > 0 and name in runs[(u, arm, k)][0]]
    return statistics.median(v) if v else None
def fmt(x): return "-" if x is None else f"{x:.4g}"
def ci_txt(ci): return "-" if ci is None else f"{ci[0]:.3f} [{ci[1]:.3f}, {ci[2]:.3f}]"
def sp_txt(ci): return "-" if ci is None else f"{1 / ci[0]:.2f}x [{1 / ci[2]:.2f}, {1 / ci[1]:.2f}]"
md += ["# ab.py score: durability and page-cache settings, native and JVM wheel (arcadedb 26.11.1, native and jvm bindings 2f28a328be, engine a3a5d12457)\n",
       "ab.py --noise, ABBA, round 0 dropped. **Ratio = arm / A (default); < 1 means the arm is faster / smaller than the default.** Rate figures (transactions/s) enter as cost per transaction, so the same reading holds; speedup = 1 / ratio. "
       "class: better = more than 10% faster/smaller (CI upper < 0.909), worse = more than 10% slower/larger (CI lower > 1.10), same = CI inside 0.909..1.10, unclear = the CI straddles 0.909 or 1.10 (a complete, narrow figure: no claim of more than 10% either way). gate = the figure feeds the stop rule. A/A = Z vs A.\n",
       "| unit | figure | gate | arm | clean pairs | arm / A | speedup | class | A/A pairs | A/A ratio [CI] | status |", "|---|---|---|---|---|---|---|---|---|---|---|"]
proof, honored = [], {}
for u in UNITS:
    wl = u.split("-")[0]
    if not any(w == u for (w, a, k) in runs): continue
    jh = sorted({round(v.get("jvm_heap_max_mib", 0)) for (w, a, k), (v, _) in runs.items() if w == u})
    if u.endswith("jvm") and (len(jh) > 1 or 0 in jh): weak.append(f"{u}: the JVM runs did not all get the same maximum heap (jvm_heap_max_mib {jh}): the bindings' default follows the RAM the JVM sees")
    wa, wb = med(u, "A", "wal_files"), med(u, "B", "wal_files")
    honored[u] = "uninformative (A shows no WAL files either)" if wa == 0 else ("not honored (WAL files still written)" if wb not in (None, 0) else "honored")
    proof.append(f"| {u} | {fmt(wa)} | {fmt(wb)} | {fmt(med(u, 'C', 'wal_files'))} | {fmt(med(u, 'E', 'wal_files'))} | {honored[u]} | {jh} |")
    for name, kind, gate, label in FIGS[wl]:
        aa = (0, None, False)
        if gate:
            _, nc, cc, collc = compare(u, name, kind == R, "A", "Z", "aa"); aa = (nc, cc, collc)
        for x in CAND[wl]:
            if not any(w == u and a == x for (w, a, k) in runs): continue
            out, n, ci, coll = compare(u, name, kind == R, "A", x, x); status = ""
            if gate and not (x == "B" and honored[u].startswith("not honored")):
                why = []
                if n < 10: why.append(f"{n} clean pairs")
                elif not complete(n, ci): why.append(f"CI width {ci[2] - ci[1]:.3f}")
                if aa[0] < 10: why.append(f"A/A {aa[0]} clean pairs")
                elif not band(aa[1]): why.append(f"A/A not clean {aa[1][1:]}")
                if coll or aa[2]: why.append("COLLISION")
                status = "WEAK" if why else "ok"
                if why: weak.append(f"{u} {name} {x}: " + ", ".join(why))
            elif gate: status = "setting not honored"
            res[(u, name, x)] = (n, ci, cls(ci), status)
            md.append(f"| {u} | {name} ({label}) | {'yes' if gate else ''} | {x} | {n} | {ci_txt(ci)} | {sp_txt(ci)} | {cls(ci)} | {aa[0] if gate else ''} | {ci_txt(aa[1]) if gate else ''} | {status} |")
md += ["", "## Arm proof: txlog_*.wal files in the database directory at the end of the timed phase (median, rounds >= 1)", "", "| unit | A | B (WAL off) | C | E | B verdict | JVM max heap MiB |", "|---|---|---|---|---|---|---|"] + proof
md += ["", "## Medians per arm (rounds >= 1, runs with CHECK ok)", ""]
for u in UNITS:
    wl = u.split("-")[0]; arms = "ABCEZ" if wl == "oltp" else "ABCDEFZ"
    if not any(w == u for (w, a, k) in runs): continue
    md += [f"### {u}", "", "| figure | " + " | ".join(arms) + " |", "|---|" + "---|" * len(arms)]
    for name, kind, gate, label in FIGS[wl]: md.append(f"| {name} | " + " | ".join(fmt(med(u, a, name)) for a in arms) + " |")
    md.append("")
md += ["## What the study decides (generated from the rows above; only status ok counts; WEAK rows are not reportable)", "",
       "| unit | arm | speed figure: speedup [CI] | class | other gating figures | reading |", "|---|---|---|---|---|---|"]
for u in UNITS:
    wl = u.split("-")[0]
    for x in CAND[wl]:
        r = res.get((u, SPEED[wl], x))
        if r is None: continue
        n, ci, c, status = r
        gates = [(nm, res[(u, nm, x)]) for nm, k, g, l in FIGS[wl] if g and nm != SPEED[wl] and (u, nm, x) in res]
        other = "; ".join(f"{nm} {v[2]}" for nm, v in gates)
        if status == "setting not honored": rd = "NOT SETTABLE on this wheel this way: WAL files are still written; no claim"
        elif status != "ok" or any(v[3] != "ok" for _, v in gates): rd = "WEAK: not reportable"
        elif c == "better" and DOCSAFE[(wl, x)] and not any(v[2] == "worse" for _, v in gates): rd = f"RECOMMENDED for {wl}: speedup {sp_txt(ci)}"
        elif c == "worse": rd = f"costs: speedup {sp_txt(ci)} (cost ratio {ci_txt(ci)})" + (" - free if the ratio's upper end <= 1.10" if x in "CE" else "")
        elif not DOCSAFE[(wl, x)]: rd = f"documented trade-off: speedup {sp_txt(ci)} ({c}); not documented as safe for this pattern: the engine's own docs say acknowledged work can be lost on a crash"
        elif c == "better": rd = f"documented trade-off: speedup {sp_txt(ci)} (a gating figure is worse)"
        elif c == "same": rd = f"no effect beyond 10%: speedup {sp_txt(ci)}"
        else: rd = f"not recommended: the interval straddles the 10% line, speedup {sp_txt(ci)}"
        md.append(f"| {u} | {NAME[x]} | {sp_txt(ci)} | {c} | {other} | {rd} |")
md.append("\n**Result: " + ("WEAK, not reportable (" + "; ".join(weak) + ")." if weak else "ok (every gating figure has >= 10 clean pairs, a decided or narrow CI and a clean A/A, no COLLISION, one JVM heap per unit).") + "**")
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(w + "\n" for w in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)
