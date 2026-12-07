#!/usr/bin/env bash
# stage3.sh (appended to stage2.sh, same slot): ro3 = nested/PROFILE/EXPLAIN write forms with matching rows, one by one on a reset database, on the 26.10.2 pair and on the main snapshot pair.
set -u; cd "$(dirname "$0")"; trap './servers.sh down' EXIT
P="taskset -c 4-7 nice -n 10 python3 -I srvdiff.py"
runset() { local s=$1; $P ops $s; $P run $s native > log/$s$NSD_TAG.native.log 2>&1 & $P run $s jvm > log/$s$NSD_TAG.jvm.log 2>&1 & wait; $P compare $s | tee -a out/counts.jsonl; }
rm -f out/STAGE3DONE; date +%T; echo "== stage3: ro3 26.10.2"
export NSD_TAG=""; ./servers.sh up; runset ro3; ./servers.sh down
echo "== stage3: ro3 main snapshot"; export NSD_TAG=M IMG_NATIVE=arcadedata/arcadedb:26.11.1-SNAPSHOT-native-amd64 IMG_JVM=arcadedata/arcadedb:26.11.1-SNAPSHOT
./servers.sh up; runset ro3; ./servers.sh down
date +%T; echo STAGE3DONE > out/STAGE3DONE
