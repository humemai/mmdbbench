"""make_tables_9219.py: reply tables for the PR #9219 replies (#9209, #9210, #9200), built only from the kept outputs
out/PHASE/CLASS-ARM-jdkJDK-rN.txt (arms: before = 1addb51950, after = ad42f5f32e; Temurin 25.0.4 with compact object
headers, Temurin 21.0.12; cores 10-11). Every output's engine line is checked against its arm's build and its JDK.
  9209   per build and JVM: automatic flushes per run, misses of memtable documents per run (of queries), misses of
         segment documents over all runs; the same for the COMPACT INDEX variant (one run per arm and JDK)
  9210   per build and JVM: query median before, D's compaction per run, the longest overlapping query on D per run, its
         share of the compaction (range), longest / median (range), overlapping queries (range), and E's control
  9200   per JDK and way: before and after median (range) of the per-run values, ratio of medians before / after,
         bootstrap 95% interval (10,000 resamples, seed 1), two-sided Mann-Whitney U p, n per arm; plus each run's
         recall line and same-ids line
Run: uv run --no-project --no-config --with numpy --with scipy python make_tables_9219.py [9209 9210 9200]
"""
import glob
import os
import re
import sys

H = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(H, "out")
BUILD = {"before": "1addb519505253cbad99d1744d1abd23972928a8", "after": "ad42f5f32eeaf2d80fdd42524a027e226da35e49"}
JAVA = {25: "25.0.4", 21: "21.0.12"}
SHA = {"before": "1addb51950", "after": "ad42f5f32e"}
JVM = {25: "Temurin 25", 21: "Temurin 21"}


def files(phase, cls, arm, jdk):
    ps = sorted(glob.glob(os.path.join(OUT, phase, f"{cls}-{arm}-jdk{jdk}-r*.txt")))
    ps = [p for p in ps if re.search(r"-r\d+\.txt$", p)]
    out = []
    for p in ps:
        t = open(p).read()
        e = re.search(r"engine 26\.10\.1-SNAPSHOT (\w+), java (\S+?),?\s", t)
        assert e and e[1] == BUILD[arm] and e[2] == JAVA[jdk], (p, e and e.groups())
        assert re.search(r"^VERDICT (ok|dirty)", t, re.M), p
        out.append((p, t))
    return out


def n(s):
    return int(s.replace(",", ""))


def t9209():
    for phase, cls, title in (("miss", "SparseQueryMissesFlushedDocs", "filed repro"),
                              ("misscmp", "SparseMissesDuringCompactIndex", "COMPACT INDEX every 5 s")):
        print(f"### #9209 {title} ({cls})\n")
        print("| build, JVM | automatic flushes per run | queries for a document in the memtable that missed it, per run | queries for a document in a segment that missed it, all runs |"
              + (" `COMPACT INDEX` runs per run |" if phase == "misscmp" else ""))
        print("|---|---|---|---|" + ("---|" if phase == "misscmp" else ""))
        tot = {}
        for arm in ("before", "after"):
            for jdk in (25, 21):
                fl, rec, oq, om, cx = [], [], 0, 0, []
                rq = rm = nf = 0
                for p, t in files(phase, cls, arm, jdk):
                    c = re.search(r"(?<![\d,])(\d[\d,]*) documents committed \(([\d,]+) postings, (\d+) automatic memtable flushes\)", t)
                    r = re.search(r"^recent documents: ([\d,]+) queries, (\d+) did not find", t, re.M)
                    o = re.search(r"^old documents:\s+([\d,]+) queries, (\d+) did not find", t, re.M)
                    fl.append(c[3]); nf += int(c[3]); rq += n(r[1]); rm += n(r[2])
                    rec.append(f"{n(r[2]):,} of {n(r[1]):,}")
                    oq += n(o[1]); om += n(o[2])
                    ci = re.search(r"^COMPACT INDEX runs: (\d+)", t, re.M)
                    if ci:
                        cx.append(ci[1])
                t0 = tot.setdefault(arm, [0, 0, 0, 0, 0]); t0[0] += rm; t0[1] += rq; t0[2] += om; t0[3] += oq; t0[4] += nf
                print(f"| `{SHA[arm]}`, {JVM[jdk]} | {', '.join(fl)} | {'; '.join(rec)} | {om:,} of {oq:,} |" + (f" {', '.join(cx)} |" if phase == "misscmp" else ""))
        print()
        for arm, (a, b, c2, d, f) in tot.items():
            print(f"totals {SHA[arm]} both JDKs: memtable-document misses {a:,} of {b:,} queries, segment-document misses {c2:,} of {d:,}, automatic flushes {f}")
        print()


