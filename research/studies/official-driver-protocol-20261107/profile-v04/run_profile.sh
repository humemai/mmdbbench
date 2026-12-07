#!/usr/bin/env bash
# REMOVE WHEN: the study (../README.md) is reported or dropped.
# run_profile.sh (UNTIMED, WRITTEN 2026-11-08, NOT RUN): the cProfile experiment of README.md here. One throwaway server container of the study's native image (own name odp-profile, own host ports =
# the study's + 100, cores 10,11), the study's data loaded the way run_ab_v2.sh loads it, then profile_driver.py for the arms of PROFILE_ARMS (default "X L") through ../uvrun.sh on cores 8,9, then
# RESULT.md. Takes NO timed lock (cores 6,7 are never touched). The container is always removed (trap). Never pkill: the one container this script started is removed by name.
# Why not server.sh: it hard-codes the name and ports of env.sh (odp-native, 2580 ...) and cannot be edited (pinned); the docker run line below is its native branch with name, ports and cores changed.
# Env: PROFILE_ARMS ("X L"; add O for arcadedb-driver 0.2.0, the anchor against ArcadeData/arcadedb-drivers#108), CLIENT_CPUS (8,9), SERVER_CPUS (10,11), PROFILE_CALLS, PROFILE_WARM.
set -euo pipefail
P=$(cd "$(dirname "$0")" && pwd); H=$(cd "$P/.." && pwd)
UNIT=native; . "$H/env.sh"                    # IMG IMG_ID ENGINE_BUILD SRV_D PLUGINS MEM PORT_* PY WHEELS LIBS UVFLAGS, the study's pins; UNIT is fixed: this job profiles the native image
NAME=odp-profile                              # env.sh set NAME=odp-native: this job's own container
C_HTTP=$((PORT_HTTP + 100)); C_PG=$((PORT_PG + 100)); C_BOLT=$((PORT_BOLT + 100)); C_GRPC=$((PORT_GRPC + 100)); C_MONGO=$((PORT_MONGO + 100)); C_REDIS=$((PORT_REDIS + 100))
CLIENT_CPUS=${CLIENT_CPUS:-8,9}; SERVER_CPUS=${SERVER_CPUS:-10,11}
PROFILE_ARMS=${PROFILE_ARMS:-"X L"}
OUT=$P/out; mkdir -p "$OUT"
port_up() { timeout 3 bash -c "exec 3<>/dev/tcp/127.0.0.1/$1" 2> /dev/null; }
say() { echo "$(date +%T) $*"; }

# ---- gates, before anything starts ----
for a in $PROFILE_ARMS; do case $a in X|L|O) ;; *) echo "unknown arm $a (X L O): stop"; exit 2;; esac; done
case " $PROFILE_ARMS " in *" X "*) ;; *) echo "PROFILE_ARMS needs X: stop"; exit 2;; esac
case " $PROFILE_ARMS " in *" L "*) ;; *) echo "PROFILE_ARMS needs L: stop"; exit 2;; esac
docker info > /dev/null 2>&1 || { echo "docker is not usable: stop"; exit 1; }
( cd "$H" && nice -n 19 sha256sum -c --quiet SHA256SUMS ) || { echo "pinned study file changed: stop"; exit 1; }
for w in "$WHL_DRV040 $SHA_DRV040" "$WHL_DRV020 $SHA_DRV020"; do set -- $w
  case "$1:$PROFILE_ARMS" in "$WHL_DRV020":*O*|"$WHL_DRV040":*) ;; *) continue;; esac
  [ "$(sha256sum < "$WHEELS/$1" | cut -d' ' -f1)" = "$2" ] || { echo "wheel $1 sha256 differs from the pin: stop"; exit 1; }; done
[ "$(docker image inspect "$IMG" --format '{{.Id}}')" = "$IMG_ID" ] || { echo "image id of $IMG changed: stop"; exit 1; }
trap 'docker rm -f -v "$NAME" > /dev/null 2>&1 || true' EXIT
trap 'exit 130' INT; trap 'exit 143' TERM
docker rm -f -v "$NAME" > /dev/null 2>&1 || true   # a leftover of this job's own earlier run, by name
for p in $C_HTTP $C_PG $C_BOLT $C_GRPC $C_MONGO $C_REDIS; do ! port_up "$p" || { echo "host port $p is already in use: stop"; exit 1; }; done
rm -f "$OUT"/X.json "$OUT"/L.json "$OUT"/O.json "$OUT"/meta.txt "$OUT"/server.txt "$OUT"/server.log "$OUT"/load.log "$OUT"/run.log "$P"/RESULT.md.new

