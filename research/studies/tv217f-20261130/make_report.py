"""Writes REPORT.md, the comment for tiervec#216 on the second measurement. Every figure comes from the run files of this study (main/), its summary,
and, for the comparison, the run files of the first measurement (the folder given as the argument)."""
import re
import sys
from pathlib import Path
from statistics import median

KIT = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT))
from score import CELLS, figures, parse, validity  # noqa: E402

FIRST = Path(sys.argv[1])
RULES = sys.argv[2]
LONG = ["cand", "defdel", "dbdel"]
ORDER = ["cand", "def", "defdel", "dbdel"]
name = {"cand": "`cand` (candidate policy, sift128)", "def": "`def` (control, sift128)", "defdel": "`defdel` (compaction, sift128)", "dbdel": "`dbdel` (compaction, dbpedia768)"}


def load(runs):
    return {c: [{b: parse(runs / f"{c}.r{n}.{b}.txt") for b in ("base", "head")} for n in range(1, 6) if (runs / f"{c}.r{n}.done").exists()] for c in CELLS}


data, first = load(KIT / "main" / "runs"), load(FIRST / "main" / "runs")
for d in (data, first):
    assert all(len(v) == 5 and all(validity(p[b])[0] for p in v for b in p) for v in d.values()), "the text says 5 counted pairs in every cell"
fig = {c: [(figures(p["base"]), figures(p["head"])) for p in v] for c, v in data.items()}
old = {c: [(figures(p["base"]), figures(p["head"])) for p in v] for c, v in first.items()}


def m(c, k, side, f=None):
    return median(p[side][k] for p in (f or fig)[c])


def rng(c, k, side):
    v = [p[side][k] for p in fig[c]]
    return min(v), max(v)


def ratio(c, k, f=None):
    return median(h[k] / b[k] for b, h in (f or fig)[c])


def diff(c, k):
    return median(h[k] - b[k] for b, h in fig[c])


def pct(r):
    return f"{(r - 1) * 100:+.1f}%"


def ms(v):
    return f"{v / 1000:.1f} s" if v >= 1000 else (f"{v:.1f} ms" if v >= 1 else f"{v:.2f} ms")


summary = (KIT / "main" / "summary.md").read_text()
worst_cell = max(CELLS, key=lambda c: max(h["longest delay ms"] for _, h in fig[c]))
assert "P2 failures: ['defdel all', 'defdel long']" in summary and "- opt-in" in summary and "P3: True" in summary
assert "P1 passes in ['cand', 'defdel', 'dbdel']" in summary
assert all(h["back-pressure waits"] == 0 for c in CELLS for _, h in fig[c]), "text says no add waited with the fold build"
assert all(b["longest time in add ms"] >= 9999 for c in LONG for b, _ in fig[c]), "text says main reached the 10 s bound in every long run"
assert all(h["seals beside a merge"] == 0 for _, h in fig["def"])


def period(cell, per):
    block = summary.split(f"Periods of {cell} (", 1)[1].split("\n## ", 1)[0]
    x = re.search(rf"^\| {per} \| (\d+) \| (\d+) / (\d+) \| (\d+) / (\d+) \| (\S+) \((\S+) to (\S+)\) \| (\d+) / (\d+) \| (\S+) \| (\S+) \| (\S+) / (\S+) \|", block, re.M)
    return dict(pairs=int(x[1]), n_main=int(x[2]), n_fold=int(x[3]), p50_main=float(x[4]), p50_fold=float(x[5]), r50=float(x[6]), r99=float(x[11]), rec=float(x[12]),
                seg_main=float(x[13]), seg_fold=float(x[14]))


dec = (FIRST / "main" / "decompose.txt").read_text().split("== ")
oldblock = {b.split("\n", 1)[0]: b for b in dec if b.strip()}


def oldperiod(cell, per):
    x = re.search(rf"^{per}\s+rounds (\d+) searches \S+\s+p50us main (\S+) PR (\S+)\s+ratio median (\S+) \((\S+) to (\S+)\)\s+segments (\S+)/(\S+)", oldblock[cell], re.M)
    return dict(r50=float(x[4]), seg_main=float(x[7]), seg_fold=float(x[8]))


