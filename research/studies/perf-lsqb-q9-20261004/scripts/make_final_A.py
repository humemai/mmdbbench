#!/usr/bin/env python3
"""make_final_A.py: drafts/final-upstream-A.md from drafts/upstream-A-pattern-predicate-cost.md and the re-run on
upstream main 0bb737d458 (out/rerun-0bb737d458). Every number is read from a saved output and every ratio computed
here; the computed values are printed so they can be traced."""
import re
import statistics
from pathlib import Path

D = Path(__file__).resolve().parent.parent
O = D / "out/rerun-0bb737d458"
src = (D / "drafts/upstream-A-pattern-predicate-cost.md").read_text(encoding="utf-8")
body = src.split("## Body (one line per paragraph when posted)\n\n", 1)[1]
body = body.split("\n## Notes (not for posting)", 1)[0].rstrip("\n") + "\n"


def out(name):
    return re.sub(r"^rc=.*\n?", "", (O / f"{name}.txt").read_text(encoding="utf-8"), flags=re.M)


def aj(name):
    """AntiJoinRepro medians (ms) by label."""
    return {m.group(1).strip(): float(m.group(2)) for m in re.finditer(r"^(Q\d, [^\n]*?)\s+([\d.]+) ms  answer", out(name), re.M)}


def lsqb_median(name, phase, variant):
    """The median of the timed runs from LsqbQ9's SUMMARY line (4 decimals; the RESULT lines round to ms). With two
    runs SUMMARY's 'median' is the upper one and 'min' the lower, so the true median is their mean."""
    m = re.search(rf"^SUMMARY {phase} {re.escape(variant)}\s+n=(\d+) median ([\d.]+) min ([\d.]+)$", out(name), re.M)
    n, med, mn = int(m.group(1)), float(m.group(2)), float(m.group(3))
    assert n == 2, n
    return statistics.median([med, mn]), n


def share(name, label):
    t = (O / f"jfr-cooccur-{name}.txt").read_text(encoding="utf-8")
    return float(re.search(r"^\s*([\d.]+)%\s+" + re.escape(label) + r"$", t, re.M).group(1))


def rep(old, new):
    global body
    assert body.count(old) == 1, old
    body = body.replace(old, new)


N9, I9, Q6, LOOP = "Q9, p1 <> p3", "Q9, p1.id <> p3.id", "Q6, p1.id <> p3.id", "Q9, loop over the API"
a25, a21 = aj("antijoin-0bb7-j25"), aj("antijoin-0bb7-j21")
r_node = [a25[I9] / a25[N9], a21[I9] / a21[N9]]
r_loop = [a25[I9] / a25[LOOP], a21[I9] / a21[LOOP]]
print("property/node j25 %.1f j21 %.1f; property/loop j25 %.1f j21 %.1f" % (*r_node, *r_loop))
lo_n, hi_n = (round(min(r_node) / 10) * 10, round(max(r_node) / 10) * 10)
lo_l, hi_l = (round(min(r_loop) / 10) * 10, round(max(r_loop) / 10) * 10)

# the LDBC slice, no view: the property form against LSQB's text, medians of the timed runs, both JDKs
ldbc = {}
for j in ("25", "21"):
    lane, n1 = lsqb_median(f"recA-0bb7-j{j}", "nogav", "cy_lane")
    lsqb, n2 = lsqb_median(f"recA-0bb7-j{j}", "nogav", "cy_lsqb")
    ldbc[j] = lane / lsqb
    print(f"LDBC slice j{j}: property form {lane:.3f} s (n={n1}), LSQB text {lsqb:.4f} s (n={n2}), ratio {lane / lsqb:.0f}")
lo_d, hi_d = sorted(round(x, -2) for x in ldbc.values())
ldbc_txt = f"about {int(lo_d):,}x" if lo_d == hi_d else f"{int(lo_d):,}x to {int(hi_d):,}x"

# the September snapshot, two alternating passes (main, snapshot, snapshot, main), Temurin 25
o1, o2 = aj("antijoin-oct-j25"), aj("antijoin-oct-j25-b")
m1, m2 = a25, aj("antijoin-0bb7-j25-b")
sep = (o1[I9] + o2[I9]) / (m1[I9] + m2[I9])
print(f"snapshot/main property form: {o1[I9]} + {o2[I9]} over {m1[I9]} + {m2[I9]} = {sep:.2f}")

# PROFILE (second run) and JFR on the LDBC slice
prof = out("jfr-0bb7-j25")
pm = list(re.finditer(r"^PROFILE profile:cy_lane\n.*?^Execution Time: ([\d.]+) ms.*?^\+ FILTER WHERE \(NOT [^\n]*\(([\d,]+)μs, ([\d,]+) rows\)", prof, re.M | re.S))
assert len(pm) == 2, len(pm)
p_total, p_filter, p_rows = float(pm[1].group(1)) / 1000, int(pm[1].group(2).replace(",", "")) / 1e6, pm[1].group(3)
print(f"PROFILE run0: total {p_total:.1f} s, FILTER WHERE {p_filter:.1f} s over {p_rows} rows")
J = "jfr-0bb7-j25"
P = "com.arcadedb.query.opencypher.ast.PatternPredicateExpression.checkRelationshipExists"
jp, jfo, jfp = share(J, P), share(J, "checkRelationshipExists under FilterOperator$1.fetchMore"), share(J, "checkRelationshipExists under FilterPropertiesStep.evaluateCondition")
jl, jc = share(J, "com.arcadedb.database.LocalDatabase.lookupByRID"), share(J, "com.arcadedb.graph.ImmutableEdge.checkForLazyLoading")

