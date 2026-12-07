#!/usr/bin/env bash
# run_all.sh [SETS...]: for each set, run the ops on both servers at once (cores 4-7, nice 10), compare, re-run the differing statements once on both
# (stateless sets only) to separate nondeterminism, compare again. Servers must be up (servers.sh up). Run through tools/quiet_build.sh. Ends with out/ALLDONE.
set -u; cd "$(dirname "$0")"; mkdir -p out log
SETS=${*:-srv ro misc ts vec proc fn mt cy sqlT sqlI sqlB}
STATELESS=" fn mt cy sqlT sqlI sqlB proc vec ts "
P="taskset -c 4-7 nice -n 10 python3 -I srvdiff.py"
ensure() { for n in native jvm; do [ "$(docker inspect -f '{{.State.Running}}' nsd-$n 2>/dev/null)" = true ] || { echo "CONTAINER nsd-$n DOWN before $1: $(docker inspect -f 'exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' nsd-$n)"; docker logs --tail 60 nsd-$n > log/crash-$1-$n.log 2>&1; docker start nsd-$n >/dev/null; sleep 8; }; done; }
rm -f out/ALLDONE
for s in $SETS; do
  ensure $s; date +%T; echo "== $s"
  $P ops $s
  $P run $s native > log/$s.native.log 2>&1 & $P run $s jvm > log/$s.jvm.log 2>&1 & wait
  $P compare $s | tee -a out/counts.jsonl
  if [[ "$STATELESS" == *" $s "* ]]; then
    python3 -I -c "import json;print('\n'.join(json.loads(l)['id'] for l in open('out/$s.diff.jsonl')))" > out/$s.ids.txt
    if [ -s out/$s.ids.txt ]; then ensure $s; $P run $s native --only out/$s.ids.txt > log/$s.native.rerun.log 2>&1 & $P run $s jvm --only out/$s.ids.txt > log/$s.jvm.rerun.log 2>&1 & wait; $P compare $s | tee -a out/counts.jsonl; fi
  fi
done
docker logs nsd-native > log/native-after.log 2>&1; docker logs nsd-jvm > log/jvm-after.log 2>&1
date +%T; echo ALLDONE > out/ALLDONE
./stage2.sh > log/stage2.log 2>&1