# the fold itself: one merge more than main after the long merge, and a segment of about 12,000 rows at the end of every fold run
folded, late = {}, {}
for c in ("defdel", "dbdel"):
    folded[c], late[c] = [], 0
    for p in data[c]:
        txt = (KIT / "main" / "runs" / f"{c}.r{data[c].index(p) + 1}.head.txt").read_text()
        sizes = [int(v) for v in re.search(r"^FINAL .*segmentSizes=\[(\S+)\] ", txt, re.M)[1].split(",")]
        big = [v for v in sizes if 11000 <= v <= 13000]
        assert len(big) == 1, (c, sizes)
        folded[c].append(big[0])
        if len(p["head"]["merges"]) == 1:
            late[c] += 1
assert late["defdel"] == 0


def after_first(cell):
    x = re.search(r"^- merges after the long merge, fold \(medians\): (\S+) merges, (\d+) rows; the first: (\d+) rows, (\S+) s, (\S+) s after it", summary.split(f"Periods of {cell} (", 1)[1], re.M)
    return dict(rows=int(x[3]), seconds=float(x[4]))


dd_d, dd_a, db_d, db_a = period("defdel", "during"), period("defdel", "after"), period("dbdel", "during"), period("dbdel", "after")
odd_d, odd_a = oldperiod("defdel", "during"), oldperiod("defdel", "after")
long_lo = min(m(c, "longest delay ms", 0) for c in LONG)
long_hi = max(m(c, "longest delay ms", 0) for c in LONG)
f_lo = min(m(c, "longest delay ms", 1) for c in LONG)
f_hi = max(m(c, "longest delay ms", 1) for c in LONG)
f_worst = max(rng(c, "longest delay ms", 1)[1] for c in CELLS)
all_r = {c: ratio(c, "all p50 us") for c in CELLS}
p2a, p2b = ratio("defdel", "all p50 us"), ratio("defdel", "long p50 us")
old_p2b = ratio("defdel", "long p50 us", old)

t = []
t.append("## Second measurement: the fold removes the search cost after the merge, but the rules still give opt-in")
t.append("")
t.append(f"The question is whether #217 should be on by default or sit behind a setting that is off by default (opt-in). I measured `main` (`e068d5b`) against #217 with a fold of the segments sealed beside a long merge (draft #234, `6d1e580`) under [the rules posted before the first timed run]({RULES}): 5 pairs in each of 4 cells, all 20 counted. The rules give **opt-in** again. Both failed bounds are in the compaction on sift128 (`defdel`): the median search was {pct(p2a)[1:]} slower over all searches during the writes, and {pct(p2b)[1:]} slower during the long merge, against a bound of 10%. With the fold build no add waited for room in any run. Neither #217 nor #234 is merged.")
t.append("")
t.append("| | on by default, with the fold | opt-in, setting off (same as `main`) |")
t.append("| --- | --- | --- |")
t.append(f"| Longest delay of one add, long rebuild (cell medians) | {ms(f_lo)} to {ms(f_hi)} | {ms(long_lo)} to {ms(long_hi)} |")
t.append(f"| Back-pressure waits, long rebuild (cell medians) | 0 | {min(m(c, 'back-pressure waits', 0) for c in LONG):,.0f} to {max(m(c, 'back-pressure waits', 0) for c in LONG):,.0f} |")
t.append(f"| Median search during the writes, against `main` | {pct(min(all_r.values()))} to {pct(max(all_r.values()))} by cell | unchanged |")
t.append("| Code still needed | #234 on top of #217 | a new setting in `Config` |")
t.append("")
t.append("### What the fold changed (`defdel`, against `main` of the same set of runs)")
t.append("")
t.append("| Searches | #217 as built, first measurement | with the fold, this one |")
t.append("| --- | ---: | ---: |")
t.append(f"| after the long merge: p50 | {pct(odd_a['r50'])} | {pct(dd_a['r50'])} |")
t.append(f"| after the long merge: segments, build / `main` | {odd_a['seg_fold']:.2f} / {odd_a['seg_main']:.2f} | {dd_a['seg_fold']:.2f} / {dd_a['seg_main']:.2f} |")
t.append(f"| all searches during the writes: p50 (rule P2a) | {pct(ratio('defdel', 'all p50 us', old))} | {pct(p2a)} |")
t.append(f"| searches that overlap the long merge: p50 (rule P2b) | {pct(old_p2b)} | {pct(p2b)} |")
t.append(f"| searches that overlap the long merge: p99 (rule P2b) | {pct(ratio('defdel', 'long p99 us', old))} | {pct(ratio('defdel', 'long p99 us'))} |")
t.append("")
t.append("The two columns come from separate sets of runs and two versions of `main`, so the comparison between them is information only. The split into during and after was chosen after the figures in the first measurement and declared in advance in this one.")
t.append("")
t.append(f"What is left is during the merge. There the fold build searches the segments sealed beside it ({dd_d['seg_fold']:.2f} segments on average against {dd_d['seg_main']:.2f}), and the fold cannot change that, because it runs after the merge. The figure over all searches is larger than the one for either period: the searches fall in two groups of similar size, about {dd_d['p50_main'] / 1000:.1f} ms during the merge and {dd_a['p50_main'] / 1000:.1f} ms after it on `main`, so the median over all of them sits between the groups and moves more than either (my reading, after the figures).")
t.append("")
t.append("### Rules")
t.append("")
t.append("| Rule | `cand` | `def` | `defdel` | `dbdel` |")
t.append("| --- | --- | --- | --- | --- |")
t.append("| P1, the wait (longest delay at most 0.25, waits at most 0.10 of `main`'s) | PASS | | PASS | PASS |")
for tag, label in (("all", "P2a, all searches (p50 ≤ +10%, p99 ≤ +25%, recall ≥ -0.005)"), ("long", "P2b, searches during long merges (same bounds)")):
    cells = []
    for c in ORDER:
        if tag == "long" and c == "def":
            cells.append("")
            continue
        ok = ratio(c, f"{tag} p50 us") <= 1.10 and ratio(c, f"{tag} p99 us") <= 1.25 and diff(c, f"{tag} recall") >= -0.005
        assert ok == (c != "defdel")
        cells.append("PASS" if ok else "**FAIL**")
    t.append(f"| {label} | " + " | ".join(cells) + " |")
