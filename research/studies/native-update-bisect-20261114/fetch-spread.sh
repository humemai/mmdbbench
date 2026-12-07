#!/usr/bin/env bash
# REMOVE WHEN: the native-update-bisect study (README.md here) is finished.
# fetch-spread.sh (README amendment 6): LAPTOP ONLY, no network. Copies the four CI-built post3 wheels of the arm-set variant "spread" (arms E F G H, our own artifacts, already downloaded under $SPREAD_LOCAL/<run id>/) into their own new directories under $SRC,
# and checks BY SCRIPT: (1) the sha256 of every file equals the pin of env-spread.sh and the wheel_sha256 column of spread-builds.tsv (this folder's registered copy; and the original of ~/build-scratch when it is still there),
# (2) the library inside each wheel has the lib_sha256 and lib_bytes of the tsv, (3) the four libraries differ from each other, (4) SOURCE_COMMIT inside each wheel is the post3 commit, (5) the wheels of A, P and B equal the pins of env.sh.
# Idempotent; stops (exit 1) on any difference. mini_deploy.sh runs it before it copies anything to the mini.
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd); export NUB_ENV_VARIANT=env-spread.sh; . "$H/env.sh"
COMMIT=55b427a51d2e0b7a6c8c4a95c97c06ded38fb10d
die() { echo "fetch-spread.sh: $*" >&2; exit 1; }
[ -z "${NUB_SPREAD_FAKE:-}" ] || die "NUB_SPREAD_FAKE is set: fake wheels are never fetched"
T=$H/spread-builds.tsv; [ -s "$T" ] || die "no $T"
[ ! -s "$SPREAD_LOCAL/spread-builds.tsv" ] || cmp -s "$T" "$SPREAD_LOCAL/spread-builds.tsv" || die "$T differs from $SPREAD_LOCAL/spread-builds.tsv"
for a in A P B; do [ "$(sha256sum "$(nub_whl "$a")" | cut -d' ' -f1)" = "$(nub_sha "$a")" ] || die "arm $a: $(nub_whl "$a") has another sha256 than the pin of env.sh"; done
libs=
for a in $SPREAD_NEW; do
  id=$(eval echo \$SPREAD_RUN_$a); d=$(spread_dir "$a"); f=$SPREAD_FILE; pin=$(nub_sha "$a")
  row=$(awk -F'\t' -v id="$id" '$1 == id' "$T"); [ -n "$row" ] || die "run $id is not in $T"
  [ "$(printf '%s' "$row" | cut -f2)" = success ] || die "run $id did not conclude success in $T"
  [ "$(printf '%s' "$row" | cut -f3)" = "$pin" ] || die "run $id: the wheel_sha256 of $T differs from the pin of env-spread.sh"
  mkdir -p "$d"
  [ -s "$d/$f" ] || cp "$SPREAD_LOCAL/$id/$f" "$d/$f"
  [ "$(sha256sum "$d/$f" | cut -d' ' -f1)" = "$pin" ] || die "$d/$f has another sha256 than the pin $pin"
  tmp=$d/.lib.tmp; unzip -p "$d/$f" arcadedb/_native/libarcadedb.so > "$tmp"
  lib=$(sha256sum "$tmp" | cut -d' ' -f1); sz=$(stat -c %s "$tmp"); rm -f "$tmp"
  [ "$lib" = "$(printf '%s' "$row" | cut -f4)" ] || die "run $id: the library inside the wheel has another sha256 than the tsv"
  [ "$sz" = "$(printf '%s' "$row" | cut -f5)" ] || die "run $id: the library inside the wheel has another size than the tsv"
  unzip -p "$d/$f" arcadedb/_build_info.py | grep -q "SOURCE_COMMIT = \"$COMMIT\"" || die "run $id: SOURCE_COMMIT inside the wheel is not $COMMIT"
  libs="$libs $lib"
  echo "fetch-spread.sh: arm $a run $id ok $pin (library $lib, $sz bytes)"
done
[ "$(printf '%s\n' $libs | sort -u | wc -l)" = 4 ] || die "the four libraries are not four different files"
echo "fetch-spread.sh: four wheels ok, four different libraries, one commit $COMMIT"