title = (f"openCypher: a negated pattern predicate between two bound nodes costs one full edge-list walk with record loads per row, "
         f"placed above the last hop; LSQB Q9 written with a property inequality is {lo_n}x to {hi_n}x slower than with a node "
         f"inequality and {lo_l}x to {hi_l}x slower than a loop over the API")

rep("which is about 100x slower on the graph below and about 2,600x slower on a capped LDBC slice, where each person carries more edges.",
    f"which is {lo_n}x to {hi_n}x slower on the graph below and {ldbc_txt} slower on a capped LDBC slice (1,000 persons), where each person carries more edges.")
rep("Repro, embedded, synthetic graph", "Times below come from a laptop with other work running, two cores per container: read them as ratios. Repro, embedded, synthetic graph")
rep("Output, median of 3 after one untimed run, on main at merge `98a1fd8134` (the engine reports build `aad6c99673`), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`:",
    "Output, median of 3 after one untimed run, on upstream main at `0bb737d458` (the engine reports the same build), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`:")
blocks = list(re.finditer(r"\n```\nengine .*?```\n", body, re.S))
assert len(blocks) == 2
body = body.replace(blocks[1].group(0), "\n```\n" + out("antijoin-0bb7-j21") + "```\n")
body = body.replace(blocks[0].group(0), "\n```\n" + out("antijoin-0bb7-j25") + "```\n")
rep("On the 26.10.1 snapshot of 2026-09-17 (`417314c18`) the property form took 4,561.6 ms against 30.1 ms (node inequality) and 26.4 ms (loop), Temurin 25: main is about 1.6x faster on the row path since then, and the gap to the push-down is still two orders of magnitude.",
    f"On the 26.10.1 snapshot of 2026-09-17 (`417314c18`), Temurin 25, the property form took {o1[I9]:,.1f} ms and {o2[I9]:,.1f} ms in two runs, against {m1[I9]:,.1f} ms and {m2[I9]:,.1f} ms in two runs on main (in the order main, snapshot, snapshot, main): main is about {sep:.1f}x faster on the row path since then, and the gap to the push-down is still two orders of magnitude.")
rep("On that LDBC slice (1,000 persons, 1,324,639 rows survive the filter) PROFILE of the property form puts 8.2 s of 18.3 s in the post-match `FILTER WHERE` step. A JFR of the same query (10 ms samples, 64 frames, only the query) has `PatternPredicateExpression.checkRelationshipExists` in 91.5% of the samples, reached two ways: 53.3% under `FilterOperator` (the physical plan's Filter) and 46.2% under `FilterPropertiesStep.evaluateCondition` (the step added after the optimized match). Three things compound:",
    f"On that LDBC slice (1,000 persons, {p_rows} rows survive the filter) PROFILE of the property form (its second run) puts {p_filter:.1f} s of {p_total:.1f} s in the post-match `FILTER WHERE` step. A JFR of the same query (10 ms samples, 64 frames, only the query) has `PatternPredicateExpression.checkRelationshipExists` in {jp:.1f}% of the samples, reached two ways: {jfo:.1f}% under `FilterOperator` (the physical plan's Filter) and {jfp:.1f}% under `FilterPropertiesStep.evaluateCondition` (the step added after the optimized match). Three things compound:")
rep("In the JFR, `LocalDatabase.lookupByRID` is in 34% of the samples and `ImmutableEdge.checkForLazyLoading` in 24%.",
    f"In the JFR, `LocalDatabase.lookupByRID` is in {jl:.0f}% of the samples and `ImmutableEdge.checkForLazyLoading` in {jc:.0f}%.")
rep("#6010 (closed) is a view dropping `a <> c`, a correctness bug. Searched \"anti-join\", \"pattern predicate\", \"predicate pushdown\", \"WHERE NOT\", \"count push-down\": nothing on these three costs.",
    "#8417 (closed) made a type-filtered walk reject other edge types by the bucket number stored in the segment, and #8868 (open) proposes a per-type adjacency layout so the walk is not linear in the total degree; neither removes the record load of each KNOWS edge the walk visits. #6010 (closed) is a view dropping `a <> c`, a correctness bug. Searched open and closed issues, including those opened on 2026-10-04, for \"anti-join\", \"COUNT ANTI-JOIN\", \"pattern predicate\", \"PatternPredicateExpression\", \"checkRelationshipExists\", \"predicate pushdown\", \"applyFilterPushdown\", \"filters at the top level\", \"WHERE NOT\", \"count push-down\", \"inequality\", and \"isConnectedTo\": nothing on these three costs.")
rep("instead of once per `(p1, p2, p3)` path, 24 times as often here.", "instead of once per `(p1, p2, p3)` path, 24 times as often in the repro's graph, where each person has 24 interests.")
rep("\n## Asked\n", "\nThe links point at `e1448af2c2`; `CypherOptimizer.java`, `PatternPredicateExpression.java`, and `CypherExecutionPlan.java` are identical there and at `0bb737d458`.\n\n## Asked\n")
(D / "drafts/final-upstream-A.md").write_text("Title: " + title + "\n\n" + body, encoding="utf-8")
print("wrote drafts/final-upstream-A.md")
