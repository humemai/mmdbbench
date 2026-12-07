#!/usr/bin/env bash
# REMOVE WHEN: the commit is named on ArcadeData/arcadedb#13766 or the question is dropped. build_arms.sh: assemble the engine library of every arm in arms.tsv whose
# library dir is missing (the arms under ~/build-scratch/rwmatch/lib) from the engine jar CI built (ci/rwmatch-jars.yml, one artifact per commit,
# downloaded to ~/build-scratch/rwmatch/ci/engine-FULLSHA, see README.md), then write arms.lock (label, commit, engine jar sha256) for run_ab.sh
# to check. Compiles nothing: copies and hard links only. The library is the one of the sweep's build.sh: the template jars-964f2838e1 with only
# the engine jar replaced.
# Exit 0 = every library present and arms.lock written; 1 = an artifact or library is missing or does not match.
set -eu
H=$(cd "$(dirname "$0")" && pwd)
BS=$HOME/build-scratch/rwmatch; TEMPLATE_LIB=$HOME/build-scratch/jars-964f2838e1/arcadedb-lib
[ -d "$TEMPLATE_LIB" ] || { echo "no template lib $TEMPLATE_LIB"; exit 1; }
mkdir -p "$BS/lib"
assemble() { # assemble FULL LIBDIR
  local FULL=$1 L=$2 S=${1:0:10} A=$BS/ci/engine-$1 J BN T E1
  [ -d "$L" ] && return 0
  case $L in "$BS"/lib/*) ;; *) echo "library $L of $S is missing and is not under $BS/lib: not assembled here"; return 1;; esac
  [ -s "$A/COMMIT" ] && [ "$(cat "$A/COMMIT")" = "$FULL" ] || { echo "no CI artifact of $FULL in $A (README.md)"; return 1; }
  (cd "$A" && sha256sum --quiet -c SHA256) || { echo "the jar in $A differs from the sha256 CI recorded"; return 1; }
  J=$(ls "$A"/arcadedb-engine-*.jar | head -1)
  BN=$(unzip -p "$J" com/arcadedb/arcadedb.properties | grep -E '^buildNumber' || true)
  case "$BN" in *"$FULL"*) ;; *) echo "engine jar stamp '$BN' does not name $FULL"; return 1;; esac
  T=$BS/lib/$S.tmp; rm -rf "$T"; mkdir -p "$T/arcadedb-lib"; cp -al "$TEMPLATE_LIB/." "$T/arcadedb-lib/"
  E1=$(ls "$T"/arcadedb-lib/arcadedb-engine-*.jar | grep -vE 'sources|tests' | head -1); rm -f "$E1"; cp "$J" "$E1"
  echo "commit $FULL; template $TEMPLATE_LIB; engine jar sha256 $(sha256sum "$J" | cut -c1-64); jar built on CI (ci/rwmatch-jars.yml), file $(basename "$J")" > "$T/BUILD-INFO.txt"; mv "$T" "$BS/lib/$S"
  echo "ASSEMBLED $S ($BN)"
}
rc=0
while IFS=$'\t' read -r label _pos full lib _src _subject; do
  case $label in ''|'#'*) continue;; esac
  assemble "$full" "${lib//\$HOME/$HOME}" || rc=1
done < "$H/arms.tsv"
# the pins of every library present (label, commit, engine jar sha256); BUILD-INFO must name the same commit and the template. A missing library
# gets no line (run_ab.sh refuses an arm without one), and the exit status stays 1
: > "$H/arms.lock.new"
while IFS=$'\t' read -r label _pos full lib _src _subject; do
  case $label in ''|'#'*) continue;; esac
  L=${lib//\$HOME/$HOME}; [ -d "$L" ] || { echo "no library for $label: no pin"; continue; }
  E=$(ls "$L"/arcadedb-engine-*.jar | grep -vE 'sources|tests' | head -1)
  grep -q "commit $full" "$(dirname "$L")/BUILD-INFO.txt" || { echo "BUILD-INFO of $label does not name $full"; exit 1; }
  grep -q "template $TEMPLATE_LIB" "$(dirname "$L")/BUILD-INFO.txt" || { echo "library of $label was not built on $TEMPLATE_LIB"; exit 1; }
  unzip -p "$E" com/arcadedb/arcadedb.properties | grep -E '^buildNumber' | grep -qF "$full" || { echo "engine jar of $label is not stamped $full"; exit 1; }
  printf '%s\t%s\t%s\n' "$label" "$full" "$(sha256sum "$E" | cut -c1-64)" >> "$H/arms.lock.new"
done < "$H/arms.tsv"
mv "$H/arms.lock.new" "$H/arms.lock"
echo "arms.lock written ($(wc -l < "$H/arms.lock") arms)"
exit "$rc"