def t9210():
    cls = "SparseQueryBlockedByCompaction"
    print(f"### #9210 filed repro ({cls})\n")
    print("| build, JVM | query median before | compaction of D, per run | longest query on D during it, per run | longest / compaction | longest / median | queries that overlapped it | compaction of E, per run | longest query on D during E, per run |")
    print("|---|---|---|---|---|---|---|---|---|")
    for arm in ("before", "after"):
        for jdk in (25, 21):
            med, dc, dl, sh, lm, ov, ec, el = [], [], [], [], [], [], [], []
            for p, t in files("block", cls, arm, jdk):
                b = re.search(r"queries on D before any compaction: (\d+), median ([\d.]+) ms", t)
                d = re.search(r"^COMPACT INDEX on D .*?: compaction (\d+) ms; (\d+) queries overlapped it, the longest took ([\d.]+) ms", t, re.M)
                e = re.search(r"^COMPACT INDEX on E .*?: compaction (\d+) ms; (\d+) queries overlapped it, the longest took ([\d.]+) ms", t, re.M)
                m = float(b[2]); med.append(m)
                dc.append(int(d[1])); dl.append(float(d[3])); ov.append(int(d[2]))
                sh.append(float(d[3]) / int(d[1])); lm.append(float(d[3]) / m)
                ec.append(int(e[1])); el.append(float(e[3]))
            rng_ = f"{min(med):.1f} ms" if min(med) == max(med) else f"{min(med):.1f} to {max(med):.1f} ms"
            print(f"| `{SHA[arm]}`, {JVM[jdk]} | {rng_} | {' / '.join(f'{x:,}' for x in dc)} ms | "
                  f"{' / '.join(f'{x:,.1f}' for x in dl)} ms | {min(sh):.3f} to {max(sh):.3f} | {min(lm):.0f}x to {max(lm):.0f}x | "
                  f"{min(ov)} to {max(ov)} | {' / '.join(str(x) for x in ec)} ms | {' / '.join(f'{x:.1f}' for x in el)} ms |")
    print()


def t9200():
    import numpy as np
    from scipy.stats import mannwhitneyu
    cls = "SparseScorerCost"
    ways = ["topK default", "topK serial", "window MaxScore"]
    rng = np.random.default_rng(1)
    print(f"### #9200 filed repro ({cls}), ms per query; a run's value is the median of its 5 timed rounds of 1,000 queries\n")
    print("| JDK | way | metric | n before / after | `1addb51950` median (range) | `ad42f5f32e` median (range) | before / after, ratio of medians | bootstrap 95% interval | Mann-Whitney U p (two-sided) |")
    print("|---|---|---|---|---|---|---|---|---|")
    notes = []
    for jdk in (25, 21):
        data = {}
        for arm in ("before", "after"):
            rows = []
            for p, t in files("cost", cls, arm, jdk):
                rec = {}
                for w in ways:
                    m = re.search(rf"^{re.escape(w)}\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*$", t, re.M)
                    rec[w] = tuple(map(float, m.groups()))
                rc = re.search(r"^recall@10: (.*)$", t, re.M)[1]
                si = re.search(r"^same ids in the same order as topK serial: (.*)$", t, re.M)[1]
                notes.append(f"- JDK {jdk} {arm} {os.path.basename(p)}: recall@10 {rc}; same ids as topK serial: {si}")
                rows.append(rec)
            data[arm] = rows
        for w in ways:
            for k, metric in enumerate(("p50", "p99", "mean")):
                a = np.array([r[w][k] for r in data["before"]])
                b = np.array([r[w][k] for r in data["after"]])
                if len(a) == 0 or len(b) == 0:
                    continue
                ra = np.median(rng.choice(a, (10_000, len(a))), axis=1)
                rb = np.median(rng.choice(b, (10_000, len(b))), axis=1)
                lo, hi = np.percentile(ra / rb, [2.5, 97.5])
                pv = mannwhitneyu(a, b, alternative="two-sided", method="auto").pvalue
                print(f"| {jdk} | `{w}` | {metric} | {len(a)} / {len(b)} | {np.median(a):.3f} ({a.min():.3f} to {a.max():.3f}) | "
                      f"{np.median(b):.3f} ({b.min():.3f} to {b.max():.3f}) | {np.median(a) / np.median(b):.2f}x | {lo:.2f} to {hi:.2f} | {pv:.2g} |")
    print()
    print("\n".join(notes))
    print()


if __name__ == "__main__":
    for x in sys.argv[1:] or ["9209", "9210", "9200"]:
        {"9209": t9209, "9210": t9210, "9200": t9200}[x]()
