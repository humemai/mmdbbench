import csv, sys
rows = {}
for f in ("r21.tsv", "r25.tsv"):
    for r in csv.DictReader(open(f), delimiter="\t"):
        rows[(r["jdk"].split(".")[0], r["jvector"], r["seed"], r["cleanupArg"], r["label"])] = r
B, H, S = "c87c4a84", "cc08c2b4", ("1", "2", "3")
a = lambda c, k: "/".join(f"{int(rows[('25', c, s, 'true', 'CLEANUP')][k]):,}" for s in S)
ar = lambda c: "/".join(f"{float(rows[('25', c, s, 'true', 'CLEANUP')]['recallLowest']):.3f}" for s in S)
p = "/".join(f"{int(rows[('25', H, s, 'false', 'CHECKPOINT')]['lostWorst']):,}" for s in S)
assert all(rows[(j, H, s, 'true', 'CLEANUP')]['allUnreachMost'] == '0' for j in ('21', '25') for s in S)
print(f"- {sys.argv[1]} KST datastax/jvector#863 (TSOR by tlwillke, \"Reconnect nodes left unreachable by cleanup()\", fixes #804, supersedes #805): "
      "tested with our churn program (tiervec research/250-jvector-lost-rows/JvLostRows.java, same as e14f7327) on the PR head "
      "cc08c2b41fcb4a2064f0a867a902ebb4b3d46341 against its merge base c87c4a84debbce0a9dd056e830f582d68ae39ad0, seeds 1 to 3, with and without "
      "cleanup() at each of 16 checkpoints, Temurin 21.0.13.1 and 25.0.5.1 (JVector built from source on 25, jvector-base + jvector-twenty, Panama), "
      "tiervec runs 46530534587 (JDK 25, main's jvector_refs dispatch) and 46530651088 (JDK 21, temporary branch jv863-jdk21, deleted after), "
      "about 1.7 job-hours, sub-agent. After cleanup() on the head: 0 unreachable nodes in every layer at every checkpoint on both JDKs; worst lost "
      f"rows {a(B, 'lostWorst')} -> {a(H, 'lostWorst')}, lowest mean recall@10 {ar(B)} -> {ar(H)}, lost summed {a(B, 'lostSum')} -> "
      f"{a(H, 'lostSum')} (JDK 25; JDK 21 same worst figures, sums within 4). Without cleanup(): NOT covered (repair only in cleanup(), "
      f"GraphIndexBuilder L942 at the head; removeDeletedNodes does not call it), worst lost {p} on both commits and JDKs. cleanup() not timed (harness "
      "does not). No tiervec PR (no run files added). COMMENTED once: https://github.com/datastax/jvector/pull/863#issuecomment-7294711720")
