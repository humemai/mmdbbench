# REMOVE WHEN: the correction is posted. correction.md from out-<sha>.txt (CypherPlans.java's output per build), values copied by the script.
import pathlib, re
H = pathlib.Path(__file__).resolve().parent
B = [("a759246daa", "main `a759246daa`"), ("e5040d0339", "26.10.2 `e5040d0339`"), ("4fc3a75d65", "`4fc3a75d65` (#10212 merged)"), ("5fbf2c0ff8", "`5fbf2c0ff8` (#10219 merged too)")]
def plans(sha):
    t = (H / f"out-{sha}.txt").read_text(); out = []
    for q, body in re.findall(r"Q (MATCH .*?) -> \d+\n(.*?)(?=Q MATCH |\Z)", t, re.S):
        served = "CSR-accelerated via Graph Analytical View" in body or "GAV" in re.sub(r"Graph Analytical View", "", body)
        step = re.search(r"\+ ([A-Za-z]+(?: [A-Z]+)*)", body.split("Execution Plan", 1)[1]).group(1)
        out.append((q, "view" if served else "no view", step))
    return out
P = {sha: plans(sha) for sha, _ in B}
qs = [q for q, _, _ in P["5fbf2c0ff8"]]
rows = [f"| `{q}` | " + " | ".join(f"{dict((x[0], x) for x in P[s])[q][1]} (`{dict((x[0], x) for x in P[s])[q][2]}`)" for s, _ in B) + " |" for q in qs]
body = ("Correction to my two comments on this (on #10208 and on PR #10212): I wrote that the four openCypher counts of `Gav.java` were not served from the view on any build. That was wrong once #10212 is in: my probe looked for the view in the PROFILE rows, but an openCypher PROFILE returns its plan through `ResultSet.getExecutionPlan()`, so the probe could not see it. Read from the execution plan (`CypherPlans.java`, the same graph and view, JDK 25):\n\n"
        f"| query | {' | '.join(n for _, n in B)} |\n|---|" + "---|" * len(B) + "\n" + "\n".join(rows)
        + "\n\nSo #10212 already serves the two counts that take the count push-down, and with #10219 (#10213) the two 2-hop counts are served too. The SQL rows and the vertex counts in my comments stand.\n")
(H / "correction.md").write_text(body); print(body)
