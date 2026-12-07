#!/usr/bin/env bash
# REMOVE WHEN: regression-watch is retired. build_arms.sh CI_DIR: make the libraries ~/build-scratch/tb-lib/{4c2212e064,4c2212e064-pr14326,4c2212e064-pr13762}/arcadedb-lib
# from the engine jars CI built (ci/sweep-jars.yml; CI_DIR holds one folder engine-<arm> per artifact). The library is the one of build.sh: the template jars-964f2838e1 with only the
# engine jar replaced (as tb-lib/0f3bb2238c, A, which is reused as it is). Compiles nothing. Exit 1 = an artifact does not match.
set -eu
CI=${1:?directory of the downloaded artifacts}
BASE=4c2212e064d6743466b093ac3cac71470211b536
TEMPLATE_LIB=$HOME/build-scratch/jars-964f2838e1/arcadedb-lib; LIBROOT=$HOME/build-scratch/tb-lib
[ -d "$TEMPLATE_LIB" ] || { echo "no template lib $TEMPLATE_LIB"; exit 1; }
for spec in main: pr14326:42cf557e759e490a482fcb57bf618d390e76fa63 pr13762:99587e82134e357246c0ff6be69f5731c1b16c6c; do
  arm=${spec%%:*}; pr=${spec#*:}; A=$CI/engine-$arm
  if [ -z "$pr" ]; then name=4c2212e064; stamp=$BASE; else name=4c2212e064-$arm; stamp=$BASE+$arm-${pr:0:10}; fi
  [ -s "$A/COMMIT" ] && [ "$(cat "$A/COMMIT")" = "$stamp" ] || { echo "no CI artifact of $stamp in $A"; exit 1; }
  (cd "$A" && sha256sum --quiet -c SHA256) || { echo "the jar in $A differs from the sha256 CI recorded"; exit 1; }
  J=$(ls "$A"/arcadedb-engine-*.jar | head -1)
  BN=$(unzip -p "$J" com/arcadedb/arcadedb.properties | grep -E '^buildNumber' || true)
  case "$BN" in *"$stamp"*) ;; *) echo "engine jar stamp '$BN' does not name $stamp"; exit 1;; esac
  L=$LIBROOT/$name; [ ! -e "$L" ] || { echo "$L exists: not overwritten"; exit 1; }
  T=$LIBROOT/$name.tmp; rm -rf "$T"; mkdir -p "$T/arcadedb-lib"; cp -al "$TEMPLATE_LIB/." "$T/arcadedb-lib/"
  E1=$(ls "$T"/arcadedb-lib/arcadedb-engine-*.jar | grep -vE 'sources|tests' | head -1); rm -f "$E1"; cp "$J" "$E1"
  echo "commit $stamp; template $TEMPLATE_LIB; engine jar sha256 $(sha256sum "$J" | cut -c1-64); jar built on CI (ci/sweep-jars.yml), file $(basename "$J")" > "$T/BUILD-INFO.txt"; mv "$T" "$L"
  echo "ASSEMBLED $name ($BN) $(sha256sum "$J" | cut -c1-64)"
done