t.append("| P3, ordinary default use | | PASS | | |")
t.append("")
vals = [h["long p50 us"] / b["long p50 us"] for b, h in fig["defdel"]]
t.append(f"P2b in `defdel` fails only just: its p50 ratio is {p2b:.4f} against a bound of 1.10 (pairs from {min(vals):.3f} to {max(vals):.3f}). In the first measurement the same figure was {old_p2b:.4f} and passed.")
t.append("")
t.append("### Delay of one add")
t.append("")
t.append("From the time an add was due to its return, `main` / fold build, medians of 5 runs.")
t.append("")
t.append("| Cell | p50 | p99 | longest | back-pressure waits | longest merge |")
t.append("| --- | ---: | ---: | ---: | ---: | ---: |")
for c in ORDER:
    t.append(f"| {name[c]} | {ms(m(c, 'delay p50 ms', 0))} / {ms(m(c, 'delay p50 ms', 1))} | {ms(m(c, 'delay p99 ms', 0))} / {ms(m(c, 'delay p99 ms', 1))} | {ms(m(c, 'longest delay ms', 0))} / {ms(m(c, 'longest delay ms', 1))} | {m(c, 'back-pressure waits', 0):,.0f} / {m(c, 'back-pressure waits', 1):,.0f} | {m(c, 'longest merge s', 0):.1f} s / {m(c, 'longest merge s', 1):.1f} s |")
t.append("")
t.append(f"In every long-rebuild run on `main` one add stayed inside `add` for 10 s, which is the bound on that wait. The longest delay of any add with the fold build, in any run, was {ms(f_worst)}, in a run of `{worst_cell}`.")
t.append("")
t.append("### Search while writing")
t.append("")
t.append("Fold build against `main`, median of the 5 paired ratios (latency) and differences (recall@10 at `ef` 100). Segments are the mean and the maximum that searches saw during long merges.")
t.append("")
t.append("| Cell | all: p50 | all: p99 | all: recall | long merge: p50 | long merge: p99 | long merge: recall | segments, `main` / fold |")
t.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |")
for c in ORDER:
    row = f"| {name[c]} | {pct(ratio(c, 'all p50 us'))} | {pct(ratio(c, 'all p99 us'))} | {diff(c, 'all recall'):+.4f} |"
    if c in LONG:
        row += f" {pct(ratio(c, 'long p50 us'))} | {pct(ratio(c, 'long p99 us'))} | {diff(c, 'long recall'):+.4f} | {m(c, 'long segments mean', 0):.1f} (max {rng(c, 'long segments max', 0)[1]:.0f}) / {m(c, 'long segments mean', 1):.1f} (max {rng(c, 'long segments max', 1)[1]:.0f}) |"
    else:
        row += " none | none | none | |"
    t.append(row)
