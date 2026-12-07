#!/usr/bin/env bash
# REMOVE WHEN: the native-opt-ab-laptop study is finished. prep.sh: (1) the published dev1 wheel matches its pinned sha256 and is unzipped once into $TREE (tree hash pinned); (2) arm A's image = the wheel's own libarcadedb.so (+ libjvector) copied
# to $IMG/A with the pinned hashes and an info.txt (flags, size, sha256); (3) every ACTIVE arm has its image, and its sha256 equals the one pinned in $IMG/IMAGES.sha256 (written by the first call that sees all images; never rewritten
# afterwards, so a rebuilt image cannot slip in). With DRY_SHIPPED_ONLY=1 only (1) and (2) run. Prints "images ok (<active arms>)" or exits 1.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
[ "$(sha "$WHEEL_DEV1")" = "$WANT_SHA" ] || { echo "dev1 wheel $WHEEL_DEV1 does not match $WANT_SHA: stop"; exit 1; }
if [ "$(th "$TREE" 2> /dev/null)" != "$WANT_TREE" ]; then
  rm -rf "$TREE"; mkdir -p "$TREE"; unzip -q "$WHEEL_DEV1" -d "$TREE" || exit 1
  [ "$(th "$TREE")" = "$WANT_TREE" ] || { echo "tree does not match the pinned hash $WANT_TREE: stop"; exit 1; }
fi
S=$TREE/arcadedb/_native
[ "$(sha "$S/libarcadedb.so")" = "$SHIPPED_LIB_SHA" ] && [ "$(sha "$S/libjvector-x86_64.so")" = "$SHIPPED_JV_SHA" ] || { echo "the wheel's libraries do not match the pinned hashes: stop"; exit 1; }
mkdir -p "$IMG/A"
if [ "$(sha "$IMG/A/libarcadedb.so")" != "$SHIPPED_LIB_SHA" ]; then cp -f "$S/libarcadedb.so" "$S/libjvector-x86_64.so" "$IMG/A/" || exit 1; fi
{ echo "arm=A"; echo "flags=-O2 -march=compatibility (local build of the CI recipe: native-e353330c5c, wheel 26.11.1.dev0)"; echo "build_s="; echo "size_bytes=$(stat -c %s "$IMG/A/libarcadedb.so")"; echo "sha256=$SHIPPED_LIB_SHA"; echo "opt_level=2"; echo "target_machine=compatibility"; } > "$IMG/A/info.txt"
if [ -z "${DRY_SHIPPED_ONLY:-}" ]; then
  arms=$(active_arms)
  for a in $(echo "$arms" | grep -o .); do
    [ -s "$IMG/$a/libarcadedb.so" ] && [ -s "$IMG/$a/libjvector-x86_64.so" ] || { echo "arm $a: no image in $IMG/$a: run start_stage1.sh first"; exit 1; }
  done
  if [ ! -s "$IMG/IMAGES.sha256" ]; then ( cd "$IMG" && for a in $(echo "$arms" | grep -o .); do sha256sum "$a/libarcadedb.so" "$a/libjvector-x86_64.so"; done > IMAGES.sha256 ); fi
  ( cd "$IMG" && grep -E "^[0-9a-f]+  ($(echo "$arms" | sed 's/./&|/g; s/|$//'))/" IMAGES.sha256 | sha256sum -c --quiet ) || { echo "an image does not match $IMG/IMAGES.sha256: stop"; exit 1; }
  [ "$(sed -n 's/^sha256=//p' "$IMG/Z/info.txt" 2> /dev/null)" = "$SHIPPED_LIB_SHA" ] && echo "Z is byte-identical to the shipped image (a pure A/A)" || echo "Z differs from the shipped image (an A/A that also controls the build host)"
  echo "images ok ($arms)"
else echo "images ok (shipped only: dry)"; fi
