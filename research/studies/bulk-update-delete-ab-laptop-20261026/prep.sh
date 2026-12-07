#!/usr/bin/env bash
# REMOVE WHEN: the bulk-update-delete-ab-laptop study is finished. prep.sh [wheels]: make sure both pinned wheels are in place under $BASE/wheels (copied once from $SRC if missing, so a later clean-up cannot change an arm), match their sha256,
# are unzipped into $BASE/x/<wheel> with the pinned tree hash, and (without the argument `wheels`) that both TEMPLATE databases exist and match their pins (template-<wheel>.sha256 in this folder). In a dry run (NIGHT_DRY=1) a missing template is built
# (small TPL_N, build_template.sh) and no pin is checked. Prints "trees ok (jvm native)" and "templates ok" on success, exits 1 otherwise.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }
one() { local n=$1 f=$2 src=$3 want=$4 tree=$5 wtree=$6
  if [ "$(sha "$f")" != "$want" ]; then
    [ "$(sha "$src")" = "$want" ] || { echo "$n wheel source $src does not match $want: stop"; return 1; }
    mkdir -p "$(dirname "$f")" && cp -f "$src" "$f" || return 1
  fi
  [ "$(sha "$f")" = "$want" ] || { echo "$n wheel copy does not match its hash: stop"; return 1; }
  if [ "$(th "$tree" 2> /dev/null)" != "$wtree" ]; then
    rm -rf "$tree"; mkdir -p "$tree"; unzip -q "$f" -d "$tree" || return 1
    [ "$(th "$tree")" = "$wtree" ] || { echo "tree $n does not match the pinned hash $wtree: stop"; return 1; }
  fi; }
one jvm "$JVM_FILE" "$JVM_SRC" "$JVM_SHA" "$TREE_JVM" "$JVM_TREE_SHA" || exit 1
one native "$NATIVE_FILE" "$NATIVE_SRC" "$NATIVE_SHA" "$TREE_NATIVE" "$NATIVE_TREE_SHA" || exit 1
echo "trees ok (jvm native)"
[ "${1:-}" = wheels ] && exit 0
tpl() { local w=$1 d=$TPL_ROOT/$1 pin=$H/template-$1.sha256 got
  if [ ! -s "$d/manifest.json" ]; then
    if [ -n "${NIGHT_DRY:-}" ]; then TPL_OUT=$d bash "$H/build_template.sh" "$w" || return 1
    else echo "template $w missing ($d): build it first, through quiet_build: NEED_GB=8 JOB_MEM_GB=10 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./prebuild.sh"; return 1; fi
  fi
  grep -q "\"rows\": $TPL_N," "$d/manifest.json" || { echo "template $w has another row count than TPL_N=$TPL_N: stop"; return 1; }
  got=$(nice -n 19 bash -c "$(declare -f th); th '$d/db'")
  if [ -n "${NIGHT_DRY:-}" ]; then echo "dry template $w $got"
  else [ -s "$pin" ] && [ "$(cat "$pin")" = "$got" ] || { echo "template $w ($got) does not match its pin $pin: stop"; return 1; }; fi; }
tpl jvm || exit 1; tpl native || exit 1
echo "templates ok"
