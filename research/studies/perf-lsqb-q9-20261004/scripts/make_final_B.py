#!/usr/bin/env python3
"""make_final_B.py: drafts/final-upstream-B.md from drafts/upstream-B-match-where-evaluated-twice.md and the re-run on
upstream main 0bb737d458 (out/rerun-0bb737d458): the output block, the kept fractions, and the JFR shares are read
from the saved outputs, never typed."""
import re
from pathlib import Path

D = Path(__file__).resolve().parent.parent
O = D / "out/rerun-0bb737d458"
src = (D / "drafts/upstream-B-match-where-evaluated-twice.md").read_text(encoding="utf-8")
title = re.search(r"^Title: (.*)$", src, re.M).group(1)
body = src.split("## Body (one line per paragraph when posted)\n\n", 1)[1]
body = body.split("\n## Notes (not for posting)", 1)[0].rstrip("\n") + "\n"


def out(name):
    return re.sub(r"^rc=.*\n?", "", (O / f"{name}.txt").read_text(encoding="utf-8"), flags=re.M)


def kept(name):
    return re.findall(r"^kept fraction ([\d.]+)", out(name), re.M)


def share(name, label):
    t = (O / f"jfr-cooccur-{name}.txt").read_text(encoding="utf-8")
    return re.search(r"^\s*([\d.]+)%\s+" + re.escape(label) + r"$", t, re.M).group(1)


def rep(old, new):
    global body
    assert body.count(old) == 1, old
    body = body.replace(old, new)


def serial(xs):
    return ", ".join(xs[:-1]) + ", and " + xs[-1]


FO = "checkRelationshipExists under FilterOperator$1.fetchMore"
FP = "checkRelationshipExists under FilterPropertiesStep.evaluateCondition"
P = "com.arcadedb.query.opencypher.ast.PatternPredicateExpression.checkRelationshipExists"
m, s = "jfr-0bb7-j25", "jfr-oct-j25"
rep("for an expensive one it doubles the query.", "for an expensive one it nearly doubles the query.")
rep("EXPLAIN shows both: `Filter [predicate=...]` at the top of the physical plan and `FILTER WHERE ...` under \"Steps After the Optimized Match\".",
    "EXPLAIN shows both: `Filter [predicate=...]` at the top of the physical plan and `FILTER WHERE ...` under \"Steps After the Optimized Match\". The links point at `e1448af2c2`; both files are identical at `0bb737d458`.")
rep("a JFR restricted to the query puts the pattern predicate under `FilterOperator$1.fetchMore` in 53.3% of the samples and under `FilterPropertiesStep.evaluateCondition` in 46.2%, on main and on a September build alike (53.2% and 46.5%).",
    f"a JFR restricted to the query finds the pattern predicate (`PatternPredicateExpression.checkRelationshipExists`) in {share(m, P)}% of the samples: {share(m, FO)}% under `FilterOperator$1.fetchMore` and {share(m, FP)}% under `FilterPropertiesStep.evaluateCondition`, never under both. A September build splits it the same way ({share(s, FO)}% and {share(s, FP)}%).")
k21, ko25, ko21 = kept("wheretwice-0bb7-j21"), kept("wheretwice-oct-j25"), kept("wheretwice-oct-j21")
rep("Output on main at merge `98a1fd8134` (the engine reports build `aad6c99673`), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`. Temurin 21.0.12 kept 0.2482, 0.2494, and 0.5007; the 26.10.1 snapshot of 2026-09-17 (`417314c18`) kept 0.2489, 0.2508, and 0.4996 (Temurin 25) and 0.2500, 0.2500, and 0.5010 (Temurin 21).",
    f"Output on upstream main at `0bb737d458` (the engine reports the same build), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`. Temurin 21.0.12 kept {serial(k21)}; the 26.10.1 snapshot of 2026-09-17 (`417314c18`) kept {serial(ko25)} (Temurin 25) and {serial(ko21)} (Temurin 21).")
old_block = re.search(r"\n```\nengine .*?```\n", body, re.S).group(0)
body = body.replace(old_block, "\n```\n" + out("wheretwice-0bb7-j25") + "```\n")
rep('Searched "evaluated twice", "filter applied twice", "FilterPropertiesStep", "OptimizedMatchStep": nothing.',
    'Searched open and closed issues, including those opened on 2026-10-04, for "evaluated twice", "filter applied twice", "double filter", "WHERE evaluated", "rand()", "FilterOperator", "FilterPropertiesStep", "OptimizedMatchStep", and "buildExecutionStepsWithOptimizer": nothing.')
(D / "drafts/final-upstream-B.md").write_text("Title: " + title + "\n\n" + body, encoding="utf-8")
print("wrote drafts/final-upstream-B.md")
