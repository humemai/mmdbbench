"""Builds the two reply bodies (#11298, #11373) from the result files, so no figure is typed by hand."""
import glob
import os
import re
import statistics

HERE = os.path.dirname(os.path.abspath(__file__))
Q = os.path.join(HERE, "q-out")
M = os.path.join(HERE, "mongo-out")
DR = os.path.join(HERE, "drift-out")

# ---------- #11298
rows, rt = {}, {}
for f in sorted(glob.glob(Q + "/jdk*-r*.txt")):
    jdk, eng, r = os.path.basename(f)[:-4].split("-")
    t = open(f).read()
    m = re.search(r"A_p50_us=([\d.]+) A_p99_us=([\d.]+) A_alloc_p50_bytes=(\d+) B_p50_us=([\d.]+) B_p99_us=([\d.]+) B_alloc_p50_bytes=(\d+)", t)
    assert m, f
    rows.setdefault((jdk, eng), {})[r] = [float(m[1]), float(m[2]), int(m[3]), float(m[4]), float(m[5]), int(m[6])]
    rt[jdk] = re.search(r"Runtime Environment (Temurin-[\w.+]+) \(build ([\w.+-]+)\)", t)
for jdk in ("jdk25", "jdk21"):
    for eng in ("before", "merge", "cur"):
        assert len(rows[(jdk, eng)]) == 6, (jdk, eng)


def med(jdk, eng, i):
    return statistics.median(v[i] for v in rows[(jdk, eng)].values())


def ratio(jdk, eng):
    xs = [rows[(jdk, eng)][r][0] / rows[(jdk, "before")][r][0] for r in rows[(jdk, "before")]]
    return statistics.median(xs), min(xs), max(xs)


# answers: last pass, 2000 lines per engine and JDK
diff_total = 0
lines = 0
for jdk in ("jdk25", "jdk21"):
    d = {e: open(f"{Q}/answers-{jdk}-{e}.txt").read().split("\n") for e in ("before", "merge", "cur")}
    for e in ("merge", "cur"):
        assert len(d["before"]) == len(d[e]) == 2001 and d["before"][-1] == "" and d[e][-1] == ""
        diff_total += sum(1 for x, y in zip(d["before"], d[e]) if x != y)
        lines += len(d["before"]) - 1
assert diff_total == 0 and lines == 4 * 2000
first = {}
for jdk in ("jdk25", "jdk21"):
    for eng in ("before", "cur"):
        t = open(f"{DR}/{jdk}-{eng}.txt").read()
        ridsum = sum(int(x) for x in re.findall(r"other RIDs (\d+)", t))
        p1 = int(re.search(r"pass 1 vs last: queries with other RIDs \d+, same RIDs but other score bits (\d+)", t)[1])
        rest = sum(int(x) for x in re.findall(r"pass (?:[2-9]|1[01]) vs last: queries with other RIDs \d+, same RIDs but other score bits (\d+)", t))
        first[(jdk, eng)] = (ridsum, p1, rest)
assert all(v[0] == 0 and v[2] == 0 for v in first.values())
p1_25 = sorted({first[("jdk25", e)][1] for e in ("before", "cur")})
assert first[("jdk21", "before")][1] == 0 and first[("jdk21", "cur")][1] == 0


def f1(x): return f"{x:,.1f}"
def i0(x): return f"{int(x):,}"


v25, v21 = rt["jdk25"][2], rt["jdk21"][2]
t25, t21 = "Temurin " + v25, "Temurin " + v21
tab = [
    "| JDK | figure | parent `992333cb60` | merge `efe93a598d` | main `7c6271896839` |",
    "| --- | --- | ---: | ---: | ---: |",
]
for jdk, name in (("jdk25", "25"), ("jdk21", "21")):
    tab.append(f"| {name} | p50 of `findNeighbors(k=10, ef=20, rerank=10)` | {f1(med(jdk,'before',0))} us | {f1(med(jdk,'merge',0))} us | {f1(med(jdk,'cur',0))} us |")
    tab.append(f"| {name} | p99 of the same call | {f1(med(jdk,'before',1))} us | {f1(med(jdk,'merge',1))} us | {f1(med(jdk,'cur',1))} us |")
    tab.append(f"| {name} | bytes allocated per call by the calling thread (p50) | {i0(med(jdk,'before',2))} | {i0(med(jdk,'merge',2))} | {i0(med(jdk,'cur',2))} |")
