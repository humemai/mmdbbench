#!/usr/bin/env bash
# stage4.sh: redis + mongo again. The first proto run failed on both servers for client reasons (redis username 'default'; pymongo >= 4.11 needs wire version 9 and the
# ArcadeDB Mongo plugin reports 8, so pymongo is capped below 4.11 here, for that reason only). 26.10.2 pair, then the main snapshot pair. Ends with out/STAGE4DONE.
set -u; cd "$(dirname "$0")"; trap './servers.sh down' EXIT; rm -f out/STAGE4DONE
PLUG='-Darcadedb.server.plugins=Postgres:com.arcadedb.postgres.PostgresProtocolPlugin,Redis:com.arcadedb.redis.RedisProtocolPlugin,MongoDB:com.arcadedb.mongo.MongoDBProtocolPlugin,Bolt:com.arcadedb.bolt.BoltProtocolPlugin,gRPC:com.arcadedb.server.grpc.GrpcServerPlugin'
PROTO="uv run --no-project --with redis --with pymongo<4.11 python -I proto.py redis mongo"
export NSD_TAG=""; ./servers.sh up "$PLUG"; sleep 4; taskset -c 4-7 nice -n 10 $PROTO > log/proto-redis-mongo.log 2>&1; tail -4 log/proto-redis-mongo.log; ./servers.sh down
export NSD_TAG=M IMG_NATIVE=arcadedata/arcadedb:26.11.1-SNAPSHOT-native-amd64 IMG_JVM=arcadedata/arcadedb:26.11.1-SNAPSHOT
./servers.sh up "$PLUG"; sleep 4; taskset -c 4-7 nice -n 10 $PROTO > log/protoM-redis-mongo.log 2>&1; tail -4 log/protoM-redis-mongo.log; ./servers.sh down
echo STAGE4DONE > out/STAGE4DONE
