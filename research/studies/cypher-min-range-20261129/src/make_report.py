# REMOVE WHEN: the 26.12.1 pre-release regression triage is closed.
"""Writes REPORT.md of the cypher-min-range study. Every number is read from the score files, the count files and the sweep's log."""
import json
import pathlib
import re

REPOS = pathlib.Path.home() / "repos/humemai/mmdbbench/.notes/bench/repros"
OUT = REPOS / "cypher-min-range-20261129"


def load(study, ref):
    found, label, name = {}, None, None
    for line in (OUT / f"{study}.score-{ref}.txt").read_text().splitlines():
        if m := re.match(r"#### (\S+) against", line):
            label = m[1]
        elif line.startswith("== "):
            # byte counts print as 2.738e+04: an unmatched "==" line must stop the script, or its ratio lands on the name before it
            m = re.match(r"== (\S+): \S+ median ([0-9.e+]+) \(n=\d+\), \S+ median ([0-9.e+]+)", line)
            assert m, f"unparsed score line: {line}"
            name = m[1]
            found[(label, name)] = {"a": float(m[2]), "b": float(m[3])}
        elif m := re.search(r"clean pairs (\d+)", line):
            found[(label, name)]["n"] = int(m[1])
        elif m := re.search(r"median ratio B vs A ([0-9.]+)\s+95% CI \[([0-9.]+), ([0-9.]+)\]", line):
            found[(label, name)].update(r=float(m[1]), lo=float(m[2]), hi=float(m[3]))
    return found


def cell(entry):
    few = "" if entry["n"] >= 10 else f" ({entry['n']} pairs)"
    return f"{entry['r']:.3f} [{entry['lo']:.3f}, {entry['hi']:.3f}]{few}"


rows = [("`SqlRangeSteady`, after SQL, batches 20-34 (the figure)", "steady-jdk{}", "cypher-min-range")]
rows += [(f"windows, after SQL, batches {w}", "win-after-sql-jdk{}", f"window-{w.split('-')[0].zfill(3)}") for w in ("20-34", "100-129", "270-299")]
rows += [(f"windows, query alone, batches {w}", "win-alone-jdk{}", f"window-{w.split('-')[0].zfill(3)}") for w in ("20-34", "100-129", "270-299")]
rows += [("`CypherMinSteady`, query alone, batches 100-129", "iso-jdk{}", "cypher-min-range")]

table = ["| `min(v.a) WHERE v.a > 100000`: program, window | JDK | A ms | B ms | PR ms | B/A | PR/A | base/A | PR/base |",
         "|---|---|---|---|---|---|---|---|---|"]
data = {}
for title, pattern, name in rows:
    for jdk in (21, 25):
        rel, base = load(pattern.format(jdk), "rel"), load(pattern.format(jdk), "base")
        b, pr, ba, pb = rel[("B", name)], rel[("pr", name)], rel[("base", name)], base[("pr", name)]
        data[(pattern, name, jdk)] = {"B": b, "pr": pr, "base": ba, "prbase": pb}
        table.append(f"| {title} | {jdk} | {b['a'] / 1000:.5f} | {b['b'] / 1000:.5f} | {pr['b'] / 1000:.5f} | {cell(b)} | {cell(pr)} | {cell(ba)} | {cell(pb)} |")


def span(keys, who):
    values = [data[k][who]["r"] for k in keys]
    return f"{min(values):.3f} to {max(values):.3f}"


early = [("steady-jdk{}", "cypher-min-range", j) for j in (21, 25)] + [("win-after-sql-jdk{}", "window-020", j) for j in (21, 25)]
late = [(p, "window-270", j) for p in ("win-after-sql-jdk{}", "win-alone-jdk{}") for j in (21, 25)]
every = list(data)
odd = data[("win-alone-jdk{}", "window-270", 21)]

attribution = []
for jdk in (21, 25):
    rel, parent = load(f"steady-jdk{jdk}", "rel"), load(f"steady-jdk{jdk}", "parent")
    attribution.append(f"JDK {jdk}: parent of #11880 (`0e82385d13`) against A {cell(rel[('parent', 'cypher-min-range')])}, "
                       f"#11880 merge (`cbd7860f44`) against its parent {cell(parent[('merge', 'cypher-min-range')])}")

alloc = []
for jdk in (21, 25):
    rel = load(f"iso-jdk{jdk}", "rel")
    base = load(f"iso-jdk{jdk}", "base")
    alloc.append(f"JDK {jdk}: B/A {cell(rel[('B', 'alloc-cypher-min-range')])}, PR/base {cell(base[('pr', 'alloc-cypher-min-range')])}")

counts = ["| build | plan of the min query | `PhysicalOrderRidFetcher.start` per 1,000 min queries | per 1,000 count queries (#13761 control) |",
          "|---|---|---|---|"]
