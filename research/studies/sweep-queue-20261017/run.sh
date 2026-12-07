#!/usr/bin/env bash
# run.sh: wait for the CI jars of upstream main 8bebc13f6b, then the standing regression sweep against the 26.10.2 tag (e5040d0339), cores 10-11, no A/B.
# REMOVE WHEN: the sweep's compare is read and posted (or found clean).
set -u
RID=38934165791; SHA=8bebc13f6b; D=$HOME/build-scratch/jars-$SHA
export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh
until [ "$(gh run view $RID -R humemai/arcadedb-embedded-python --json status --jq .status)" = completed ]; do sleep 60; done
c=$(gh run view $RID -R humemai/arcadedb-embedded-python --json conclusion --jq .conclusion); echo "jars run $c"
[ "$c" = success ] || { echo JARS-FAILED; exit 1; }
gh run download $RID -R humemai/arcadedb-embedded-python -n arcadedb-lib -D $D/arcadedb-lib && echo JARS-OK
cd ~/repos/humemai/arcadedb-embedded-python/.notes/bench/repros/regression-sweep-a77e4fef37-20261015 && SKIP_AB=1 nice -n 19 taskset -c 10-11 ./rerun.sh e5040d0339 $SHA
echo SWEEP-QUEUE-DONE
