#!/usr/bin/env bash
# REMOVE WHEN: see loop_job.sh. Prints the verdict counts of both parts and lists the jstacks of any hang.
D=$(cd "$(dirname "$0")" && pwd); L=$D/logs
for f in results.tsv results-pkg.tsv; do echo "== $f (jdk, commit, verdict: runs)"; [ -f $L/$f ] && awk '{print $1,$2,$4}' $L/$f | sort | uniq -c || echo "(not there yet)"; done
echo "== progress"; cat $L/progress.txt $L/progress-pkg.txt 2>/dev/null; ls $L | grep -E "hang.*jstack" || echo "no hang jstack"; ls $D/CHAIN-DONE 2>/dev/null
