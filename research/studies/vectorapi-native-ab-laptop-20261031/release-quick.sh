#!/usr/bin/env bash
# REMOVE WHEN: the vectorapi-native-ab-laptop study is finished. release-quick.sh: the release step of the QUICK variant (README "QUICK variant rule"), WITHOUT prep.sh and WITHOUT a dry run: the stopped dry run of 2026-10-31 (dry/, vec128 round 0 on all five arms) is the identity proof.
# It gates on: SHA256SUMS; $IMG/IMAGES.sha256 matches the current files; dry/arms.txt lists A B C D Z each on its own $IMG/<arm> with the pinned sha256 (A = Z, A B C D four distinct); dry/ab/vec128.<arm>.0.txt of every arm has `CHECK ok vec128`, lib_ok=True, the arm's lib_sha256 and provider class
# (A D Z Native, B C Panama). Only then it writes $IMG/READY and removes ONLY the skip markers of the two quick OUTs (never creates one; an absent marker is reported). Any failure removes $IMG/READY and keeps the markers (exit 1). Run by hand (reads files, no benchmark process): bash release-quick.sh
set -u
unset ARMS; H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1   # all five arms here, whatever ARMS the caller has
SKD=$H/../laptop-night-queue-20261022/skip; MARKS="vectorapi-native-ab-laptop-20261031@quick-p1 vectorapi-native-ab-laptop-20261031@quick-p3"
undo() { rm -f "$IMG/READY"; echo "release-quick: $1; $IMG/READY removed, skip markers kept"; exit 1; }
( cd "$H" && sha256sum -c --quiet SHA256SUMS ) || undo "pinned file changed (SHA256SUMS)"
[ -s "$IMG/IMAGES.sha256" ] && ( cd "$IMG" && sha256sum -c --quiet IMAGES.sha256 ) || undo "$IMG/IMAGES.sha256 missing or does not match the current image files"
AR=$H/dry/arms.txt; [ -s "$AR" ] || undo "no dry/arms.txt (the dry run's arms record)"
for a in $ARMS_ALL; do
  want=$(sed -n "s|^\([0-9a-f]*\)  $a/libarcadedb.so\$|\1|p" "$IMG/IMAGES.sha256"); [ -n "$want" ] || undo "arm $a is not in $IMG/IMAGES.sha256"
  [ "$(grep -c "^  $a  $IMG/$a " "$AR")" = 1 ] || undo "arm $a has not exactly one line on $IMG/$a in dry/arms.txt"
  [ "$(grep "^  $a  $IMG/$a " "$AR" | awk '{print $NF}')" = "$want" ] || undo "dry/arms.txt: arm $a sha256 is not the pinned $want"
  f=$H/dry/ab/vec128.$a.0.txt; [ -s "$f" ] || undo "no dry run file $f"
  grep -a -q '^CHECK ok vec128$' "$f" || undo "arm $a: dry vec128 round 0 has no CHECK ok vec128"
  grep -a -q "lib_ok=True lib_sha256=$want " "$f" || undo "arm $a: dry vec128 round 0 did not map its own image (lib_ok=True, lib_sha256=$want)"
  case $a in B|C) cls=PanamaVectorizationProvider;; *) cls=NativeVectorizationProvider;; esac
  grep -a -q "^INFO provider arm=$a provider=io.github.jbellis.jvector.vector.$cls " "$f" || undo "arm $a: dry vec128 round 0 did not use $cls"
  eval "sha_$a=$want"
done
[ "$(printf '%s\n' "$sha_A" "$sha_B" "$sha_C" "$sha_D" | sort -u | wc -l)" = 4 ] || undo "A, B, C, D are not four distinct images"
[ "$sha_Z" = "$sha_A" ] || undo "Z is not the same bytes as A"
touch "$IMG/READY" || undo "cannot write $IMG/READY"
for m in $MARKS; do
  if [ -e "$SKD/$m" ]; then rm -f "$SKD/$m" && echo "release-quick: skip marker $m removed" || undo "cannot remove skip/$m"; else echo "release-quick: skip marker $m is absent (nothing to remove; none created)"; fi
done
echo "release-quick: five arms verified against the dry run and IMAGES.sha256 (A=Z $sha_A, B $sha_B, C $sha_C, D $sha_D); $IMG/READY written"
