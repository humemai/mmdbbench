#!/usr/bin/env bash
# REMOVE WHEN: the bulk-update-delete-ab-laptop study is finished. build_template.sh WHEEL (jvm|native): build the template database of that wheel family ONCE (untimed, NOT a measurement; tpl_build.py: TPL_N documents, UNIQUE id, NOTUNIQUE g, six
# payload properties) into $TPL_OUT (default $TPL_ROOT/WHEEL), on cores 14,15, never 6,7, through quiet_build only. Refuses to overwrite. BUILD_HEAP_MB (native, default 4096) is the build's heap; the data do not depend on it.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; W=${1:?wheel}; D=${TPL_OUT:-$TPL_ROOT/$W}; BCPUS=${BUILD_CPUS:-14,15}
[ "$BCPUS" = 6,7 ] && { echo "build_template.sh: never on the timed cores 6,7"; exit 4; }
[ -e "$D/manifest.json" ] && { echo "template exists: $D (delete it first)"; exit 1; }
bash "$H/prep.sh" wheels || exit 1
case $W in
  jvm) TREE=$TREE_JVM; JE=(); WITH=(--with "numpy==$NP" --with "JPype1==$JP");;
  native) TREE=$TREE_NATIVE; JE=(ARCADEDB_NATIVE_ISOLATE_ARGS="-Xmx${BUILD_HEAP_MB:-4096}m"); WITH=(--with "numpy==$NP");;
  *) echo "build_template.sh: wheel must be jvm or native" >&2; exit 2;;
esac
rm -rf "$D.building"; mkdir -p "$D.building" || exit 1; s=$(date +%s)
env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH "${JE[@]}" PYTHONPATH="$TREE" WANT_BACKEND="$W" TPL_N="$TPL_N" \
  taskset -c "$BCPUS" nice -n 10 uv run --no-project --offline --python "$PYV" "${WITH[@]}" python "$H/tpl_build.py" "$D.building/db" 2>&1 < /dev/null \
  | grep -a -E "^(RESULT|CHECK|INFO |TEMPLATE)|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError" | tee "$D.building/build.log"
grep -q "^TEMPLATE ok" "$D.building/build.log" || { echo "template $W failed"; exit 1; }
rm -rf "$D"; mv "$D.building" "$D" || exit 1
echo "template $W built in $(( $(date +%s) - s )) s, $(du -sm "$D/db" | cut -f1) MB: $D"
