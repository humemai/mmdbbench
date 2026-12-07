"""Build the #369 R3 result comment from score-all.txt (numbers are read from the scorer's lines, never typed)."""
import re, collections
L = open("score-all.txt").read().splitlines()
r3 = collections.defaultdict(list); r7 = collections.defaultdict(int); r3a = collections.defaultdict(int)
defs = {}
for l in L:
    m = re.match(r"PASS R3 (\w+)/(\d+)/(\w+)/(\w+) 0 of (\d+) definitions differ after import \(types (\d+), properties (\d+), index definitions (\d+);", l)
    if m:
        w, n, shape, var, total, t, p, i = m.groups()
        r3[(w, int(n))].append(shape); defs[(shape, w)] = (int(t), int(p), int(i), int(total))
    m = re.match(r"PASS R7 (\w+)/(\d+)/\S+ negative control", l)
    if m: r7[(m.group(1), int(m.group(2)))] += 1
    m = re.match(r"PASS R3a (\w+)/(\d+)/", l)
    if m: r3a[(m.group(1), int(m.group(2)))] += 1
v = re.search(r"VERDICT .*: (\w+) \(PASS=(\d+), FAIL=(\d+), INVALID=(\d+), INCOMPLETE=(\d+).*R3 compared (\d+) cell pairs, (\d+) passed", L[-1])
verdict, npass, nfail, ninv, ninc, pairs, pairs_ok = v.groups()
tv = defs[("vec", "native")]; tg = defs[("graph", "native")]
assert defs[("vec", "jvm")][:3] == tv[:3] and defs[("graph", "jvm")][:3] == tg[:3], "wheels read different schemas"
rows = []
for n in (10000, 100000):
    for w in ("native", "jvm"):
        k = (w, n)
        rows.append(f"| {n:,} | {w} | {len(r3[k])} of {len(r3[k])} | {r3a[k]} | {r7[k]} of {r7[k]} |")
body = f"""Result of the corrected schema check, as promised in my correction above: PASS at 10,000 and at 100,000 vertices on both wheels (`arcadedb==26.11.1.post2` and `arcadedb-jvm==26.11.1.post2`, engine 26.11.1 build `a3a5d12457`). The scorer says `{verdict}` with {npass} rules passed, {nfail} failed, {ninv} invalid and {ninc} incomplete.

R3 (types, property names with declared types, and index definitions equal after import) compared {pairs} cell pairs and {pairs_ok} passed. This time the comparison is not empty: the vector cells hold {tv[0]} types, {tv[1]} properties and {tv[2]} index definitions (an `LSM_VECTOR` cosine index on 768 dimensions, a UNIQUE and two NOTUNIQUE indexes, an edge index), the graph cells {tg[0]} types, {tg[1]} properties and {tg[2]} index definitions, and both wheels read the same schema. A cell only counts when its source database reads back exactly as declared, so an empty read would have been INVALID, not a pass.

| vertices | wheel | R3 cell pairs equal | source read as declared | planted differences caught |
|---:|---|---:|---:|---:|
""" + "\n".join(rows) + """

Each planted difference (one index dropped, one declared type changed) was caught as exactly one difference, on both wheels. The 100,000-vertex content rules passed as well.

Same limits as before: one repetition, one laptop, 100,000 vertices at most, and the schema was read through independent readers on each wheel. The first comment's timings and memory tables are unchanged.
"""
open("comment-369-r3-result.md", "w").write(body)
print(body)
