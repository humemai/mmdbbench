#!/usr/bin/env python3
"""lucene_verdict.py: apply the pre-registered Lucene-vs-jvector decision question (README 'Lucene arms and build time
study', 'Decision question, pre-registered', rules of reading 1-7, plus the recall-side rule of 'Pre-registered rule for
the feature request') to the timed cell layer1-out-lucene/dbpedia-openai3-1536-100000/ab-lucene.

Reads only files: arms.txt, ab.txt, fig-*.jsonl, *.json (JMH), results-lu.jsonl, laptop_noise.jsonl. Re-runs tools/ab.py on
the fig files WITH the noise log (ab.txt filters out the 'noise:' lines, so the reasons for dropped rounds are not in it) and
cross-checks clean-pair counts and medians against ab.txt. Stdlib only. Writes nothing but stdout.

Run: TMPDIR=<scratch> uv run --no-project --no-config python lucene_verdict.py > result.txt
"""
import glob, hashlib, json, os, re, statistics, subprocess, sys, tempfile

BENCH = os.path.expanduser("~/repos/humemai/arcadedb-embedded-python/.notes/bench")
SCR = os.path.expanduser("~/build-scratch/vector-quant-screen")
CELLDIR = SCR + "/layer1-out-lucene/dbpedia-openai3-1536-100000"
OUT = CELLDIR + "/ab-lucene"
AB = BENCH + "/tools/ab.py"
NOISE = os.path.expanduser("~/build-scratch/laptop_noise.jsonl")
DECIDING = ["dbpedia-openai3-1536-100000", "dbpedia-openai3-768-100000", "dbpedia-openai3-256-100000"]
STATS = ["lat50", "lat95", "lat99", "qps1", "qpsN", "rss", "rssanon", "rssfile"]
RULE_STATS = ["lat50", "lat95", "lat99", "qps1", "qpsN", "rss"]   # timed figures of the decision question (build/peak build RSS: no timed figure here)
UNIT = {"lat50": "us", "lat95": "us", "lat99": "us", "qps1": "ops/s", "qpsN": "ops/s", "rss": "MB", "rssanon": "MB", "rssfile": "MB"}
PAIRS = [("jv-PQ192", "lu-BBQ1", "32x"), ("jv-PQ384", "lu-BBQ2", "16x")]


def fig(stat, a, b):
    return f"{OUT}/fig-{stat}-{a}-vs-{b}.jsonl"


def window_noise(tmp):
    """Copy of the noise log restricted to the study's time span (ab.py looks samples up by time window only)."""
    t0s, t1s = [], []
    for f in glob.glob(OUT + "/fig-*.jsonl"):
        for l in open(f):
            r = json.loads(l)
            t0s.append(r["t0"]); t1s.append(r["t1"])
    lo, hi = min(t0s) - 30, max(t1s) + 30
    path = os.path.join(tmp, "noise-window.jsonl")
    n = 0
    with open(NOISE) as src, open(path, "w") as dst:
        for l in src:
            if not l.strip():
                continue
            ts = json.loads(l).get("ts", 0)
            if lo <= ts <= hi:
                dst.write(l if l.endswith("\n") else l + "\n"); n += 1
    return path, n


def run_ab(path, noise, stat):
    cmd = [sys.executable, "-I", AB, path, "--noise", noise] + (["--higher-is-better"] if stat.startswith("qps") else [])
    txt = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
    d = {"txt": txt, "dropped_rounds": sorted({int(x) for x in re.findall(r"dropped round (\d+)", txt)} - {0})}   # round 0 is the warm-up ab.py always drops
    m = re.search(r"clean pairs (\d+), dropped (\d+)", txt); d["clean"], d["ndropped"] = int(m.group(1)), int(m.group(2))
    m = re.search(r"median ratio B vs A ([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", txt)
    d["med"], d["lo"], d["hi"] = (float(m.group(1)), float(m.group(2)), float(m.group(3))) if m else (None, None, None)
    d["collision"] = "COLLISION" in txt
    d["drop_lines"] = [l for l in txt.splitlines() if l.startswith(("noise:", "pair:"))]
    return d


