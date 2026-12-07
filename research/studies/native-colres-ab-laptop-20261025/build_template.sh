#!/usr/bin/env bash
# REMOVE WHEN: the native-colres-ab-laptop study is finished. build_template.sh: build the database template ONCE (untimed, heavy: never on the timed cores 6,7). Run it through quiet_build:
#   NEED_GB=4 JOB_MEM_GB=6 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh bash build_template.sh        (then: PIN=1 bash prep.sh prints TEMPLATE_SHA for env.sh)
# Uses the pinned image and Python tree (PIN=1 prep.sh makes them), ARCADEDB_NATIVE_COLRES does not matter for building.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
PIN=1 bash "$H/prep.sh" > /dev/null || exit 1
rm -rf "$(dirname "$TEMPLATE")"; mkdir -p "$(dirname "$TEMPLATE")" "$WORK"; cd "$WORK" || exit 1
env -u PYTHONPATH ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB="$LIB" ARCADEDB_NATIVE_ISOLATE_ARGS="$ISOLATE_ARGS" PYTHONPATH="$TREE" \
  nice -n 10 uv run --no-project --offline --python "$PYV" --with "numpy==$NP" --with "jpype1==$JP" python "$H/tmpl_build.py" "$TEMPLATE" 2>&1 < /dev/null | grep -a -E "^(built|TEMPLATE)|^Traceback|Error|Exception"
th() { ( cd "$1" && find . -type f -not -name '*.pyc' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
echo "template tree hash: $(th "$(dirname "$TEMPLATE")")   size: $(du -sm "$TEMPLATE" | cut -f1) MB"
