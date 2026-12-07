#!/usr/bin/env bash
# REMOVE WHEN: the jvm-gc-ab-laptop study is finished. build_template.sh: build the read-phase template database ONCE (untimed, NOT a measurement), on cores 14,15, through quiet_build:
#   NEED_GB=8 JOB_MEM_GB=12 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./build_template.sh        (prints "PIN WANT_DB <hash>": put it into env.sh)
# Same wheel, the JVM default collector (G1), no collector flag. Shapes: TPL_ND (1,000,000 documents), TPL_NVEC (100,000 x 128-d), TPL_NV / TPL_NE (200,000 / 500,000). TPL_OUT or TPL = the output directory (refuses to overwrite).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; CPUS=${CPUS:-14,15}
[ "$CPUS" = 6,7 ] && { echo "build_template.sh: never on the timed cores 6,7"; exit 4; }
OUTD=${TPL_OUT:-$TPL}; [ -e "$OUTD/manifest.json" ] && { echo "template exists: $OUTD (delete it first)"; exit 1; }
bash "$H/prep.sh" wheel || exit 1; mkdir -p "$OUTD"
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }
s=$(date +%s)
env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u PYTHONPATH PYTHONPATH="$TREE" taskset -c "$CPUS" nice -n 10 uv run --no-project --offline --python "$PYV" --with "numpy==$NP" --with "JPype1==$JP" python "$PROG" build "$OUTD" 2>&1 < /dev/null \
  | grep -a -E "^(RESULT|CHECK|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError|VM warning"
echo "built in $(( $(date +%s) - s )) s; size $(du -sh "$OUTD" | cut -f1)"
[ -s "$OUTD/manifest.json" ] || { echo "no manifest: the build failed"; exit 1; }
echo "PIN WANT_DB $(th "$OUTD")"