for label in ("rel", "parent", "merge", "B", "base", "pr"):
    text = (OUT / "count" / f"{label}.txt").read_text()
    sha = re.search(r"buildNumber = ([0-9a-f]{10})", text)[1]
    plan = re.search(r"PLAN cypher-min-range:.*?\+ (MIN FROM INDEX [^|]*?) \|", text)[1]
    n = {q: int(re.search(rf"RESULT {q}: 1000 calls, PhysicalOrderRidFetcher::start ran (-?\d+) times", text)[1]) for q in ("cypher-min-range", "cypher-range-count")}
    shown = "never (no event)" if n["cypher-min-range"] == -1 else str(n["cypher-min-range"])
    counts.append(f"| {label} `{sha}` | `{plan}` | {shown} | {n['cypher-range-count']} |")

sweep = []
for jdk in (21, 25):
    log = (REPOS / f"regression-sweep-7b587f73bf-laptop-20261128-full/ab/minmaxsql-jdk{jdk}/ab-verdicts.log").read_text()
    block = log[log.index("RESULT Cypher min(a) WHERE"):]
    m = re.search(r"median ratio B vs A ([0-9.]+)\s+95% CI \[([0-9.]+), ([0-9.]+)\]", block)
    sweep.append(f"JDK {jdk} {m[1]} [{m[2]}, {m[3]}]")

metas = [json.loads(p.read_text()) for p in OUT.glob("*/*.meta")]
throttled = sum(1 for m in metas if m["throttle_ms"])

report = f"""# Warmed openCypher min with a range predicate: 26.11.1 against 7b587f73bf, and PR #13762

A = 26.11.1 `0f3bb2238c`. B = sweep head `7b587f73bf`. base = `185333f068`. PR = `99587e8213` (on base). Laptop, cores 6 and 7, `-Xmx2g`, one timed run at a time, round 0 discarded, up to 11 pairs. Ratios are the median paired ratio with its 95% interval (`tools/ab.py`); above 1 means slower. Fewer than 10 clean pairs is marked.

## Verdict

1. **Real as a warm-up difference, not as a lasting per-call cost.** In the early window after SQL queries in the same JVM, B/A is {span(early, 'B')} and base/A {span(early, 'base')} on JDK 21 and 25. By batches 270-299 (after SQL, and alone) base/A is {span(late, 'base')} and B/A {span(late, 'B')}. The highest of those B/A values is JDK 21 alone, {cell(odd['B'])}, where base/A is {cell(odd['base'])}.
2. **Not the cause of #13761.** The query is answered by `MIN FROM INDEX`, `PhysicalOrderRidFetcher.start` never runs for it, and the gap is already there before #11880.
3. **The PR head does not remove it.** In the early windows PR/A stays {span(early, 'pr')}; PR/base over all rows is {span(every, 'prbase')}.

Nothing here to report upstream or to add to the #13762 timing comment.

## Timings

{chr(10).join(table)}

"After SQL" means the JVM first ran an index API lookup and three SQL range queries, 35,000 calls each. A batch is 1,000 calls.

## Why it is not #13761

{chr(10).join(counts)}

Counts are JDK 25 method timing, not timings.

Gap before #11880 (`SqlRangeSteady`): {'; '.join(attribution)}.

## Other readings

- Bytes allocated per call (`CypherMinSteady`) are not higher on the newer builds. {'; '.join(alloc)}.
- The sweep's own lightly warmed figure (`MinMaxSql`, 1,000,000 vertices, 15 timed calls after 5) was B/A {', '.join(sweep)}.
- {len(metas)} timed runs have a meta file; {throttled} of them recorded thermal throttling.

## Not established

- Which commit between 26.11.1 and `0e82385d13` slows the warm-up. Not bisected (libraries for `77dc93d5b3` and `8964e4f3ce` exist in `~/build-scratch/tb-lib`).
- The mechanism. JIT warm-up that depends on what ran before is inferred from the windows; no compilation log or profile was taken.
- Whether the PR adds a small lasting cost on this path: PR/base at batches 270-299 is {span(late, 'prbase')}, PR/A {span(late, 'pr')}. From reading the code only: `IndexMinMaxStep` builds a new `NodeIndexRangeScan` per execution, and the PR's `discardDecided()` on the sequential path calls `get()` on that new operator's `ThreadLocal` (`servedInParallel.set(false)`, there since #11880, does the like). Its cost was not measured on its own.
- Anything beyond 300,000 calls, the 1,000,000-vertex size, a server, concurrency, or another host.

## Files

Raw runs: `steady-jdk*`, `iso-jdk*`, `win-*`, `count/`, with `*.score-*.txt`. Sources in `src/` (run from `~/build-scratch/cymin-scripts`): `run.sh`, `run2.sh`, `CypherMinStarts.java`, `CypherMinSteady.java`, `CypherMinWindows.java`, `make_report.py`. `SqlRangeSteady.java`, `confirm.sh`, and `score_confirm.py` are those of `../regr-confirm-7b587f73bf-20261129/`, unchanged.
"""
(OUT / "REPORT.md").write_text(report)
print(report)
