#!/usr/bin/env bash
# run.sh (2026-11-04): verify the fix of our ArcadeData/arcadedb#11212 on its MERGE commit 614090f38f (PR 11217, squash), the rule of
# unverified_fixes.py. Same repro as ../verify-11217-20261104 (WaitCompletionThenIdle.java from ../async-pending-20261103, unchanged),
# lib set from humemai/arcadedb-embedded-python "Build ArcadeDB engine jars" run 41674290213 (exclude-ha-raft-shaded=true) in
# ~/build-scratch/verify-11212-merge/merge. The base (pre-fix) arm was measured on the merge base b34a11bc75 in ../verify-11217-20261104
# (1436 of 8000), so only the merge commit runs here: JDK 21 and 25 Temurin containers, cores 14,15, parallel 1 and 3, ROUNDS each.
# Output out-jdk21.txt, out-jdk25.txt, SUMMARY.txt. Exit nonzero on missing jars, a build line that is not 614090f38f, or incomplete output.
set -euo pipefail
D=$(cd "$(dirname "$0")" && pwd); J=$HOME/build-scratch/verify-11212-merge; R=$D/../async-pending-20261103
ROUNDS=${ROUNDS:-2000}
ls "$J/merge"/arcadedb-engine-*.jar > /dev/null || { echo "jars missing in $J/merge"; exit 2; }
for jdk in 21 25; do
  if [ $jdk = 21 ]; then img=maven:3.9-eclipse-temurin-21; else img=eclipse-temurin:25-jdk; fi
  docker run --rm --cpuset-cpus 14,15 -v "$J:/jars:ro" -v "$R:/r:ro" -e ROUNDS="$ROUNDS" "$img" bash -c '
    java -version 2>&1 | head -1
    for p in 1 3; do echo "== engine=merge parallel=$p"; java -cp "/jars/merge/*" /r/WaitCompletionThenIdle.java "$ROUNDS" 50 $p; done' > "$D/out-jdk$jdk.txt" 2>&1
  grep -q '== engine=merge parallel=3' "$D/out-jdk$jdk.txt" || { echo "incomplete output jdk$jdk"; exit 3; }
  echo ALLDONE >> "$D/out-jdk$jdk.txt"
done
python3 -I - "$D" > "$D/SUMMARY.txt" <<'PY'
import os, re, sys
D = sys.argv[1]; rows = []
for jdk in ("21", "25"):
    t = open(os.path.join(D, "out-jdk%s.txt" % jdk)).read()
    for blk in re.split(r"^== ", t, flags=re.M)[1:]:
        par = re.match(r"engine=merge parallel=(\d+)", blk).group(1)
        b = re.search(r"\(build ([0-9a-f]{10})", blk)
        if not b or b.group(1) != "614090f38f":
            sys.exit("jdk%s: build line %s, expected 614090f38f" % (jdk, b.group(1) if b else None))
        jv = re.search(r"^java (\S+)", blk, re.M).group(1)
        r0 = re.search(r"right after waitCompletion\(\): (\d+) of (\d+)", blk).groups()
        rows.append((jv, par, r0[0], r0[1]))
print("| JDK | parallel | isProcessing() true right after waitCompletion() |")
print("|---|---|---|")
for jv, par, a, n in rows:
    print("| %s | %s | %s of %s |" % (jv, par, a, n))
print()
print("TOTAL merge %d of %d" % (sum(int(r[2]) for r in rows), sum(int(r[3]) for r in rows)))
PY
cat "$D/SUMMARY.txt"
