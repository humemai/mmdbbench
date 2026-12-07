#!/usr/bin/env bash
# REMOVE WHEN: the vectorapi-native-ab-laptop study is finished. prep.sh: (1) the native wheel matches its pinned sha256 and is unzipped once into $TREE (tree hash pinned), its own libraries match the pinned hashes;
# (2) the four images (A shipped, B P1, C P3, D H1) are copied from their source folders into $IMG/<arm> and checked: A, B, C against the sha256 pinned in env.sh, D against $IMG/IMAGES.sha256 (written by the FIRST call that
# sees all four images, never rewritten, so a rebuilt image cannot slip in); Z = a second copy of A in $IMG/Z (the A/A control). (3) The build logs prove the arm's flag: A and D show -H:-VectorAPISupport, B and C do not; B, C and D name
# GraalVM CE 25.6.0-dev, A names 25.4.4.1.1; D is a different file from A, B and C. (4) every libjvector is the pinned Highway library. Prints "images ok (ABCDZ)" or exits 1 with the reason; a missing H1 image is exit 1
# ("no image for arm D: run h1-build-image.sh"), which keeps the skip marker in place.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }
[ "$(sha "$WHEEL")" = "$WANT_SHA" ] || { echo "wheel $WHEEL does not match $WANT_SHA: stop"; exit 1; }
if [ "$(th "$TREE" 2> /dev/null)" != "$WANT_TREE" ]; then
  rm -rf "${TREE:?}"; mkdir -p "$TREE"; unzip -q "$WHEEL" -d "$TREE" || exit 1
  [ "$(th "$TREE")" = "$WANT_TREE" ] || { echo "tree does not match the pinned hash $WANT_TREE: stop"; exit 1; }
fi
S=$TREE/arcadedb/_native
[ "$(sha "$S/libarcadedb.so")" = "$SHIPPED_LIB_SHA" ] && [ "$(sha "$S/libjvector-x86_64.so")" = "$JV_SHA" ] || { echo "the wheel's libraries do not match the pinned hashes: stop"; exit 1; }
[ -s "$H/data.sha256" ] || { echo "data.sha256 missing: stop"; exit 1; }
( cd "$SIFT_DIR" && nice -n 19 sha256sum -c --quiet "$H/data.sha256" ) || { echo "SIFT data does not match data.sha256: stop"; exit 1; }
for a in A B C D; do
  src=$(arm_src "$a"); [ -s "$src/libarcadedb.so" ] && [ -s "$src/libjvector-x86_64.so" ] || { echo "no image for arm $a ($(arm_name "$a")) in $src: $( [ "$a" = D ] && echo 'run h1-build-image.sh (MEASURE-QUEUE line)' || echo 'build it first')"; exit 1; }
  [ "$(sha "$src/libjvector-x86_64.so")" = "$JV_SHA" ] || { echo "arm $a: libjvector in $src is not the pinned Highway library: stop"; exit 1; }
done
want_of() { case $1 in A) echo "$WANT_LIB_A";; B) echo "$WANT_LIB_B";; C) echo "$WANT_LIB_C";; D) sed -n 's|^\([0-9a-f]*\)  D/libarcadedb.so$|\1|p' "$IMG/IMAGES.sha256" 2> /dev/null;; esac; }
for a in A B C D; do
  w=$(want_of "$a"); [ -z "$w" ] && w=$(sha "$(arm_src "$a")/libarcadedb.so")      # D before IMAGES.sha256 exists: take the source, pinned below
  [ "$(sha "$(arm_src "$a")/libarcadedb.so")" = "$w" ] || { echo "arm $a: source image $(arm_src "$a")/libarcadedb.so does not match the pinned sha256 $w: stop"; exit 1; }
  mkdir -p "$IMG/$a"
  [ "$(sha "$IMG/$a/libarcadedb.so")" = "$w" ] || cp -f "$(arm_src "$a")/libarcadedb.so" "$IMG/$a/" || exit 1
  [ "$(sha "$IMG/$a/libjvector-x86_64.so")" = "$JV_SHA" ] || cp -f "$(arm_src "$a")/libjvector-x86_64.so" "$IMG/$a/" || exit 1
  [ "$(sha "$IMG/$a/libarcadedb.so")" = "$w" ] || { echo "arm $a: copy does not match $w: stop"; exit 1; }
