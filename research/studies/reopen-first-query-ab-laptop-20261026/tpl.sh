#!/usr/bin/env bash
# REMOVE WHEN: the reopen-first-query-ab-laptop study is finished. tpl.sh build|verify: the template databases (untimed, a ONE-OFF outside the rounds). Written for the shared timed lane: run_ab.sh sources night_lib.sh and calls `build` inside a night_take hold
# (it pins cores ${CPUS:-6,7} like the timed runs and refuses cores 6,7 without CS_FROM_RUN_AB). build: every shape in $SHAPES that is not yet in $TPL (built as $TPL/<shape>.tmp, renamed when done: a killed build resumes per shape), then MANIFEST (scale, builder wheel,
# tree sha256 and bytes per shape, sha256 of d4.queries.json, build seconds). An existing MANIFEST is never rewritten. verify: recompute every hash and compare with MANIFEST and with $SCALE; prints "templates ok".
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; MODE=${1:-verify}; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "tpl.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
mkdir -p "$TPL"
bld() { # shape
  local s=$1 t0; [ -d "$TPL/$s" ] && return 0
  rm -rf "${TPL:?}/$s.tmp"; t0=$(date +%s)
  env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH PYTHONPATH="$TREE_NAT" SCALE="$SCALE" \
    taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" --with "numpy==$NP" python "$H/tpl_build.py" "$s" "$TPL/$s.tmp" "$TPL/$s.queries.json" > "$TPL/$s.build.log" 2>&1 < /dev/null
  grep -a -q "^BUILD ok $s\$" "$TPL/$s.build.log" || { echo "template $s: build failed (see $TPL/$s.build.log)"; tail -5 "$TPL/$s.build.log"; return 1; }
  mv "$TPL/$s.tmp" "$TPL/$s" && echo "$s $(( $(date +%s) - t0 ))" >> "$TPL/build_s.txt"; echo "$(date +%T) template $s built in $(( $(date +%s) - t0 )) s"
}
case $MODE in
  build)
    for s in $SHAPES; do bld "$s" || exit 1; done
    [ -s "$TPL/MANIFEST" ] && { echo "MANIFEST exists: not rewritten"; exit 0; }
    { echo "scale $SCALE"; echo "builder native $NAT_SHA"
      for s in $SHAPES; do echo "$s $(th "$TPL/$s") $(du -sb "$TPL/$s" | cut -f1) build_s=$(grep "^$s " "$TPL/build_s.txt" | tail -1 | cut -d' ' -f2)"; done
      echo "queries_d4 $(sha256sum "$TPL/d4.queries.json" | cut -d' ' -f1)"; echo "built $(date '+%F %T')"; } > "$TPL/MANIFEST.tmp" && mv "$TPL/MANIFEST.tmp" "$TPL/MANIFEST" && echo "MANIFEST written"
    ( cd "$TPL" && for s in $SHAPES; do echo "== $s"; ls -l --block-size=1 "$s" | awk '{print $5, $9}'; done ) > "$TPL/files.txt" 2>&1;;
  verify)
    [ -s "$TPL/MANIFEST" ] || { echo "no MANIFEST in $TPL: run tpl.sh build"; exit 1; }
    [ "$(grep '^scale ' "$TPL/MANIFEST" | cut -d' ' -f2)" = "$SCALE" ] || { echo "templates were built with scale $(grep '^scale ' "$TPL/MANIFEST") but SCALE=$SCALE: stop"; exit 1; }
    for s in $SHAPES; do [ "$(th "$TPL/$s")" = "$(grep "^$s " "$TPL/MANIFEST" | cut -d' ' -f2)" ] || { echo "template $s does not match its pinned hash: stop"; exit 1; }; done
    [ "$(sha256sum "$TPL/d4.queries.json" | cut -d' ' -f1)" = "$(grep '^queries_d4 ' "$TPL/MANIFEST" | cut -d' ' -f2)" ] || { echo "d4.queries.json changed: stop"; exit 1; }
    echo "templates ok";;
  *) echo "usage: tpl.sh build|verify"; exit 2;;
esac
