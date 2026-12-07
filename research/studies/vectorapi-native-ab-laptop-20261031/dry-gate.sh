#!/usr/bin/env bash
# REMOVE WHEN: the vectorapi-native-ab-laptop study is finished. dry-gate.sh [DIR (default dry/ab)]: exit 0 only when the dry run has all 30 run files (5 arms x 3 units x rounds 0..1), every one with `CHECK ok` and `lib_ok=True`, AND the per-arm image record holds:
# for each arm the runs name ONE lib_sha256, equal to that arm's line in $IMG/IMAGES.sha256, mapped from $IMG/<arm>/libarcadedb.so, with the arm's provider class (A D Z Native, B C Panama); A, B, C, D are four distinct sha256, Z equals A (the A/A control is the same bytes by design).
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; D=${1:-dry/ab}; cd "$H/$D" 2> /dev/null || { echo "no $D"; exit 1; }
fail() { echo "dry gate FAILED: $1"; exit 1; }
NA=$(echo $ARMS_ALL | wc -w); NEED=$((NA * 6)); n=$(ls vec*.txt 2> /dev/null | wc -l); [ "$n" -ge "$NEED" ] || fail "only $n run files (need $NEED)"
bad=$(grep -a -L '^CHECK ok' vec*.txt | wc -l); nolib=$(grep -a -L 'lib_ok=True' vec*.txt | wc -l)
[ "$bad" = 0 ] && [ "$nolib" = 0 ] || fail "$bad files without CHECK ok, $nolib without lib_ok=True"
shaA=""; for a in $ARMS_ALL; do
  fs=$(ls vec*."$a".*.txt 2> /dev/null); [ -n "$fs" ] || fail "no run files for arm $a"
  # shellcheck disable=SC2086
  shas=$(grep -a -h -o 'lib_sha256=[0-9a-f]*' $fs | sort -u); [ "$(printf '%s\n' "$shas" | wc -l)" = 1 ] || fail "arm $a runs name more than one lib_sha256 ($shas)"
  want=$(sed -n "s|^\([0-9a-f]*\)  $a/libarcadedb.so\$|\1|p" "$IMG/IMAGES.sha256"); [ -n "$want" ] && [ "$shas" = "lib_sha256=$want" ] || fail "arm $a ran $shas, pinned $want"
  # shellcheck disable=SC2086
  maps=$(grep -a -h -o 'lib_mapped=[^ ]*' $fs | sort -u); [ "$maps" = "lib_mapped=$(readlink -f "$IMG/$a/libarcadedb.so")" ] || fail "arm $a mapped $maps, not $IMG/$a/libarcadedb.so"
  case $a in B|C) cls=PanamaVectorizationProvider;; *) cls=NativeVectorizationProvider;; esac
  # shellcheck disable=SC2086
  pv=$(grep -a -h -o ' provider=[^ ]*' $fs | sort -u); case $pv in " provider=io.github.jbellis.jvector.vector.$cls") ;; *) fail "arm $a provider '$pv', want $cls";; esac
  eval "sha_$a=$want"
done
[ "$NA" = 5 ] && { [ "$(printf '%s\n' "$sha_A" "$sha_B" "$sha_C" "$sha_D" | sort -u | wc -l)" = 4 ] || fail "A, B, C, D are not four distinct images"; }   # an ARMS subset (QUICK variant) is checked only on its own arms
nz=$(for a in $ARMS_ALL; do [ "$a" = Z ] || eval "echo \$sha_$a"; done | sort -u | wc -l); [ "$NA" = 5 ] || [ "$nz" = "$(echo $ARMS_ALL | tr ' ' '\n' | grep -vc '^Z$')" ] || fail "the non-Z arms of $ARMS_ALL are not distinct images"
case " $ARMS_ALL " in *" Z "*) [ "$sha_Z" = "$sha_A" ] || fail "Z is not the same bytes as A";; esac
echo "dry gate ok: $n runs, every arm of $ARMS_ALL on its own image (A=Z $sha_A, B $sha_B, C $sha_C, D $sha_D)"