r25, r21 = ratio("jdk25", "merge"), ratio("jdk21", "merge")
c11298 = f"""Thank you @lvca for the quick fix, and for answering the other questions with measurements. I said on #11319 that I would run a timed A/B and I only did it now, sorry for the delay. I verified the fix.

What I checked: the merge commit of #11319, `efe93a598d`, against its parent `992333cb60`, and the current main, `7c6271896839` (26.12.1-SNAPSHOT, which contains the merge). I built each commit with Maven (tests skipped) once on {t25} and once on {t21}, and ran the repro of this issue on each build: 100,000 seeded random unit vectors of 1536 dimensions, `LSM_VECTOR` with `BINARY`, 1,000 queries, 5 warm-up passes and 5 timed passes. One database was built once, and every run queried a fresh copy of the same bytes, in its own container on two cores at nice 19 with `-Xmx5g` (the two JDKs side by side on separate core pairs). Six runs per build and JDK, in rotating order; the table shows medians of the six.

{chr(10).join(tab)}

The merge is {100 * (1 - r25[0]):.1f}% faster at p50 on JDK 25 and {100 * (1 - r21[0]):.1f}% on JDK 21 (paired per round, ratio merge over parent: median {r25[0]:.3f}, from {r25[1]:.3f} to {r25[2]:.3f} on JDK 25, and median {r21[0]:.3f}, from {r21[1]:.3f} to {r21[2]:.3f} on JDK 21), and the calling thread allocates about {100 * (1 - med('jdk25','merge',2) / med('jdk25','before',2)):.0f}% less per call, {(med('jdk25','before',2) - med('jdk25','merge',2)) / 1000:.0f} KB on JDK 25 and {(med('jdk21','before',2) - med('jdk21','merge',2)) / 1000:.0f} KB on JDK 21 (your numbers for the rerank alone: 647 KB to 9.5 KB). Main behaves like the merge on both JDKs.

The answers did not change: for all 1,000 queries I compared the 10 RIDs and the bits of the 10 scores of the last pass, for `rerank` 10 and for `rerank` 0, between the parent, the merge and main on both JDKs: 2,000 answer lines per build and JDK, {diff_total} different between the parent and either of the other two. In a separate run of 12 passes (`rerank` 10) on the parent and on main, the RIDs never changed from pass to pass; on JDK 25 only the first, cold pass differed from the later ones, in the last bit of the scores of {p1_25[0]} to {p1_25[-1]} of the 1,000 queries, on the parent as well as on main, so it is not new with the fix. JDK 21 had no difference at all.

I ran this repro (random vectors), not the DBpedia 1-bit cell against jvector, so I make no claim here about the remaining gap to jvector's BQ.
"""

# ---------- #11373
res = {}
for tag in ("before", "cur"):
    for jdk in ("jdk25", "jdk21"):
        for lab in ("pin", "latest"):
            t = open(f"{M}/11373-{tag}-{jdk}/pymongo-{lab}.txt").read()
            pv = re.search(r"^pymongo (\S+)", t, re.M)[1]
            s = re.search(r"SUMMARY pymongo=(\S+) ok=(\d+) fail=(\d+)", t)
            res[(tag, jdk, lab)] = (pv, int(s[2]), int(s[3]), t)
for (tag, jdk, lab), (pv, ok, fail, t) in res.items():
    if tag == "before":
        assert ok == 0 and fail == 4 and "reports wire version 8, but this version of PyMongo requires at least 9" in t, (tag, jdk, lab)
    else:
        assert ok == 11 and fail == 1, (tag, jdk, lab)
        assert "isMaster without credentials: OK {'minWireVersion': 0, 'maxWireVersion': 9}" in t
        assert "issue snippet, default auth: FAIL OperationFailure: Unsupported authentication mechanism 'SCRAM-SHA-1'" in t
        for step in ("insert_one", "insert_many 4", "find a>=2", "update_one $set", "read back b", "count_documents", "aggregate $group", "delete_many a>=4", "count_documents after"):
            assert f"STEP {step}: OK" in t, (tag, jdk, lab, step)
pin, latest = res[("cur", "jdk25", "pin")][0], res[("cur", "jdk25", "latest")][0]
assert all(res[("cur", j, "pin")][0] == pin and res[("cur", j, "latest")][0] == latest for j in ("jdk25", "jdk21"))
jv = {j: open(f"{M}/java-version-{j}.txt").read() for j in ("jdk25", "jdk21")}
assert "Temurin-" + v25 in jv["jdk25"].replace("(build ", "") .replace(")", "") or v25 in jv["jdk25"]
assert v21 in jv["jdk21"]
c11373 = f"""Thank you @Nqvinh7603 for the fix, and @robfrank for merging it. On #11374 I said I would run the PyMongo check on a build with this change, and I did that now. I verified the fix.

What I checked: the merge commit of #11374, `da7817c725`, against its parent `652a89f3e5`, and the current main, `7c6271896839` (26.12.1-SNAPSHOT, which contains the merge). I built the `mongodbw` module with the modules it needs (Maven, tests skipped) once on {t25} and once on {t21}. From each build I started a server with `-Darcadedb.server.plugins=MongoDB:com.arcadedb.mongo.MongoDBProtocolPlugin`, created the database `bench` over HTTP, and ran one PyMongo script with PyMongo {pin} (the version of this issue) and with {latest} (the newest today).

| build | JDK | PyMongo | result |
| --- | --- | --- | --- |
| parent `652a89f3e5` | 25 and 21 | {pin} and {latest} | every step fails with `ConfigurationError: Server at 127.0.0.1:27017 reports wire version 8, but this version of PyMongo requires at least 9 (MongoDB 4.4)`, as in this issue |
| main `7c6271896839` | 25 and 21 | {pin} and {latest} | the `isMaster` reply has `minWireVersion` 0 and `maxWireVersion` 9; with `authMechanism=PLAIN`: `ping`, `insert_one`, `insert_many` (4 documents), `find`, `update_one`, a read back of the updated field, `count_documents`, an aggregation with `$group` and `$sum`, `delete_many`, and a second `count_documents` all return what I expect (11 of 11 steps counting the `isMaster` reply, on each of the four combinations of JDK and PyMongo) |

One thing I noticed, which I take as intended: the snippet of this issue, without an authentication mechanism, now passes the handshake and stops at authentication with `Unsupported authentication mechanism 'SCRAM-SHA-1'. The ArcadeDB MongoDB plugin only supports the PLAIN (SASL) mechanism`, so a PyMongo client needs `authMechanism=PLAIN` in the connection string, as in the check on #11374.
"""

for name, body in (("c11298.md", c11298), ("c11373.md", c11373)):
    assert ", " not in body and "–" not in body, name
    assert "Co-Authored" not in body and "Generated" not in body
    open(os.path.join(HERE, name), "w").write(body)
print(c11298)
print("=" * 70)
print(c11373)