def abtxt_blocks():
    blocks, cur = {}, None
    for l in open(OUT + "/ab.txt"):
        l = l.rstrip("\n")
        if l.startswith("== "):
            cur = l[3:]; blocks[cur] = {}
        elif cur and (m := re.match(r"clean pairs (\d+)", l)):
            blocks[cur]["clean"] = int(m.group(1))
        elif cur and (m := re.match(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", l)):
            blocks[cur]["med"], blocks[cur]["lo"], blocks[cur]["hi"] = map(float, m.groups())
    return blocks


def abs_median(path, arm_side, dropped):
    vals = [json.loads(l) for l in open(path)]
    v = [r["value"] for r in vals if r["arm"] == arm_side and r["round"] != 0 and r["round"] not in dropped]
    return statistics.median(v), len(v)


def fmt(x, nd=3):
    return "n/a" if x is None else f"{x:.{nd}f}"


def status(d):
    if d["hi"] < 1.0:
        return "Lucene better"
    if d["lo"] > 1.0:
        return "Lucene worse"
    return "no detectable difference"


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def main():
    rows = [json.loads(l) for l in open(CELLDIR + "/results-lu.jsonl")]
    build = {r["arm"]: r for r in rows if r["phase"] == "build"}
    calib = {r["arm"]: r for r in rows if r["phase"] == "calib"}
    mem = {r["arm"]: r for r in rows if r["phase"] == "mem"}
    qrows = {}
    for r in rows:
        if r["phase"] == "query":
            qrows.setdefault(r["arm"], []).append(r)
    blocks = abtxt_blocks()
    out = []
    P = out.append

    # ---- timed cells present
    present = [c for c in DECIDING if os.path.exists(f"{SCR}/layer1-out-lucene/{c}/ab-lucene/ab.txt")]
    P("## 0. Cells")
    P(f"deciding cells (rule): {', '.join(DECIDING)}")
    P(f"cells with a finished timed Lucene study (ab-lucene/ab.txt): {len(present)} of {len(DECIDING)}: {', '.join(present)}")
    P("")

    with tempfile.TemporaryDirectory() as tmp:
        noise, nn = window_noise(tmp)
        res = {}
        for a, b in [("jv-FP32", "jv-PQ192"), ("jv-FP32", "jv-PQ384"), ("jv-FP32", "lu-FP32"), ("lu-FP32", "lu-BBQ1"),
                     ("lu-FP32", "lu-BBQ2"), ("lu-FP32", "lu-SQ8"), ("jv-PQ192", "lu-BBQ1"), ("jv-PQ384", "lu-BBQ2")]:
            for s in STATS:
                res[(s, a, b)] = run_ab(fig(s, a, b), noise, s)

    # ---- provenance
    P("## 1. Provenance")
    arms = open(OUT + "/arms.txt").read()
    jar_line = re.search(r"([0-9a-f]{64})\s+jvector-4\.0\.1\.jar", arms).group(1)
    lu_line = re.search(r"([0-9a-f]{64})\s+/\S*lucene-core-10\.5\.2\.jar", arms).group(1)
    jar_now = sha(SCR + "/venv/lib/python3.14/site-packages/arcadedb_embedded/jars/jvector-4.0.1.jar")
    lu_now = sha(SCR + "/lucene-ref/jars/lucene-core-10.5.2.jar")
    P(f"- jvector jar recorded in arms.txt {jar_line[:12]}, on disk now {jar_now[:12]}: {'same' if jar_line == jar_now else 'DIFFERENT'}")
    P(f"- lucene-core 10.5.2 jar recorded {lu_line[:12]}, on disk now {lu_now[:12]}: {'same' if lu_line == lu_now else 'DIFFERENT'}")
    P("- " + re.search(r"cell dbpedia.*", arms).group(0).strip())
    P("- JDK: " + re.search(r"run JDK: (.*)", arms).group(1).strip())
    for arm in ["jv-FP32", "jv-PQ192", "jv-PQ384", "lu-FP32", "lu-BBQ1", "lu-BBQ2", "lu-SQ8"]:
        c = calib[arm]; b = build[arm]
        P(f"- {arm}: calibrated ef {c['ef']} rerank {c['rerank']} recall@10 {c['recall10']} (target {c['target']}, reached {c['reached']}); M {b['m']} beam {b['beam_width']}"
          + (f"; build threads {b['build_threads']}" if "build_threads" in b else f"; build cpus {b.get('cpus')}"))
    ps = {a: os.stat(os.path.realpath(f"{CELLDIR}/{a}.query.log")).st_mtime for a in ["jv-PQ192", "lu-BBQ1"]}
    import time
    P("- prep logs: jv-PQ192.query.log (symlink into layer1-out, not re-run for this cell) mtime " + time.strftime("%Y-%m-%d %H:%M", time.localtime(ps["jv-PQ192"])) +
      ", lu-BBQ1.query.log mtime " + time.strftime("%Y-%m-%d %H:%M", time.localtime(ps["lu-BBQ1"])))
    thr = 0
    for f in glob.glob(OUT + "/*.meta"):
        thr = max(thr, json.load(open(f)).get("throttle_ms", 0))
    P(f"- max throttle_ms over {len(glob.glob(OUT + '/*.meta'))} timed runs: {thr}")
    P(f"- noise log window used for the re-run of ab.py: {nn} samples")
    anycol = [k for k, d in res.items() if d["collision"]]
    P(f"- COLLISION in any of {len(res)} figures: {'YES ' + str(anycol[:3]) if anycol else 'none'}")
    mism = []
    for (s, a, b), d in res.items():
        k = blocks.get(f"{s}-{a}-vs-{b}")
        if not k or k.get("clean") != d["clean"] or abs(k.get("med", -1) - d["med"]) > 1e-9:
            mism.append((s, a, b))
    P(f"- cross-check of the re-run against ab.txt (clean pairs and median, {len(res)} figures): {'all equal' if not mism else 'MISMATCH ' + str(mism)}")
    mc = min(d["clean"] for d in res.values())
    P(f"- minimum clean pairs over all figures: {mc} (campaign rule: >= 10 clean pairs for gaps below 1.3x); figures below 10: {[k for k, d in res.items() if d['clean'] < 10] or 'none'}")
    P("- dropped rounds by figure (ab.py rerun with the noise log; ab.txt hides the 'noise:' lines):")
    allr = {}
    for (s, a, b), d in res.items():
        for l in d["drop_lines"]:
            m = re.search(r"dropped round (\d+) (?:arm [AB] )?\(([A-Z-]+)", l)
            if m and int(m.group(1)) != 0:
                allr.setdefault((int(m.group(1)), m.group(2)), set()).add(f"{s}:{a}/{b}")
    for (rd, why), figs in sorted(allr.items()):
        P(f"  - round {rd} {why}: dropped in {len(figs)} of {len(res)} figures")
    P("")

    # ---- per-arm table
    P("## 2. Per-arm table (dbpedia-openai3-1536-100000, 1000 queries, cores 6,7, one fresh JMH JVM per run)")
    P("Absolute figures: median of the arm's own timed runs over the rounds that were clean in the pair named in the last column (round 0 and every dropped round excluded); informational, the rule reads the ratios in section 3.")
    P("")
    P("| arm | ef | R | recall@10 | p50 us | p95 us | p99 us | qps 1 thr | qps 2 thr | rss MB | rssanon MB | rssfile MB | n runs | source pair |")
    P("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    src = {"jv-FP32": ("jv-FP32", "lu-FP32", "A"), "lu-FP32": ("jv-FP32", "lu-FP32", "B"), "jv-PQ192": ("jv-PQ192", "lu-BBQ1", "A"), "lu-BBQ1": ("jv-PQ192", "lu-BBQ1", "B"),
           "jv-PQ384": ("jv-PQ384", "lu-BBQ2", "A"), "lu-BBQ2": ("jv-PQ384", "lu-BBQ2", "B"), "lu-SQ8": ("lu-FP32", "lu-SQ8", "B")}
    absv = {}
    for arm, (a, b, side) in src.items():
        c = calib[arm]
        for s in STATS:
            m, n = abs_median(fig(s, a, b), side, set(res[(s, a, b)]["dropped_rounds"]))
            absv[(arm, s)] = m
            nn_ = n
        P(f"| {arm} | {c['ef']} | {c['rerank']} | {c['recall10']:.4f} | " + " | ".join(f"{absv[(arm, s)]:.0f}" for s in STATS) + f" | {nn_} | {a} vs {b} ({side}) |")
    P("")

    P("Index size, build and memory rows from the untimed prep (information; build seconds are NOT timed on the timed pair, see limits):")
    P("")
    P("| arm | quantized index MB (graph+codes / index_bytes) | + fp32 if R>0 MB | disk total MB | build_s (untimed) | build threads/cpus | peak build RSS MB | peak build heap MB |")
    P("|---|---|---|---|---|---|---|---|")
    qidx, fidx = {}, {}
    for arm in ["jv-FP32", "jv-PQ192", "jv-PQ384", "lu-FP32", "lu-BBQ1", "lu-BBQ2", "lu-SQ8"]:
        b = build[arm]
        if arm.startswith("jv"):
            q = b["graph_bytes"] + b["codes_bytes"]; f = q + (b["fp32_bytes"] if calib[arm]["rerank"] > 0 else 0); tot = q + b["fp32_bytes"]
        else:
            q = b["index_bytes"]; f = b["db_bytes"]; tot = b["db_bytes"]
        qidx[arm], fidx[arm] = q, f
        P(f"| {arm} | {q / 1e6:.1f} | {f / 1e6:.1f} | {tot / 1e6:.1f} | {b['build_s']:.1f} | {b.get('build_threads', 'cpus ' + str(b.get('cpus')))} | {b['peak_rss_mb']} | {b['peak_heap_mb']} |")
    P("")
    P("Heap after GC at the untimed query pass (mem rows): " + "; ".join(f"{a} {mem[a]['heap_used_gc_mb']} MB" for a in ["jv-FP32", "jv-PQ192", "jv-PQ384", "lu-FP32", "lu-BBQ1", "lu-BBQ2", "lu-SQ8"]) + f" (fp32 base = {build['jv-FP32']['fp32_bytes'] / 1048576:.0f} MiB).")
    P("")

    # ---- rule
    P("## 3. The decision question, applied (A = jvector PQ arm, B = Lucene BBQ arm; ratio B/A < 1 = Lucene better, 95% interval of ab.py --noise)")
    P("")
    for a, b, bucket in PAIRS:
        P(f"### {b} vs {a} ({bucket} bucket)")
        P("")
        P("| metric | median B/A | 95% CI | clean pairs | dropped | status in this cell | cells with data | rule status (2 of 3 cells) |")
        P("|---|---|---|---|---|---|---|---|")
        for s in RULE_STATS:
            d = res[(s, a, b)]
            st = status(d)
            wins = 1 if st == "Lucene better" else 0
            rs = "not decidable: 1 of 3 cells" if len(present) < 2 else ("WIN" if wins >= 2 else "no win")
            if len(present) < 2:
                rs += {"Lucene better": " (win here, needs a second cell)", "Lucene worse": " (loss here)", "no detectable difference": " (tie here)"}[st]
            P(f"| {s} | {fmt(d['med'])} | [{fmt(d['lo'])}, {fmt(d['hi'])}] | {d['clean']} | {d['dropped_rounds'] or '-'} | {st} | {len(present)} | {rs} |")
        # deterministic accounting
        for label, qa, qb in [("disk, quantized index only (jv graph+codes vs lu index_bytes)", qidx[a], qidx[b]),
                              ("disk with the raw fp32 each arm needs at its R (jv + fp32 if R>0 vs lu db_bytes)", fidx[a], fidx[b])]:
            ch = (qb - qa) / qa
            st = "Lucene better (lower by more than 5%)" if ch < -0.05 else "Lucene worse (higher by more than 5%)" if ch > 0.05 else "within 5%: no difference"
            P(f"| {label} | {qb / qa:.3f} | {qa / 1e6:.1f} MB vs {qb / 1e6:.1f} MB | accounting | - | {st} | {len(present)} | not decidable: 1 of 3 cells |")
        P("| build time (buildtotal), peak RSS during build | - | - | - | - | no timed figure: STUDY=build was not run for this cell (untimed prep rows above only) | 0 | no figure |")
        P("")
        # recall side
        ra, rb = calib[a]["recall10"], calib[b]["recall10"]
        best = lambda arm: max(r["recall10"] for r in qrows[arm] if r["rerank"] == 5 and r["ef"] <= 50)
        P(f"Recall side (rule 5, bar +0.02 at the same or smaller code size): at the timed settings {b} {rb:.4f} (ef {calib[b]['ef']}, R {calib[b]['rerank']}) vs {a} {ra:.4f} (ef {calib[a]['ef']}, R {calib[a]['rerank']}), delta {rb - ra:+.4f}; "
          f"best recall@10 with R=5, ef<=50 over the prep grid {best(b):.4f} vs {best(a):.4f}, delta {best(b) - best(a):+.4f}; code bytes per vector: {b} {json.loads(build[b]['files'])['veq'] / 100000:.1f} vs {a} {build[a]['codes_bytes'] / 100000:.1f}. "
          f"Bar met: {'YES' if best(b) - best(a) >= 0.02 else 'NO'}.")
        P("")

    # ---- differential
    P("## 4. Differential (derived from section 3's intervals, NOT part of the pre-registered rule): is the gap the quantizer or the graph path?")
    P("Quantizer-only effect = each quantized arm over its own fp32 arm (same engine, same harness). Ratio of the two effects, interval by dividing the interval ends (conservative, wider than a joint bootstrap). Below 1 = Lucene's quantizer speeds up more than jvector's.")
    P("")
    jvfp = {s: res[(s, "jv-FP32", "lu-FP32")] for s in STATS}
    P("fp32 harness-check pair `jv-FP32` (A) vs `lu-FP32` (B), both ef 50 R 0, recall@10 " + f"{calib['jv-FP32']['recall10']:.4f} vs {calib['lu-FP32']['recall10']:.4f}: " +
      "; ".join(f"{s} {fmt(jvfp[s]['med'])} [{fmt(jvfp[s]['lo'])}, {fmt(jvfp[s]['hi'])}]" for s in ["lat50", "lat95", "lat99", "qps1", "qpsN", "rss"]))
    P("")
    P("| bucket | metric | lu quantizer / lu-FP32 | jv quantizer / jv-FP32 | ratio of effects [conservative interval] | Lucene vs jvector (A/B direct) | reading |")
    P("|---|---|---|---|---|---|---|")
    for a, b, bucket in PAIRS:
        for s in RULE_STATS:
            l = res[(s, "lu-FP32", b)]; j = res[(s, "jv-FP32", a)]; dd = res[(s, a, b)]
            r = l["med"] / j["med"]; lo = l["lo"] / j["hi"]; hi = l["hi"] / j["lo"]
            rd = "no detectable quantizer difference" if lo <= 1.0 <= hi else ("Lucene quantizer effect larger" if hi < 1.0 else "jvector quantizer effect larger")
            P(f"| {bucket} {b} vs {a} | {s} | {fmt(l['med'])} | {fmt(j['med'])} | {r:.3f} [{lo:.3f}, {hi:.3f}] | {fmt(dd['med'])} | {rd} |")
    P("")

    # ---- SQ8
    P("## 5. lu-SQ8 (4x bucket, no same-bucket jvector arm in this cell: jv-INT8 is a SKIP row, jvector 4.0.1 has no INT8)")
    P("")
    P("| metric | lu-SQ8 / lu-FP32 median [CI] | clean pairs |")
    P("|---|---|---|")
    for s in STATS:
        d = res[(s, "lu-FP32", "lu-SQ8")]
        P(f"| {s} | {fmt(d['med'])} [{fmt(d['lo'])}, {fmt(d['hi'])}] | {d['clean']} |")
    P("")
    P("Other quantizer-vs-own-fp32 rows in the same cell, for reference: " + "; ".join(
        f"{b}/{a0} lat50 {fmt(res[('lat50', a0, b)]['med'])} [{fmt(res[('lat50', a0, b)]['lo'])}, {fmt(res[('lat50', a0, b)]['hi'])}]" for a0, b in
        [("jv-FP32", "jv-PQ192"), ("jv-FP32", "jv-PQ384"), ("lu-FP32", "lu-BBQ1"), ("lu-FP32", "lu-BBQ2"), ("lu-FP32", "lu-SQ8")]))
    P("")

    # ---- verdict
    P("## 6. Rule outcome")
    wins = []
    for a, b, bucket in PAIRS:
        for s in RULE_STATS:
            if status(res[(s, a, b)]) == "Lucene better":
                wins.append(f"{b}/{s}")
    recall_met = any(max(r["recall10"] for r in qrows[b] if r["rerank"] == 5 and r["ef"] <= 50) - max(r["recall10"] for r in qrows[a] if r["rerank"] == 5 and r["ef"] <= 50) >= 0.02 for a, b, _ in PAIRS)
    P(f"- timed cells available: {len(present)} of 3; the rule needs a metric won in 2 of 3 cells, so no metric can be a rule-level Lucene win from this cell alone (rule 3).")
    P(f"- Lucene better in this cell by the ab.py interval (rule 1), {len(wins)} of {len(PAIRS) * len(RULE_STATS)} bucket x timed-figure cells: {', '.join(wins) or 'none'}.")
    P(f"- recall-side rule (5): bar met by any pair: {'YES' if recall_met else 'NO'}.")
    P(f"- cost wins without a recall gap are reported, not a request by themselves (rule 5). Feature request to datastax/jvector on this evidence: {'YES' if recall_met else 'NO'}.")
    print("\n".join(out))


if __name__ == "__main__":
    main()
