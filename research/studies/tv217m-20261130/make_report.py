"""Writes REPORT.md, the comment for tiervec#216: every figure comes from the run files in main/runs and the dumps (post hoc split)."""
import re
import sys
from pathlib import Path
from statistics import median

KIT = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT))
from score import CELLS, figures, parse, validity  # noqa: E402

RUNS = KIT / "main" / "runs"
LONG = ["cand", "defdel", "dbdel"]
data = {c: [{b: parse(RUNS / f"{c}.r{n}.{b}.txt") for b in ("base", "head")} for n in range(1, 6) if (RUNS / f"{c}.r{n}.done").exists()] for c in CELLS}
assert all(len(v) == 5 and all(validity(p[b])[0] for p in v for b in p) for v in data.values()), "the text says 5 counted pairs in every cell"
fig = {c: [(figures(p["base"]), figures(p["head"])) for p in v] for c, v in data.items()}


def m(c, k, side):
    return median(p[side][k] for p in fig[c])


def rng(c, k, side):
    v = [p[side][k] for p in fig[c]]
    return min(v), max(v)


def ratio(c, k):
    return median(h[k] / b[k] for b, h in fig[c])


def diff(c, k):
    return median(h[k] - b[k] for b, h in fig[c])


def pct(r):
    return f"{(r - 1) * 100:+.1f}%"


def ms(v):
    return f"{v / 1000:.1f} s" if v >= 1000 else (f"{v:.1f} ms" if v >= 1 else f"{v:.2f} ms")


assert all(h["back-pressure waits"] == 0 for c in CELLS for _, h in fig[c]), "text says no add waited with the PR"
assert all(b["longest time in add ms"] >= 9999 for c in LONG for b, _ in fig[c]), "text says main reached the 10 s bound in every long run"
assert all(h["seals beside a merge"] == 0 for _, h in fig["def"])

dec = (KIT / "main" / "decompose.txt").read_text().split("== ")
block = {b.split("\n", 1)[0]: b for b in dec if b.strip()}


def period(cell, per):
    x = re.search(rf"^{per}\s+rounds (\d+) searches \S+\s+p50us main (\S+) PR (\S+)\s+ratio median (\S+) \((\S+) to (\S+)\)\s+segments (\S+)/(\S+)", block[cell], re.M)
    return dict(rounds=int(x[1]), main=float(x[2]), pr=float(x[3]), r=float(x[4]), lo=float(x[5]), hi=float(x[6]), seg_main=float(x[7]), seg_pr=float(x[8]))


def exact_ratio(cell, scope):
    return float(re.search(rf"exact p50 ratio {scope}: (\S+)", block[cell])[1])


dd, da = period("defdel", "during"), period("defdel", "after")
long_lo = min(m(c, "longest delay ms", 0) for c in LONG)
long_hi = max(m(c, "longest delay ms", 0) for c in LONG)
pr_lo = min(m(c, "longest delay ms", 1) for c in LONG)
pr_hi = max(m(c, "longest delay ms", 1) for c in LONG)
pr_worst = max(rng(c, "longest delay ms", 1)[1] for c in CELLS)
all_r = {c: ratio(c, "all p50 us") for c in CELLS}
name = {"cand": "`cand` (candidate policy, sift128)", "def": "`def` (control, sift128)", "defdel": "`defdel` (compaction, sift128)", "dbdel": "`dbdel` (compaction, dbpedia768)"}

