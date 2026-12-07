#!/usr/bin/env bash
# REMOVE WHEN: the vecparam-107-ab-laptop study is finished. build_dbs.sh: build ONCE, untimed, the four databases $DBDIR/<kind><dim> (jvm|native x 1536|256) with the BASE wheel of each kind (build_db.py), then write data.sha256 and db.pins (signature of each
# database: file names and sizes) and pin_sums.sh. Run through quiet_build on cores 14,15:  NEED_GB=8 JOB_MEM_GB=9 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./build_dbs.sh   (heap 5 GiB for the build, equal for both kinds). Idempotent: a database in db.pins that still matches is left alone.
set -eu
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; mkdir -p "$DBDIR" "$WORK"
if [ ! -s "$H/data.sha256" ]; then ( cd "$VP_DATA" && for d in $DIMS; do sha256sum dbpedia-openai3-$d-100000/base.npy dbpedia-openai3-$d-100000/q.npy; done ) > "$H/data.sha256"; fi
( cd "$VP_DATA" && sha256sum -c --quiet "$H/data.sha256" )
dbsig() { ( cd "$1" && find . -type f -printf '%P %s\n' | sort | sha256sum | cut -d' ' -f1 ); }
touch "$H/db.pins"
for kind in jvm native; do for d in $DIMS; do
  U=$kind$d; P=$DBDIR/$U; want=$(grep "^$U " "$H/db.pins" | cut -d' ' -f2 || true)
  if [ -d "$P" ] && [ -n "$want" ] && [ "$(dbsig "$P")" = "$want" ]; then echo "$U already built and pinned"; continue; fi
  rm -rf "$DBDIR/.tmp-$U"
  case $kind in jvm) HE=(ARCADEDB_JVM_ARGS=-Xmx${BUILD_HEAP:-5g});; native) HE=(ARCADEDB_NATIVE_ISOLATE_ARGS=-Xmx${BUILD_HEAP:-5g});; esac
  env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_ISOLATE_ARGS "${HE[@]}" UV_PROJECT_ENVIRONMENT="$VENV/$kind-base" VP_DATA="$VP_DATA" \
    taskset -c "${CPUS:-14,15}" nice -n 10 uv run --frozen --offline --project "$PROJ/$kind-base" python -I "$H/build_db.py" "$kind" "$d" "$DBDIR/.tmp-$U" < /dev/null > "$WORK/build-$U.full" 2>&1 || true; tail -n 12 "$WORK/build-$U.full" | cut -c1-300; grep -a -o -E "BUILD ok .*" "$WORK/build-$U.full" > "$WORK/build-$U.log" || true
  grep -q "BUILD ok $kind $d" "$WORK/build-$U.log" || { echo "build of $U failed (see above)"; exit 1; }
  rm -rf "$P"; mv "$DBDIR/.tmp-$U" "$P"; grep -v "^$U " "$H/db.pins" > "$H/db.pins.new" || true; echo "$U $(dbsig "$P")" >> "$H/db.pins.new"; mv "$H/db.pins.new" "$H/db.pins"
done; done
bash "$H/pin_sums.sh" || true; echo "build_dbs.sh done: $(cat "$H/db.pins" | cut -c1-40 | tr '\n' ';')"
