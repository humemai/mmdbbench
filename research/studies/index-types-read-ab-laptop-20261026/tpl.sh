#!/usr/bin/env bash
# REMOVE WHEN: the index-types-read-ab-laptop study is finished. tpl.sh: make sure the 12 template databases (2 wheels x kinds A..F) exist under $TPL, built ONCE and untimed (build_tpl.py on the pinned wheel tree), and match their pins in $TPL/TREE-SHA256
# (sha256 of the closed directory: find | sort | sha256sum | sha256sum, written when the template is first built; a later mismatch stops the study). Prints "templates ok (12)" on success, exits 1 otherwise. Resumable: a template is complete only when its .json exists
# (the directory and the json are moved into place after a successful build). Env: CPUS (default 6,7), READ_N, TPL, DRY_HEAP_MB (dry runs only: -Xmx for either wheel).
# run_ab.sh calls this inside a night_take hold (night_lib.sh), so no other timed job runs beside a build; a build is untimed and holds no figure. Cores: the study's own (CPUS).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; CPUS=${CPUS:-6,7}
mkdir -p "$TPL"; R=$TPL/TREE-SHA256; touch "$R"
th() { ( cd "$1" && find . -type f | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }
build() { local wh=$1 kd=$2 d=$TPL/$1-$2 t0 TREE A; local JE=() WITH=()
  case $wh in
    jvm) TREE=$TREE_JVM; [ -n "${DRY_HEAP_MB:-}" ] && JE=(ARCADEDB_JVM_ARGS="-Xmx${DRY_HEAP_MB}m"); WITH=(--with "numpy==$NP" --with "JPype1==$JP");;
    native) TREE=$TREE_NATIVE; A=$NATIVE_ISOLATE_ARGS; [ -n "${DRY_HEAP_MB:-}" ] && A="-Xmx${DRY_HEAP_MB}m"; JE=(ARCADEDB_NATIVE_ISOLATE_ARGS="$A"); WITH=(--with "numpy==$NP");;
  esac
  rm -rf "$d.tmp" "$d" "$d.json" "$d.json.tmp"; t0=$(date +%s)
  env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH "${JE[@]}" PYTHONPATH="$TREE" WANT_BACKEND="$wh" READ_N="$N" \
    taskset -c "$CPUS" nice -n 5 uv run --no-project --offline --python "$PYV" "${WITH[@]}" python "$BUILD" "$wh" "$kd" "$d.tmp" "$d.json.tmp" > "$TPL/$wh-$kd.build.log" 2>&1 < /dev/null
  grep -a -q "TPL ok $wh $kd " "$TPL/$wh-$kd.build.log" || { echo "template $wh-$kd: build failed (see $TPL/$wh-$kd.build.log)"; rm -rf "$d.tmp" "$d.json.tmp"; return 1; }
  mv "$d.tmp" "$d" && mv "$d.json.tmp" "$d.json" || return 1
  echo "$(date +%T) template $wh-$kd built in $(( $(date +%s) - t0 )) s: $(grep -a -o 'TPL ok.*' "$TPL/$wh-$kd.build.log" | cut -c1-200)"; }
for wh in jvm native; do for kd in $KINDS_ALL; do
  d=$TPL/$wh-$kd
  if [ ! -d "$d" ] || [ ! -s "$d.json" ]; then build "$wh" "$kd" || exit 1; fi
  h=$(th "$d"); rec=$(grep " $wh-$kd\$" "$R" | cut -d' ' -f1)
  if [ -z "$rec" ]; then echo "$h $wh-$kd" >> "$R"; elif [ "$rec" != "$h" ]; then echo "template $wh-$kd changed ($h != pinned $rec): stop"; exit 1; fi
done; done
echo "templates ok (12)"