t = []
t.append("## Result: the rules I posted give B (opt-in), because one search bound failed")
t.append("")
t.append(f"The question is whether #217 should be on by default (A, as built) or sit behind a setting that is off by default (B). I measured `main` (`2feb677`) against #217 (`6723b16`) under [the rules posted before the first run](https://github.com/humemai/tiervec/issues/216#issuecomment-7259830129): 5 pairs in each of 4 cells, all 20 counted. With the PR no add waited for room in any run. On `main`, in the three cells with a long rebuild, the longest delay of one add was {ms(long_lo)} to {ms(long_hi)} (medians per cell). The failed bound is in one cell, the compaction on sift128: the median search during the writes was {(all_r['defdel'] - 1) * 100:.1f}% slower with the PR, and the bound was +10%. I have not merged #217.")
t.append("")
t.append("| | A: on by default (as built) | B: opt-in, setting off (same as `main`) |")
t.append("| --- | --- | --- |")
t.append(f"| Longest delay of one add, long rebuild (cell medians) | {ms(pr_lo)} to {ms(pr_hi)} | {ms(long_lo)} to {ms(long_hi)} |")
t.append(f"| Back-pressure waits, long rebuild (cell medians) | 0 | {min(m(c, 'back-pressure waits', 0) for c in LONG):,.0f} to {max(m(c, 'back-pressure waits', 0) for c in LONG):,.0f} |")
t.append("| Default policy with only short merges | no seal beside a merge, no wait, search within bounds | the same |")
t.append(f"| Median search during the writes, against `main` | {pct(min(all_r.values()))} to {pct(max(all_r.values()))} by cell | unchanged |")
t.append("| Code still needed | none | a new setting in `Config` |")
t.append("")
t.append("### Delay of one add")
t.append("")
t.append("From the time an add was due to its return, `main` / PR, medians of 5 runs. `cand` writes at the 400 adds/s that #4 used for sift128.")
t.append("")
t.append("| Cell | p50 | p99 | longest | back-pressure waits | longest merge |")
t.append("| --- | ---: | ---: | ---: | ---: | ---: |")
for c in CELLS:
    t.append(f"| {name[c]} | {ms(m(c, 'delay p50 ms', 0))} / {ms(m(c, 'delay p50 ms', 1))} | {ms(m(c, 'delay p99 ms', 0))} / {ms(m(c, 'delay p99 ms', 1))} | {ms(m(c, 'longest delay ms', 0))} / {ms(m(c, 'longest delay ms', 1))} | {m(c, 'back-pressure waits', 0):,.0f} / {m(c, 'back-pressure waits', 1):,.0f} | {m(c, 'longest merge s', 0):.1f} s / {m(c, 'longest merge s', 1):.1f} s |")
t.append("")
t.append(f"In every long-rebuild run on `main` one add stayed inside `add` for 10 s, which is the bound on that wait. The longest delay of any add with the PR, in any run, was {ms(pr_worst)}.")
t.append("")
t.append("### Search while writing")
t.append("")
t.append("PR against `main`, median of the 5 paired ratios (latency) and differences (recall@10 at `ef` 100). Segments are the mean and the maximum that searches saw during long merges.")
t.append("")
t.append("| Cell | all: p50 | all: p99 | all: recall | long merge: p50 | long merge: p99 | long merge: recall | segments, `main` / PR |")
t.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |")
for c in CELLS:
    row = f"| {name[c]} | {pct(ratio(c, 'all p50 us'))} | {pct(ratio(c, 'all p99 us'))} | {diff(c, 'all recall'):+.4f} |"
    if c in LONG:
        row += f" {pct(ratio(c, 'long p50 us'))} | {pct(ratio(c, 'long p99 us'))} | {diff(c, 'long recall'):+.4f} | {m(c, 'long segments mean', 0):.1f} (max {rng(c, 'long segments max', 0)[1]:.0f}) / {m(c, 'long segments mean', 1):.1f} (max {rng(c, 'long segments max', 1)[1]:.0f}) |"
    else:
        row += " none | none | none | |"
    t.append(row)
t.append("")
t.append("| Rule | `cand` | `def` | `defdel` | `dbdel` |")
t.append("| --- | --- | --- | --- | --- |")
t.append("| P1, the wait (longest delay at most 0.25, waits at most 0.10 of `main`'s) | PASS | | PASS | PASS |")
for tag, label in (("all", "P2a, all searches (p50 ≤ +10%, p99 ≤ +25%, recall ≥ -0.005)"), ("long", "P2b, searches during long merges (same bounds)")):
    cells = []
    for c in CELLS:
        if tag == "long" and c == "def":
            cells.append("")
            continue
        ok = ratio(c, f"{tag} p50 us") <= 1.10 and ratio(c, f"{tag} p99 us") <= 1.25 and diff(c, f"{tag} recall") >= -0.005
        cells.append("PASS" if ok else "**FAIL**")
    t.append(f"| {label} | " + " | ".join(cells) + " |")
