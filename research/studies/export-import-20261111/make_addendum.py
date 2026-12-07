"""make_addendum.py BODY.md [--note URL] : the addendum comment for ArcadeData/arcadedb-python#369 (the 50,000-vertex control-only rerun, 2026-11-12), from the scorer output and the rows.

Reads score-ctl-50000.txt (the output of `score.py --reps 1 out-native-ctl-50000 out-jvm-ctl-50000`, run as queued, nothing edited), the rows.jsonl of the two OUT directories, the SHA256SUMS of the study
and the host.txt of the two runs. Every number in the comment is computed here. It refuses to write a "holds" verdict unless the scorer is clean and every control is caught as exactly 1.
With --note URL it also appends the notes section (section 10) to ADDENDUM-20261112.md (the pinned README.md is never touched).
Run from this folder: uv run --no-project --python 3.12 python -I make_addendum.py BODY.md
"""
import json
import os
import re
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
OUTS = ["out-native-ctl-50000", "out-jvm-ctl-50000"]
SIZE = 50000
score = open("score-ctl-50000.txt").read().splitlines()
verdict = [x for x in score if x.startswith("VERDICT")]
assert len(verdict) == 1 and verdict[0].split(": ", 1)[1].startswith("PASS (PASS="), verdict
m = re.search(r"PASS \(PASS=(\d+), FAIL=(\d+), INVALID=(\d+), INCOMPLETE=(\d+), INFO=(\d+)\)", verdict[0])
n_pass, n_fail, n_inv, n_inc, _n_info = map(int, m.groups())
assert (n_fail, n_inv, n_inc) == (0, 0, 0)
assert not any(x.startswith(("FAIL", "INVALID", "INCOMPLETE")) for x in score)

cnt = Counter()
prop_lines, cnt_lines = [], []
for x in score:
    kind, rule, cell, text = (x.split(" ", 3) + ["", "", ""])[:4]
    if kind != "PASS":
        continue
    lab = rule
    if rule == "R7":
        lab = "R7 prop" if "'prop'" in text else "R7 cnt"
        (prop_lines if lab == "R7 prop" else cnt_lines).append(x)
    cnt[(cell.split("/")[0], lab)] += 1
W = ("native", "jvm")
r7 = {lab: sum(cnt[(w, lab)] for w in W) for lab in ("R7 prop", "R7 cnt")}
assert r7["R7 prop"] == 12 and r7["R7 cnt"] == 12 and all(cnt[(w, lab)] == 6 for w in W for lab in ("R7 prop", "R7 cnt"))
n_controls = r7["R7 prop"] + r7["R7 cnt"]
# R7 literally: every prop line is exactly 'X.p_long: 1 of 50000 e.g. 3' and nothing else; every cnt line names a count difference of exactly 1
for x in prop_lines:
    assert re.search(r"CAUGHT: (Doc|Item)\.p_long: 1 of %d e\.g\. 3$" % SIZE, x), x
cnt_forms = set()
for x in cnt_lines:
    mm = re.search(r"CAUGHT: (Doc|Link) count: 1 of (\d+) e\.g\. \d+ vs \d+ records", x)
    assert mm, x
    cnt_forms.add("%s count: 1 of %s" % (mm.group(1), mm.group(2)))
assert len(prop_lines) == 12 and len(cnt_lines) == 12
c3 = {lab: sum(cnt[(w, lab)] for w in W) for lab in ("R1-R3", "R3", "R5", "R6", "R16")}
assert c3["R1-R3"] == c3["R3"] == c3["R5"] == c3["R6"] == 12 and c3["R16"] == 54, c3

rows = {}
for o in OUTS:
    with open(os.path.join(o, "rows.jsonl")) as fh:
        rows[o] = [json.loads(x) for x in fh if x.strip()]