t.append("")
t.append("| Cell, period (declared in advance, information only) | searches, `main` / fold | p50 | p99 | recall | segments, `main` / fold |")
t.append("| --- | ---: | ---: | ---: | ---: | ---: |")
for c in LONG:
    for per in ("before", "during", "between", "after"):
        try:
            q = period(c, per)
        except TypeError:
            continue
        few = f" ({q['pairs']} pairs)" if q["pairs"] < 5 else ""
        t.append(f"| `{c}`, {per}{few} | {q['n_main']:,} / {q['n_fold']:,} | {pct(q['r50'])} | {pct(q['r99'])} | {q['rec']:+.4f} | {q['seg_main']:.2f} / {q['seg_fold']:.2f} |")
t.append("")
a, b = after_first("defdel"), after_first("dbdel")
t.append("### Cost of the fold")
t.append("")
t.append(f"- One more merge after the compaction: it built {a['rows']:,} rows in {a['seconds']:.2f} s on sift128, and {b['rows']:,} rows in {b['seconds']:.2f} s on dbpedia768 (medians over the pairs in which it started during the writes). Rows built by merges during the writes, against `main`: {pct(ratio('defdel', 'rows built by merges'))} and {pct(ratio('dbdel', 'rows built by merges'))}.")
t.append(f"- A folded segment of about 12,000 rows was there at the end of every fold-build run of the two compaction cells ({min(folded['defdel'] + folded['dbdel']):,} to {max(folded['defdel'] + folded['dbdel']):,} rows). In {late['dbdel']} of the 5 `dbdel` pairs the fold started after the writes had ended. On dbpedia768 the merges needed {m('dbdel', 'drain s', 1):.1f} s after the last write to finish, against {m('dbdel', 'drain s', 0):.1f} s on `main`.")
t.append(f"- The compaction itself took longer than on `main`, as with #217 as built, because one of its 4 threads seals: {pct(ratio('defdel', 'longest merge s'))} (sift128) and {pct(ratio('dbdel', 'longest merge s'))} (dbpedia768).")
t.append("- Peak `bytesHeld` during the writes, sampled once a second, fold build against `main`: " + ", ".join(f"`{c}` {pct(ratio(c, 'peak MB held'))}" for c in ORDER) + ". The memory of a build in progress is not in that number.")
t.append("")
t.append("### Recommendation")
t.append("")
t.append("I recommend opt-in, because that is what the rules I fixed in advance give.")
t.append("")
t.append(f"My reading after the figures, partly across the two sets of runs and not part of the rules: the fold does what it was added for, so if on by default is wanted, it should be #217 with the fold and not #217 as built. The price that is left is about {(p2b - 1) * 100:.0f}% on the median search while a compaction runs on sift128, against an add that waits about {m('defdel', 'longest delay ms', 0) / 1000:.0f} s on `main`. If that trade is acceptable, on by default with the fold is the better choice.")
t.append("")
t.append("<details>")
t.append("<summary>Method and limits</summary>")
t.append("")
thr = max(float(p[s]["host"]["throttleMs"]) / 1000 / float(p[s]["host"]["wallSeconds"]) for v in data.values() for p in v for s in p)
oth = max(float(p[s]["host"]["foreignCores"]) for v in data.values() for p in v for s in p)
log = (KIT / "main" / "night.log").read_text().splitlines()
start = next(x for x in log if " start mode=full" in x)[11:16]
end = next(x for x in reversed(log) if "queue complete" in x)[11:16]
assert not list((KIT / "main" / "fail").glob("*")) and not any("FAILED" in x or "control dropped" in x for x in log)
t.append(f"Method and validity: as in the rules comment. 40 timed runs in 20 pairs on 2026-11-30 from {start} to {end} KST, no failed run, no control pair dropped. The highest package throttle during a write stream was {thr:.1%} of its time, and the most that other processes used of the measured cores was {oth:.2f} core.")
t.append("")
t.append("Limits: one laptop with turbo on. One writer and one searcher. Inserts only, apart from the one bulk delete before the writes in two cells. The candidate policy ran on sift128 only, and the 100 adds/s of #216 on dbpedia768 is not covered. The periods after the merge are short in `dbdel`, because the compaction takes most of the writes there. #217 as built was not timed in this set of runs. Not tested in a timed run: writes faster than one thread seals, a merge long enough to reach the limit on seals beside it, a fold that seals beside itself, and the `INSERT` merge mode.")
t.append("")
t.append("The harness and the run files of both measurements go into `results/216/` in a pull request of their own.")
t.append("")
t.append("</details>")
text = "\n".join(t) + "\n"
assert ", " not in text
(KIT / "REPORT.md").write_text(text)