t.append("| P3, ordinary default use | | PASS | | |")
summary = (KIT / "main" / "summary.md").read_text()
assert "P2 failures: ['defdel all']" in summary and "- B (opt-in)" in summary
t.append("")
t.append(f"P2b in `defdel` passes only just: its p50 ratio is {exact_ratio('defdel', 'longmerge'):.4f} against a bound of 1.10.")
t.append("")
t.append("### Recommendation")
t.append("")
t.append("I recommend B, because that is what the rules I fixed in advance give. On #217 I leaned to A before I had measured.")
t.append("")
t.append(f"The result is narrow, and this part is my reading after seeing the figures, not part of the rules. In `defdel` the searches form two groups of similar size, those during the compaction (about {dd['main'] / 1000:.1f} ms on `main`) and those after it (about {da['main'] / 1000:.1f} ms), so the median over all of them falls between the groups and moves more than either. Taken apart, the PR was {(dd['r'] - 1) * 100:.1f}% slower during the compaction and {(da['r'] - 1) * 100:.1f}% slower after it ({dd['pr'] - dd['main']:.0f} µs and {da['pr'] - da['main']:.0f} µs at the median). After the compaction the PR still held the segments that were sealed beside it ({da['seg_pr']:.1f} segments on average against {da['seg_main']:.1f}), because the default policy leaves them until a merge by count is due. If a stall of about {m('defdel', 'longest delay ms', 0) / 1000:.0f} s in `add` matters more to a default user than that search cost, A is the better choice.")
t.append("")
t.append("<details>")
t.append("<summary>Fixed layouts, memory, method, and limits</summary>")
t.append("")
t.append("Fixed layouts, one run each, information only. The first two rows of a data set hold the same number of rows; each later row holds more rows than the one before. Latency is the median in µs.")
t.append("")
t.append("| Data | Layout beside the base segment | full beam: at recall 0.95 | at 0.99 | split beam: at 0.95 | at 0.99 |")
t.append("| --- | --- | ---: | ---: | ---: | ---: |")
for f, label, extras in (("layout-sift", "sift128, 200,000", [(0, 8000), (1, 4000), (2, 4000), (4, 4000), (8, 4000)]), ("layout-db", "dbpedia768, 100,000", [(0, 8000), (1, 4000), (2, 4000), (4, 4000)])):
    d = parse(RUNS / f"{f}.txt")
    assert d["status"] == "OK"
    for e, tail in extras:
        lab = f"extra{e}_tail{tail}"
        v = {(y["split"], y["target"]): f"{float(y['p50us']):,.0f}" for y in d["matched"] if y["label"] == lab}
        what = f"a tail of {tail:,} (where `main` makes adds wait)" if e == 0 else f"{e} segment{'s' if e > 1 else ''} of 4,000 and a tail of {tail:,}"
        t.append(f"| {label} | {what} | {v[('false', '0.95')]} | {v[('false', '0.99')]} | {v[('true', '0.95')]} | {v[('true', '0.99')]} |")
t.append("")
t.append("Peak `bytesHeld` during the writes, sampled once a second, PR against `main`: " + ", ".join(f"`{c}` {pct(ratio(c, 'peak MB held'))}" for c in CELLS) + ". The memory of a build in progress is not in that number. The longest merge took longer with the PR, because one of its 4 threads seals: " + ", ".join(f"`{c}` {pct(ratio(c, 'longest merge s'))}" for c in LONG) + ".")
t.append("")
thr = max(float(p[b]["host"]["throttleMs"]) / 1000 / float(p[b]["host"]["wallSeconds"]) for v in data.values() for p in v for b in p)
oth = max(float(p[b]["host"]["foreignCores"]) for v in data.values() for p in v for b in p)
t.append(f"Method and validity: as in the rules comment. 40 timed runs in 20 pairs and 2 layout runs on 2026-11-30 from 02:37 to 05:08 KST, no failed run. The highest package throttle during a write stream was {thr:.1%} of its time, and the most that other processes used of the measured cores was {oth:.2f} core.")
t.append("")
t.append("Limits: one laptop with turbo on, so the times do not compare with those of #4. One writer and one searcher. Inserts only, apart from the one bulk delete before the writes in two cells. I chose sizes and rates so that a rebuild outlasts the tail. The candidate policy ran on sift128 only, and the 100 adds/s of #216 on dbpedia768 is not covered. Not tested: writes faster than one thread seals, a merge long enough to reach the limit on seals beside it, and the `INSERT` merge mode. The harness and the run files are not in `results/` yet.")
t.append("")
t.append("</details>")
text = "\n".join(t) + "\n"
assert ", " not in text
(KIT / "REPORT.md").write_text(text)