# ---- the server: server.sh's native branch with this job's name, ports and cores ----
say "start $NAME ($IMG) on cores $SERVER_CPUS, host http port $C_HTTP"
ports=(-p 127.0.0.1:$C_HTTP:2480 -p 127.0.0.1:$C_PG:5432 -p 127.0.0.1:$C_BOLT:7687 -p 127.0.0.1:$C_GRPC:50051 -p 127.0.0.1:$C_MONGO:27017 -p 127.0.0.1:$C_REDIS:6379)
read -r -a srvd <<< "$SRV_D"
docker run -d --name "$NAME" --cpuset-cpus "$SERVER_CPUS" -m "$MEM" --memory-swap "$MEM" "${ports[@]}" \
  "$IMG" -Xmx2g "${srvd[@]}" "-Darcadedb.server.plugins=$PLUGINS" > /dev/null
docker update --cpuset-cpus "$SERVER_CPUS" "$NAME" > /dev/null
[ "$(docker inspect -f '{{.HostConfig.CpusetCpus}}' "$NAME")" = "$SERVER_CPUS" ] || { echo "server cores are not $SERVER_CPUS: stop"; exit 1; }
ready=""
for _ in $(seq 1 120); do
  docker logs "$NAME" > "$OUT/server.log" 2>&1 || true
  if grep -q "HTTP Server started" "$OUT/server.log"; then ready=1; break; fi
  sleep 1
done
[ -n "$ready" ] || { echo "HTTP Server did not start in 120 s: stop (see $OUT/server.log)"; exit 1; }
sleep 2
port_up "$C_HTTP" || { echo "HTTP port $C_HTTP is not up: stop"; exit 1; }
docker logs "$NAME" > "$OUT/server.log" 2>&1 || true
{ echo "image $IMG $IMG_ID unit $UNIT expected engine build $ENGINE_BUILD"; grep -i -E "ArcadeDB Server v|plugin|listening|started|JVM|OpenJDK|GraalVM" "$OUT/server.log" | head -40 || true; } > "$OUT/server.txt"

# ---- the study's data, loaded the way run_ab_v2.sh loads it (inputs/harness/setup_data.py through the L environment); only the port differs ----
say "load the study data (setup_data.py) on port $C_HTTP"
( cd "$H/inputs/harness" && taskset -c "$CLIENT_CPUS" "$H/uvrun.sh" L -B -c "import runpy, sys; sys.path.insert(0, '.'); import common; common.HTTP_PORT = $C_HTTP; runpy.run_path('setup_data.py', run_name='__main__')" ) > "$OUT/load.log" 2>&1 \
  || { echo "data load failed: stop"; tail -5 "$OUT/load.log"; exit 1; }
tail -3 "$OUT/load.log"

# ---- the profiles: one fresh process per arm, in the arm's environment, on the client cores ----
for a in $PROFILE_ARMS; do
  say "profile arm $a"
  ( cd "$P" && taskset -c "$CLIENT_CPUS" "$H/uvrun.sh" "$a" -B "$P/profile_driver.py" run "$a" --port "$C_HTTP" --json "$OUT/$a.json" --calls "${PROFILE_CALLS:-3000}" --warm "${PROFILE_WARM:-500}" ) 2>&1 | tee -a "$OUT/run.log"
  [ -s "$OUT/$a.json" ] || { echo "arm $a wrote no result: stop"; exit 1; }
done

# ---- meta and the report ----
{ echo "date $(date '+%F %T %Z'), host $(uname -n), kernel $(uname -r)"
  echo "cpu $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2- | sed 's/^ *//')"
  echo "client taskset $CLIENT_CPUS, server container cpuset $(docker inspect -f '{{.HostConfig.CpusetCpus}}' "$NAME"), memory cap $MEM; the timed pair 6,7 and the timed lock are not used"
  echo "container $NAME, host ports http $C_HTTP pg $C_PG bolt $C_BOLT grpc $C_GRPC mongo $C_MONGO redis $C_REDIS"
  sed -n '1p' "$OUT/server.txt"
  grep -m1 'ArcadeDB Server v' "$OUT/server.txt" || true
  echo "arms $PROFILE_ARMS, python $PY, calls ${PROFILE_CALLS:-3000} after warm-up ${PROFILE_WARM:-500}, 200 calls for the 5000-row read"
  echo "libs $LIBS"
  echo "pins checked at start: SHA256SUMS, wheel sha256, image id"; } > "$OUT/meta.txt"
rep=()
for a in $PROFILE_ARMS; do rep+=(--arm "$a=$OUT/$a.json"); done
taskset -c "$CLIENT_CPUS" "$H/uvrun.sh" L -B "$P/profile_driver.py" report "${rep[@]}" --meta "$OUT/meta.txt" --out "$P/RESULT.md.new" > "$OUT/report.out" 2>&1 \
  || { echo "report failed: stop"; tail -5 "$OUT/report.out"; exit 1; }
mv "$P/RESULT.md.new" "$P/RESULT.md"
say "done: $P/RESULT.md"
