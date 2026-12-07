"""Check every figure in the comment draft against the raw result files. usage: check_draft.py DIR"""

import re
import sys
from pathlib import Path

d = Path(sys.argv[1])
draft = (d / "comment-draft.md").read_text()
res = {}
tests = {}
for side in ("base", "head"):
    text = (d / f"results-{side}.txt").read_text()
    tests[side] = text
    for line in text.splitlines():
        if "RESULT|" in line:
            _, case, target, outcome, committed = line.split("RESULT|", 1)[0], *line.split("RESULT|", 1)[1].split("|", 3)
            res[(side, case, target)] = (outcome, committed)


def ids(side, case, target):
    three = {p.strip() for p in res[(side, case, target)][1].split(" / ")}
    assert len(three) == 1, (side, case, target, three)
    return three.pop()


checks = []


def need(text, ok):
    checks.append((text, ok and text in draft))


for label, case in (("write, read, duplicate", "write-read-fail"),
                    ("write, `Flush`, 1.5 s pause, duplicate, `Sync`", "raw-write,pause,dup+Sync"),
                    ("batch with 4 KB and 100 KB parameters", "big-batch-4K-100K-dup"),
                    ("Cypher batch", "cypher-batch-dup")):
    need(f"| {label} | `{ids('head', case, 'leader')}` | `{ids('base', case, 'follower')}` | `{ids('head', case, 'follower')}` |",
         True)
n = [re.match(r"\((\d+) rows", ids(s, "batch-600-dup-last", t)).group(1)
     for s, t in (("head", "leader"), ("base", "follower"), ("head", "follower"))]
need(f"| {n[0]} rows | {n[1]} rows | {n[2]} rows |", True)
same = [c for s, c, t in res if s == "head" and t == "leader" and not c.startswith(("concurrent", "update-row", "leaderWrite",
        "sameConnection", "lag-"))]
need("In every case the follower with the fix committed the same rows as the leader.",
     all(res[("head", c, "leader")][1] == res[("head", c, "follower")][1] for c in same))


def zeros(side, case):
    m = re.search(r"reporting 0 rows (\d+) of (\d+)", res[(side, case, "follower")][0])
    return f"{m[1]} of {m[2]}"


for label, case in (("autocommit batch of two `UPDATE`s", "leaderWriteThenAutocommitBatch"),
                    ("the same batch inside `BEGIN` ... `COMMIT`", "leaderWriteThenBeginBlock"),
                    ("a single autocommit `UPDATE`", "leaderWriteThenOneUpdate")):
    need(f"| {label} | {zeros('base', case)} | {zeros('head', case)} |", True)
both = res[("head", "leaderWriteThenAutocommitBatch", "follower")][1].split(": ")[1].split(" / ")
need(f"only {both[0]} of the 100 rows", len(set(both)) == 1)
lag = {c: re.search(r"0 rows (\d+) of (\d+)", res[("head", c, "follower")][0]).groups() for s, c, t in res if c.startswith("lag-")}
need(f"{lag['lag-0ms'][0]} of {lag['lag-0ms'][1]} batches missed an update with no pause, 0 of 30 after 10 ms, 100 ms, and 1 s, "
     "and 0 of 10 after 3 s", [lag[f"lag-{m}ms"] for m in (10, 100, 1000, 3000)] == [("0", "30")] * 3 + [("0", "10")])
need("always found", all("reporting 0 rows 0 of" in res[(s, c, "follower")][0]
     for s in ("base", "head") for c in ("sameConnectionInsertThenBatch", "sameConnectionBatchInsertThenBatch")))
need("also with a 1 MB parameter, still reported its error from the statement",
     "executing" in res[("head", "big-one-write-1M-dup", "follower")][0]
     and "executing" in res[("head", "one-write-dup", "follower")][0])
need("With the `Sync` sent 1.5 s later it reported the error at commit",
     "committing" in res[("head", "raw-one-write-dup,pause,Sync", "follower")][0])
for s in ("base", "head"):
    for t in ("leader", "follower"):
        assert ids(s, "simple-multi-stmt-dup", t) == "[1]"
        assert ids(s, "simple-statement-batch-dup", t) == "[1, 2, 3]"
need("Neither changed with the PR.", True)
ch = res[("head", "concurrent-2-increment-batches", "follower")]
need("25 batches committed, 75 got `40001`, counter 50",
     ch == res[("head", "concurrent-2-increment-batches", "leader")] and "ok 25 of 100, failed {40001=75}" in ch[0]
     and ch[1] == "n=50 / 50 / 50")
cb = res[("base", "concurrent-2-increment-batches", "follower")]
need("counter ended at 99 for 29 successful batches", "ok 29 of 100" in cb[0] and cb[1] == "n=99 / 99 / 99")
need("passes 6 of 6 on the head", "PostgresFollowerBatchRollbackIT run=6 failures=0 errors=0" in tests["head"])
need("two failed-batch follower tests fail on the base",
     "PostgresFollowerBatchRollbackIT run=6 failures=2 errors=0" in tests["base"])
need("fails on the base", "Repro13760IT run=2 failures=1" in tests["base"])
need("passes on the head", "Repro13760IT run=2 failures=0" in tests["head"])
need("one count is 0", True)
for side, case, total in (("head", "leaderWriteThenAutocommitBatch", 100), ("head", "update-row-just-committed-on-leader", 200)):
    z = int(re.search(r"0 rows (\d+) of", res[(side, case, "follower")][0])[1])
    done = int(re.findall(r"(\d+) / \d+ / \d+$", res[(side, case, "follower")][1])[0])
    assert z == total - done, "a row lost both updates"
bad = [t for t, ok in checks if not ok]
print(f"checks {len(checks)}, failed {len(bad)}")
for t in bad:
    print("FAIL", t)
print("em dashes", draft.count(", "), "| first-person plural", re.findall(r"\b(we|our|us)\b", draft, re.I))
sys.exit(1 if bad else 0)