allrows = [r for rs in rows.values() for r in rs]
assert all(r.get("ok") for r in allrows)
assert {r["size"] for r in allrows if r["phase"] != "probe" and r["phase"] != "expect"} == {SIZE}
assert {r["rep"] for r in allrows} == {1}
cells = {o: {(r["shape"], r["variant"]) for r in rs if r["phase"] == "gen"} for o, rs in rows.items()}
assert all(len(c) == 6 for c in cells.values())
seeds = {r["seed"] for r in allrows if "seed" in r}
assert seeds == {20261111}, seeds
ids = {(r["wheel"], r["wheel_version"], r["engine_version"], r["jdk"], r["python"]) for r in allrows if "wheel_version" in r and r["phase"] != "expect"}
assert len(ids) == 2
idd = {i[0]: i for i in ids}
wheel_v = idd["native"][1]
engine_commit = re.search(r"build ([0-9a-f]{10})", idd["native"][2]).group(1)
assert engine_commit == re.search(r"build ([0-9a-f]{10})", idd["jvm"][2]).group(1) and idd["native"][1] == idd["jvm"][1]
jdk_v = idd["jvm"][3]
heap = {r["max_heap_mib"] for r in rows["out-jvm-ctl-50000"] if r.get("max_heap_mib")}
assert len(heap) == 1
heap_g = "%dg" % (heap.pop() // 1024)
cpus = {r["cpus"] for r in allrows if "cpus" in r and r["phase"] != "probe"}
assert cpus == {4}
# the harness bytes of these runs equal the pinned ones
pinned = {}
for line in open("SHA256SUMS"):
    h, name = line.split(None, 1)
    pinned[name.strip()] = h
for o in OUTS:
    host = open(os.path.join(o, "host.txt")).read()
    for name in ("run.py", "run_all.sh", "score.py"):
        mm = re.search(r"^([0-9a-f]{64})\s+\S*/%s$" % re.escape(name), host, re.M)
        assert mm and mm.group(1) == pinned[name], (o, name)
done = {}
for name in ("eix-native-50k-ctl", "eix-jvm-50k-ctl"):
    txt = open(os.path.expanduser("~/build-scratch/measure-queue/%s.done" % name)).read().strip()
    assert txt.startswith("rc=0 "), txt
    done[name] = txt
for lg in ("logs/native-50000-ctl.out", "logs/jvm-50000-ctl.out"):
    assert "failed phases = 0" in open(lg).read().splitlines()[-1], lg


def sm(n):
    return "{:,}".format(n)


P = []
A = P.append
A("R7 holds at %s vertices (%d of %d negative controls caught as exactly 1 difference on both wheels, every R1 to R3, R5 and R6 comparison agrees at that size), and the %s-vertex verdict stays INVALID because the rule is unchanged." % (sm(SIZE), n_controls, n_controls, sm(100000)))
A("")
A("This is the control-only rerun I queued above. Method: %s vertices, one repetition, the same seed (20261111) as the %s-vertex run, all six cells (documents, vertices with 5 edges each, and the same with a 768-dimension float32 vector, each in the `mix` and the `fin` variant) on both wheels (`arcadedb==%s` and `arcadedb-jvm==%s`, engine build `%s`, JDK %s with max heap %s), the same cores 12 to 15 under `nice -n 19`, and the same harness: the hashes of `run.py`, `run_all.sh` and `score.py` recorded by these runs equal the pinned ones of the earlier runs. At %s vertices the harness keeps per-record hashes, so every difference is listed per record. I scored it as queued, `score.py --reps 1`, with no rule and no file edited. Both runs exited 0 in every phase, every row is ok, all six cells are present on each wheel, and the scorer says `PASS (PASS=%d, FAIL=%d, INVALID=%d, INCOMPLETE=%d)`." % (
    sm(SIZE), sm(100000), wheel_v, wheel_v, engine_commit, jdk_v, heap_g, sm(SIZE), n_pass, n_fail, n_inv, n_inc))
A("")
A("Rule R7 applied literally: the control that adds 1 to one `p_long` (of `p_id` 3) was caught in %d of %d cells (%d per wheel) as exactly 1 difference in that property and in no other, for example `Doc.p_long: 1 of %d e.g. 3`; the control that deletes one record was caught in %d of %d cells as exactly 1 difference in the count of that type (%s), with the properties of the deleted record differing by that one record. The other comparisons at this size: import equals source for counts, content digests, schema and indexes in %d of %d comparisons (R1 to R3), source equals generator in %d of %d (R5), the restored `BACKUP DATABASE` archive equals the source in %d of %d (R6), and the probe of single awkward values is exact in %d of %d cases (27 per wheel). No round trip failed." % (
    r7["R7 prop"], r7["R7 prop"], r7["R7 prop"] // 2, SIZE, r7["R7 cnt"], r7["R7 cnt"], " and ".join(sorted("`%s`" % f for f in cnt_forms)), c3["R1-R3"], c3["R1-R3"], c3["R5"], c3["R5"], c3["R6"], c3["R6"], c3["R16"], c3["R16"]))
A("")
A("What it does not show. It does not change the %s-vertex verdict: R7 as pre-registered applies to that run, where the changed-value control could only be seen as a digest difference with the number of records unknown, so that run stays INVALID and I do not rescore it under another rule. What this run adds is the same harness, seed and code path at a size where the controls can be counted per record, and there they are caught exactly. It is one repetition per cell, so it has no spread and I do not use its times; the three-repetition tables above stand. It is the same host and the same two wheels, and %s vertices is still not 1,000,000." % (sm(100000), sm(SIZE)))
body = "\n".join(P) + "\n"
open(sys.argv[1], "w").write(body)
print("wrote", sys.argv[1], len(body), "bytes;", verdict[0].split(": ", 1)[1])

if "--note" in sys.argv:
    url = sys.argv[sys.argv.index("--note") + 1]
    sec = ("\n## 10. 2026-11-12: control-only rerun at %s vertices (results, posted as an addendum to #369)\n\n"
           "Both queue lines finished with rc 0 (`eix-native-50k-ctl`: %s; `eix-jvm-50k-ctl`: %s; read from the `.done` markers). Scored as queued, `score.py --reps 1 out-native-ctl-50000 out-jvm-ctl-50000`, output in `score-ctl-50000.txt`, last line `%s`. "
           "Completeness: 6 cells per wheel, 1 repetition, every row ok, the probe ran again (27 cases per wheel, all exact), `sha256sum -c SHA256SUMS` green, and the hashes of `run.py`, `run_all.sh` and `score.py` in the two `host.txt` equal the pinned ones. "
           "R7 literally at %s vertices: %d of %d `prop` controls and %d of %d `cnt` controls caught as exactly 1 difference. R1 to R3, R3 schema, R5 and R6: %d of %d each. The %s-vertex verdict of section 9 is unchanged (INVALID, rules unchanged). "
           "Posted: %s (generated by `make_addendum.py`).\n") % (sm(SIZE), done["eix-native-50k-ctl"], done["eix-jvm-50k-ctl"], verdict[0].split(": ", 1)[1], sm(SIZE), r7["R7 prop"], r7["R7 prop"], r7["R7 cnt"], r7["R7 cnt"], c3["R1-R3"], c3["R1-R3"], sm(100000), url)
    P2 = "ADDENDUM-20261112.md"
    src = open(P2).read()
    assert src.endswith("\n") and "## 10. 2026-11-12" not in src
    new = src + sec
    open(P2 + ".new", "w").write(new)
    assert os.path.getsize(P2 + ".new") == len(src.encode()) + len(sec.encode())
    os.chmod(P2 + ".new", os.stat(P2).st_mode)
    os.replace(P2 + ".new", P2)
    print("appended section 10 to", P2)
