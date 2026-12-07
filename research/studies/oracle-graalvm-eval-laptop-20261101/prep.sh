#!/usr/bin/env bash
# REMOVE WHEN: the oracle-graalvm-eval-laptop study is finished. prep.sh [--tree-only]: (1) the native wheel matches its pinned sha256 and is unzipped once into $TREE (tree hash pinned); with --tree-only that is all (train.sh).
# (2) arm A = a COPY of native-opt's img/B (CE -O3 compat, sha256 pinned in env.sh REF_LIB_SHA) in $IMG/A, with info.txt and version.txt; arm Z = a byte copy of A in $IMG/Z (the A/A control: noise only).
# (3) every ACTIVE arm (env.sh active_arms: O only since 2026-11-02: P and G dropped, README 'Result 2026-11-02 09:3x') has its image from build/02-oracle-image.sh, whose version string says the expected provider and GC (env.sh arm_expect).
# Every image's sha256 equals the one pinned in $IMG/IMAGES.sha256 (written by the first call that sees all images, never rewritten afterwards). Prints "images ok (<arms>)" or exits 1.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
[ "$(sha "$WHEEL")" = "$WANT_SHA" ] || { echo "wheel $WHEEL does not match $WANT_SHA: stop"; exit 1; }
if [ "$(th "$TREE" 2> /dev/null)" != "$WANT_TREE" ]; then
  rm -rf "$TREE"; mkdir -p "$TREE"; unzip -q "$WHEEL" -d "$TREE" || exit 1
  [ "$(th "$TREE")" = "$WANT_TREE" ] || { echo "tree does not match the pinned hash $WANT_TREE: stop"; exit 1; }
fi
[ "${1:-}" = --tree-only ] && { echo "tree ok"; exit 0; }
R=$REFBASE/img/B
[ "$(sha "$R/libarcadedb.so")" = "$REF_LIB_SHA" ] && [ "$(sha "$R/libjvector-x86_64.so")" = "$REF_JV_SHA" ] || { echo "reference image $R does not match the pinned hashes: stop"; exit 1; }
for a in A Z; do
  mkdir -p "$IMG/$a"
  if [ "$(sha "$IMG/$a/libarcadedb.so")" != "$REF_LIB_SHA" ]; then cp -f "$R/libarcadedb.so" "$R/libjvector-x86_64.so" "$IMG/$a/" || exit 1; fi
  strings -n 8 "$IMG/$a/libarcadedb.so" | grep -m1 -E 'GraalVM [^(]*\([^)]*gc[^)]*\)' > "$IMG/$a/version.txt"
  bs=$(sed -n 's/^image_generation=//p' "$R/info.txt"); bs_s=$(printf '%s' "$bs" | awk '{s=0; for(i=1;i<=NF;i++){v=$i; n=substr(v,1,length(v)-1); if(v~/h$/)s+=n*3600; else if(v~/m$/)s+=n*60; else if(v~/s$/)s+=n}; print s}')
  { echo "arm=$a"; echo "provider=GraalVM CE 25.4.4.1.1"; echo "flags=-O3 -march=compatibility (copy of native-opt-ab-laptop-20261025 img/B$( [ $a = Z ] && echo ', second copy: A/A control'))"; echo "gc=serial gc"; echo "pgo=off"
    echo "image_generation=$bs"; echo "build_s=$bs_s"; echo "size_bytes=$(stat -c %s "$IMG/$a/libarcadedb.so")"; echo "sha256=$REF_LIB_SHA"; echo "opt_level=3"; echo "target_machine=compatibility"; echo "version=$(cat "$IMG/$a/version.txt")"; } > "$IMG/$a/info.txt"
done
arms=$(active_arms)
for a in $(echo "$arms" | grep -o .); do
  [ -s "$IMG/$a/libarcadedb.so" ] && [ -s "$IMG/$a/libjvector-x86_64.so" ] || { echo "arm $a: no image in $IMG/$a: run build/02-oracle-image.sh $a"; exit 1; }
  [ "$(sha "$IMG/$a/libjvector-x86_64.so")" = "$REF_JV_SHA" ] || { echo "arm $a: libjvector differs from the reference: stop"; exit 1; }
  [ "$(sed -n 's/^sha256=//p' "$IMG/$a/info.txt" 2> /dev/null)" = "$(sha "$IMG/$a/libarcadedb.so")" ] || { echo "arm $a: info.txt does not describe the image: stop"; exit 1; }
  IFS='|' read -r want_prov want_gc <<< "$(arm_expect "$a")"; v=$(arm_ver "$IMG/$a")
  printf '%s' "$v" | grep -q -F "$want_prov" && printf '%s' "$v" | grep -qi -F "$want_gc" || { echo "arm $a: version string '$v' is not '$want_prov' / '$want_gc': stop"; exit 1; }
  # 2026-11-02: P and G dropped, README 'Result 2026-11-02 09:3x': the PGO-profile check of arms P and G removed (their images never exist)
done
if [ ! -s "$IMG/IMAGES.sha256" ]; then ( cd "$IMG" && for a in $(echo "$arms" | grep -o .); do sha256sum "$a/libarcadedb.so" "$a/libjvector-x86_64.so"; done > IMAGES.sha256 ); fi
( cd "$IMG" && grep -E "^[0-9a-f]+  ($(echo "$arms" | sed 's/./&|/g; s/|$//'))/" IMAGES.sha256 | sha256sum -c --quiet ) || { echo "an image does not match $IMG/IMAGES.sha256: stop"; exit 1; }
[ "$(sha "$IMG/Z/libarcadedb.so")" = "$(sha "$IMG/A/libarcadedb.so")" ] || { echo "Z is not byte-identical to A: stop"; exit 1; }
# 2026-11-02: P and G dropped, README 'Result 2026-11-02 09:3x': the 'arm G dropped' line removed (arm G is not in ARMS_ALL)
echo "images ok ($arms)"
