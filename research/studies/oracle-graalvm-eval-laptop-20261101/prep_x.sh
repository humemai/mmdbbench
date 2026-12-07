#!/usr/bin/env bash
# REMOVE WHEN: the oracle-graalvm-eval-laptop study is finished. prep_x.sh: the image check of the follow-up lines OUT=vec and OUT=wb. (1) prep.sh (wheel tree, A, Z, O pinned in $IMG/IMAGES.sha256, exactly as for OUT=ab).
# (2) arm C = a COPY of native-opt's img/A (CE -O2 compat, the shipped image; sha256 and size pinned in env.sh C_LIB_SHA / C_LIB_SIZE) in $IMG/C with info.txt and version.txt, version string 'GraalVM CE 25.4.4.1.1' and 'serial gc', C != A.
# (3) arm Q (Oracle -O3 + Vector API, build/02-oracle-image.sh Q) when img/Q/arm.done exists (else it needs img/Q/SKIP or the line has no Q). C and Q are pinned in $IMG/IMAGES-X.sha256 (written by the first call that sees them, never rewritten). Prints 'images-x ok (<arms>)' or exits 1.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
bash "$H/prep.sh" || exit 1
R=$REFBASE/img/A
[ "$(sha "$R/libarcadedb.so")" = "$C_LIB_SHA" ] && [ "$(stat -c %s "$R/libarcadedb.so")" = "$C_LIB_SIZE" ] && [ "$(sha "$R/libjvector-x86_64.so")" = "$REF_JV_SHA" ] || { echo "C reference image $R does not match the pinned sha256/size: stop"; exit 1; }
mkdir -p "$IMG/C"
if [ "$(sha "$IMG/C/libarcadedb.so")" != "$C_LIB_SHA" ]; then cp -f "$R/libarcadedb.so" "$R/libjvector-x86_64.so" "$IMG/C/" || exit 1; fi
strings -n 8 "$IMG/C/libarcadedb.so" | grep -m1 -E 'GraalVM [^(]*\([^)]*gc[^)]*\)' > "$IMG/C/version.txt"
v=$(cat "$IMG/C/version.txt"); IFS='|' read -r want_prov want_gc <<< "$(arm_expect C)"
printf '%s' "$v" | grep -q -F "$want_prov" && printf '%s' "$v" | grep -qi -F "$want_gc" || { echo "arm C: version string '$v' is not '$want_prov' / '$want_gc': stop"; exit 1; }
bs=$(sed -n 's/^image_generation=//p' "$R/info.txt"); bs_s=$(sed -n 's/^build_s=//p' "$R/info.txt")
{ echo "arm=C"; echo "provider=GraalVM CE 25.4.4.1.1"; echo "flags=-O2 -march=compatibility (copy of native-opt-ab-laptop-20261025 img/A, the shipped image)"; echo "gc=serial gc"; echo "pgo=off"; echo "image_generation=$bs"; echo "build_s=$bs_s"
  echo "size_bytes=$(stat -c %s "$IMG/C/libarcadedb.so")"; echo "sha256=$C_LIB_SHA"; echo "opt_level=2"; echo "target_machine=compatibility"; echo "version=$v"; } > "$IMG/C/info.txt"
[ "$(sha "$IMG/C/libarcadedb.so")" != "$(sha "$IMG/A/libarcadedb.so")" ] || { echo "C is byte-identical to A: stop"; exit 1; }
arms=$(active_arms_x)
for a in $(echo "$arms" | grep -o .); do
  # 2026-11-02: P and G dropped, README 'Result 2026-11-02 09:3x': arm set A C O Q R Z
  case $a in O|Q|R) grep -q "^rtinit=io.github.jbellis.jvector.vector.cnative.FfmKernels at run time" "$IMG/$a/info.txt" 2> /dev/null || { echo "arm $a: info.txt has no rtinit line (image not built with run-time FfmKernels init, README amendment 2026-11-01): stop"; exit 1; };; esac
  case $a in A|O|Z) continue;; esac   # pinned by prep.sh
  [ -s "$IMG/$a/libarcadedb.so" ] && [ -s "$IMG/$a/libjvector-x86_64.so" ] || { echo "arm $a: no image in $IMG/$a: run build/02-oracle-image.sh $a (Q or R) or let Q write img/Q/SKIP (R has no SKIP: without R the vec line has no matched reference)"; exit 1; }
  [ "$(sha "$IMG/$a/libjvector-x86_64.so")" = "$REF_JV_SHA" ] || { echo "arm $a: libjvector differs from the reference: stop"; exit 1; }
  [ "$(sed -n 's/^sha256=//p' "$IMG/$a/info.txt" 2> /dev/null)" = "$(sha "$IMG/$a/libarcadedb.so")" ] || { echo "arm $a: info.txt does not describe the image: stop"; exit 1; }
  IFS='|' read -r want_prov want_gc <<< "$(arm_expect "$a")"; v=$(arm_ver "$IMG/$a")
  printf '%s' "$v" | grep -q -F "$want_prov" && printf '%s' "$v" | grep -qi -F "$want_gc" || { echo "arm $a: version string '$v' is not '$want_prov' / '$want_gc': stop"; exit 1; }
done
xa=$(echo "$arms" | grep -o '[CQR]' | tr -d '\n')
if [ ! -s "$IMG/IMAGES-X.sha256" ]; then ( cd "$IMG" && for a in $(echo "$xa" | grep -o .); do sha256sum "$a/libarcadedb.so" "$a/libjvector-x86_64.so"; done > IMAGES-X.sha256 ); fi
( cd "$IMG" && grep -E "^[0-9a-f]+  ($(echo "$xa" | sed 's/./&|/g; s/|$//'))/" IMAGES-X.sha256 | sha256sum -c --quiet ) || { echo "an image does not match $IMG/IMAGES-X.sha256 (or C/Q is missing from it): stop"; exit 1; }
[ -e "$IMG/Q/SKIP" ] && echo "arm Q dropped: $(head -1 "$IMG/Q/SKIP")"
echo "images-x ok ($arms)"