done
mkdir -p "$IMG/Z"
[ "$(sha "$IMG/Z/libarcadedb.so")" = "$WANT_LIB_A" ] || cp -f "$SRC_A/libarcadedb.so" "$IMG/Z/" || exit 1
[ "$(sha "$IMG/Z/libjvector-x86_64.so")" = "$JV_SHA" ] || cp -f "$SRC_A/libjvector-x86_64.so" "$IMG/Z/" || exit 1
[ "$(sha "$IMG/Z/libarcadedb.so")" = "$WANT_LIB_A" ] || { echo "arm Z: copy does not match the shipped image: stop"; exit 1; }
# the build logs prove the flags of the arms (a log is the evidence for what the image was built with)
opt() { grep -a -m1 'Picked up NATIVE_IMAGE_OPTIONS' "$1/build.log" 2> /dev/null; }
vend() { grep -a -m1 -o 'vendor version: GraalVM CE [0-9.a-z+-]*' "$1/build.log" 2> /dev/null; }
for a in A D; do opt "$(arm_src "$a")" | grep -q -- '-H:-VectorAPISupport' || { echo "arm $a: its build.log does not show -H:-VectorAPISupport (Vector API must be OFF in the Highway images): stop"; exit 1; }; done
for a in B C; do o=$(opt "$(arm_src "$a")"); [ -n "$o" ] && ! printf '%s' "$o" | grep -q 'VectorAPISupport' || { echo "arm $a: its build.log shows no NATIVE_IMAGE_OPTIONS line or shows VectorAPISupport (Vector API must be ON): stop"; exit 1; }; done
vend "$SRC_A" | grep -q 'GraalVM CE 25.4.4.1.1' || { echo "arm A: build.log does not name GraalVM CE 25.4.4.1.1: stop"; exit 1; }
for a in B C D; do vend "$(arm_src "$a")" | grep -q 'GraalVM CE 25.6.0-dev' || { echo "arm $a: build.log does not name GraalVM CE 25.6.0-dev (master): stop"; exit 1; }; done
opt "$SRC_B" | grep -q -- '-march=compatibility' && opt "$SRC_D" | grep -q -- '-march=compatibility' && opt "$SRC_C" | grep -q -- '-march=x86-64-v3' || { echo "a build.log does not show the arm's -march (B and D compatibility, C x86-64-v3): stop"; exit 1; }
[ "$(printf '%s\n' "$(sha "$IMG/A/libarcadedb.so")" "$(sha "$IMG/B/libarcadedb.so")" "$(sha "$IMG/C/libarcadedb.so")" "$(sha "$IMG/D/libarcadedb.so")" | sort -u | wc -l)" = 4 ] || { echo "arms A, B, C, D are not four distinct images: stop"; exit 1; }
if [ ! -s "$IMG/IMAGES.sha256" ]; then ( cd "$IMG" && for a in A B C D Z; do sha256sum "$a/libarcadedb.so" "$a/libjvector-x86_64.so"; done > IMAGES.sha256.tmp && mv IMAGES.sha256.tmp IMAGES.sha256 ); fi
( cd "$IMG" && sha256sum -c --quiet IMAGES.sha256 ) || { echo "an image does not match $IMG/IMAGES.sha256: stop"; exit 1; }
for a in A B C D Z; do { echo "arm=$a ($(arm_name "$a"))"; echo "flags=$(arm_flags "$a")"; echo "provider=$(arm_prov "$a")"; echo "size_bytes=$(stat -c %s "$IMG/$a/libarcadedb.so")"; echo "sha256=$(sha "$IMG/$a/libarcadedb.so")"; echo "options=$(opt "$(arm_src "$a")")"; } > "$IMG/$a/info.txt"; done
echo "images ok (ABCDZ; A=Z same bytes by design, A B C D distinct)"
