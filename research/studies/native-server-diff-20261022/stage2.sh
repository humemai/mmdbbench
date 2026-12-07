#!/usr/bin/env bash
# stage2.sh (appended to run_all.sh, so it runs in the same quiet_build slot): (1) ro2 = the read-only-door statements one by one on a reset database, 26.10.2 pair;
# (2) both servers restarted with the wire-protocol plugins, proto.py (Postgres, Redis, MongoDB, Bolt, gRPC connect); (3) the same on the newest main snapshot images
# (arcadedata/arcadedb:26.11.1-SNAPSHOT-native-amd64 vs :26.11.1-SNAPSHOT): srv, ro2, misc, proto. Ends with out/STAGE2DONE; the containers are removed on exit.
set -u; cd "$(dirname "$0")"; mkdir -p out log
trap './servers.sh down' EXIT
P="taskset -c 4-7 nice -n 10 python3 -I srvdiff.py"
PLUG='-Darcadedb.server.plugins=Postgres:com.arcadedb.postgres.PostgresProtocolPlugin,Redis:com.arcadedb.redis.RedisProtocolPlugin,MongoDB:com.arcadedb.mongo.MongoDBProtocolPlugin,Bolt:com.arcadedb.bolt.BoltProtocolPlugin,gRPC:com.arcadedb.server.grpc.GrpcServerPlugin'
PROTO="uv run --no-project --with psycopg[binary] --with redis --with pymongo --with neo4j --with grpcio python -I proto.py"
runset() { local s=$1; $P ops $s; $P run $s native > log/$s$NSD_TAG.native.log 2>&1 & $P run $s jvm > log/$s$NSD_TAG.jvm.log 2>&1 & wait; $P compare $s | tee -a out/counts.jsonl; }
rm -f out/STAGE2DONE; date +%T; echo "== vec_check 26.10.2 (db vec from run_all)"; taskset -c 4-7 nice -n 10 python3 -I vec_check.py > out/vec_check.json 2> log/vec_check.log; cat out/vec_check.json
echo "== stage2: ro2"
export NSD_TAG=""; runset ro2
./servers.sh down; ./servers.sh up "$PLUG"; cp log/native-startup.log log/native-startup-plugins.log; cp log/jvm-startup.log log/jvm-startup-plugins.log; sleep 5
echo "== proto 26.10.2"; taskset -c 4-7 nice -n 10 $PROTO > log/proto.log 2>&1; tail -8 log/proto.log
docker logs nsd-native > log/native-after-proto.log 2>&1; docker logs nsd-jvm > log/jvm-after-proto.log 2>&1
./servers.sh down
echo "== main snapshot"; export NSD_TAG=M IMG_NATIVE=arcadedata/arcadedb:26.11.1-SNAPSHOT-native-amd64 IMG_JVM=arcadedata/arcadedb:26.11.1-SNAPSHOT
./servers.sh up "$PLUG"; cp log/native-startup.log log/native-main-startup.log; cp log/jvm-startup.log log/jvm-main-startup.log; sleep 5
for s in srv ro2 misc fn mt vec; do runset $s; done
NSD_TAG= taskset -c 4-7 nice -n 10 python3 -I vec_check.py > out/vec_checkM.json 2> log/vec_checkM.log; cat out/vec_checkM.json
taskset -c 4-7 nice -n 10 $PROTO > log/protoM.log 2>&1; tail -8 log/protoM.log
./servers.sh down
date +%T; echo STAGE2DONE > out/STAGE2DONE
./stage3.sh > log/stage3.log 2>&1
