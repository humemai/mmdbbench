#!/usr/bin/env bash
# REMOVE WHEN: the study (README.md here) is reported or dropped.
# server.sh start|stop|probe [OUTDIR]  (UNIT=jvm|native, env.sh). start: one throwaway container of the unit's image (checked by image id), all five protocol plugins named, loopback ports of env.sh,
# on the idle cores; waits for HTTP ready; writes OUTDIR/server.txt (image, id, server log lines naming the plugins and the build) and OUTDIR/ports.txt (`<name> <port> up|down`, a TCP connect to each
# published port) so a unit knows which protocol arms can run on this image (README "Protocols": a plugin missing from an image is skipped WITHOUT a log line, the port probe is the witness).
# stop: removes the container. Needs docker: run it only inside a queue line / quiet_build job.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
cmd=${1:-}; O=${2:-$H}
case $cmd in
  stop) docker rm -f -v "$NAME" > /dev/null 2>&1; exit 0;;
  probe)
    : > "$O/ports.txt"
    for p in "http $PORT_HTTP" "pg $PORT_PG" "bolt $PORT_BOLT" "grpc $PORT_GRPC" "mongo $PORT_MONGO" "redis $PORT_REDIS"; do set -- $p
      if timeout 3 bash -c "exec 3<>/dev/tcp/127.0.0.1/$2" 2> /dev/null; then echo "$1 $2 up" >> "$O/ports.txt"; else echo "$1 $2 down" >> "$O/ports.txt"; fi; done
    cat "$O/ports.txt"; exit 0;;
  start) ;;
  *) echo "usage: server.sh start|stop|probe [OUTDIR]" >&2; exit 2;;
esac
[ "$(docker image inspect "$IMG" --format '{{.Id}}')" = "$IMG_ID" ] || { echo "image id of $IMG changed: stop"; exit 1; }
docker rm -f -v "$NAME" > /dev/null 2>&1
ports=(-p 127.0.0.1:$PORT_HTTP:2480 -p 127.0.0.1:$PORT_PG:5432 -p 127.0.0.1:$PORT_BOLT:7687 -p 127.0.0.1:$PORT_GRPC:50051 -p 127.0.0.1:$PORT_MONGO:27017 -p 127.0.0.1:$PORT_REDIS:6379)
read -r -a srvd <<< "$SRV_D"
if [ "$UNIT" = jvm ]; then
  docker run -d --name "$NAME" --cpuset-cpus "$IDLE_CPUS" -m "$MEM" --memory-swap "$MEM" "${ports[@]}" \
    -e ARCADEDB_OPTS_MEMORY="-Xms2g -Xmx2g" -e ARCADEDB_OPTS_GC="" \
    -e JAVA_OPTS="$SRV_D -Darcadedb.server.plugins=$PLUGINS" "$IMG" > /dev/null || exit 1
else   # the native entrypoint is the binary: -D and -Xmx are command-line arguments, no shell, no JAVA_OPTS (runner.native_server_arm)
  docker run -d --name "$NAME" --cpuset-cpus "$IDLE_CPUS" -m "$MEM" --memory-swap "$MEM" "${ports[@]}" \
    "$IMG" -Xmx2g "${srvd[@]}" "-Darcadedb.server.plugins=$PLUGINS" > /dev/null || exit 1
fi
for _ in $(seq 1 120); do docker logs "$NAME" 2>&1 | grep -q "HTTP Server started" && break; sleep 1; done
sleep 2
{ echo "image $IMG $IMG_ID unit $UNIT expected engine build $ENGINE_BUILD"
  docker logs "$NAME" 2>&1 | grep -i -E "ArcadeDB Server v|plugin|listening|started|JVM|OpenJDK|GraalVM" | head -40; } > "$O/server.txt"
"$0" probe "$O" > /dev/null
grep -q "^http .* up" "$O/ports.txt" || { echo "HTTP is not up: stop"; exit 1; }
cat "$O/ports.txt"
