#!/usr/bin/env bash
# run-10747.sh JARS_DIR OUTDIR: Verify10747 in docker (JDK 21 and 25, cores 4,5), two arms (natural, stall); stderr of each arm kept, log lines counted. Untimed.
# CHECK lines from the program, plus one CHECK per arm: zero "Error during parallel scan" lines and zero "Attempt to close channel" lines (SEVERE before the fix, FINE after).
set -u
J=$1; O=$2; H=$(cd "$(dirname "$0")" && pwd); rc=0; mkdir -p "$O"
for v in 21 25; do
  docker run --rm --cpuset-cpus 4,5 -m 3g -v "$J:/jars:ro" -v "$H:/w:ro" -v "$O:/o" -w /w eclipse-temurin:$v-jdk bash -c '
    set -u; mkdir -p /tmp/c && javac -cp "/jars/*" -d /tmp/c Verify10747.java || exit 2
    rc=0
    for arm in natural stall; do
      java -Xmx1g -cp "/jars/*:/tmp/c" Verify10747 $arm /tmp/db10747-$arm > /tmp/$arm.out 2> /tmp/$arm.err || rc=1
      sed "s/^/[$arm] /" /tmp/$arm.out
      cp /tmp/$arm.err /o/jdk'$v'-10747-$arm.stderr
      w=$(grep -c "Error during parallel scan" /tmp/$arm.err); r=$(grep -c "Error during read lock" /tmp/$arm.err); c=$(grep -c "Attempt to close channel" /tmp/$arm.err)
      s=$(grep -c "was closed on read" /tmp/$arm.err); t=$(grep -c " WARNI \| SEVER " /tmp/$arm.err)
      echo "LOGCOUNT [$arm] Error-during-parallel-scan=$w Error-during-read-lock=$r Attempt-to-close-channel=$c was-closed-on-read=$s WARNING-or-SEVERE-lines=$t"
      if [ "$w" -eq 0 ] && [ "$c" -eq 0 ]; then echo "CHECK ok   [$arm] no \"Error during parallel scan\" and no \"Attempt to close channel\" line (got $w/$c)"; else echo "CHECK FAIL [$arm] log lines present: Error during parallel scan=$w, Attempt to close channel=$c"; rc=1; fi
    done
    exit $rc' > "$O/jdk$v-10747.log" 2>&1 || rc=1
  grep -E 'CHECK (ok|FAIL)|RESULT|LOGCOUNT' "$O/jdk$v-10747.log"
done
exit $rc
