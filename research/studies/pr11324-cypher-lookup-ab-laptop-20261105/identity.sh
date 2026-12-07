#!/usr/bin/env bash
# identity.sh make | check [ab|aa]: arm identity of the pr11324 study (DECISIONS #240 point 1). Reads the two jar dirs (fetch-jars.sh layout: ~/build-scratch/jars-<sha10>/arcadedb-lib + BUILD-INFO.txt beside it). JARS_A / JARS_B override the dirs (tests only).
#   make   (untimed, once, after both jar dirs exist): refuses unless the BUILD-INFO commits are the two full SHAs, no ha-raft jar is in either dir, both dirs list the same jar names, every jar except the engine jar is
#          byte-identical between the dirs (cmp), the two engine jars differ and the engine classes the PR changed differ by CRC, and no other jar contains a class of the engine jar (nothing shadows the engine). Writes
#          ENGINES.sha256 (A engine, B engine), CLASSPATH-OTHERS.sha256 (every other jar, relative names) and MANIFEST-pr11324.txt (the human record).
#   check  (start of every timed line and of the dry run): sha256sum -c of both files against the dirs; ab: the engine jars differ, the changed classes differ by CRC; aa: both arms use the A dir, so the engine jar is the same file.
#          Exit 1 on any failure.
set -u; H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
MODE=${1:?make|check}; KIND=${2:-ab}
die() { echo "identity.sh $MODE FAILED: $*" >&2; exit 1; }
crc_of() { unzip -v "$1" "$2" 2> /dev/null | awk -v n="$2" '$NF==n {print $7}'; }   # CRC-32 of one entry
others() { ( cd "$JARS_A" && for j in *.jar; do case $j in arcadedb-engine-*) ;; *) echo "$j";; esac; done ); }
[ -n "$ENGINE_A" ] && [ -n "$ENGINE_B" ] || die "no engine jar in $JARS_A or $JARS_B (bash ../fetch-jars.sh <run id> first)"
if [ "$MODE" = make ]; then
  for pair in "$JARS_A:$FULL_A" "$JARS_B:$FULL_B"; do d=${pair%%:*}; full=${pair##*:}; bc=$(sed -n 's/^commit: //p' "$d/../BUILD-INFO.txt" 2> /dev/null)
    [ "$bc" = "$full" ] || die "BUILD-INFO.txt of $d names commit '$bc', expected $full"
    ls "$d" | grep -q 'ha-raft' && die "a ha-raft jar is in $d (it bundles engine classes and shadows an engine swap)"
    unzip -p "$(ls "$d"/arcadedb-engine-*.jar | grep -vE 'sources|tests' | head -1)" com/arcadedb/arcadedb.properties | grep -E '^buildNumber' | grep -q "$full" || die "the engine jar of $d does not carry buildNumber $full"; done
  [ "$(ls "$JARS_A")" = "$(ls "$JARS_B")" ] || die "the two dirs list different jar names"
  for j in $(others); do cmp -s "$JARS_A/$j" "$JARS_B/$j" || die "jar $j differs between the two dirs (only the engine jar may)"; done
  [ "$(sha256sum < "$ENGINE_A")" != "$(sha256sum < "$ENGINE_B")" ] || die "the two engine jars are byte-identical"
  for c in $CHANGED_CLASSES; do ca=$(crc_of "$ENGINE_A" "$c"); cb=$(crc_of "$ENGINE_B" "$c"); [ -n "$ca" ] && [ -n "$cb" ] && [ "$ca" != "$cb" ] || die "changed class $c does not differ by CRC ($ca / $cb)"; done
  unzip -Z1 "$ENGINE_A" | grep '\.class$' | grep -v 'module-info' | LC_ALL=C sort > "${TMPDIR:-/tmp}/pr11324-eng.$$" || die "class list"
  for j in $(others); do n=$(unzip -Z1 "$JARS_A/$j" | grep '\.class$' | grep -v 'module-info' | LC_ALL=C sort | LC_ALL=C comm -12 - "${TMPDIR:-/tmp}/pr11324-eng.$$" | wc -l); [ "$n" = 0 ] || { rm -f "${TMPDIR:-/tmp}/pr11324-eng.$$"; die "jar $j contains $n class(es) of the engine jar (it would shadow the swap)"; }; done
  rm -f "${TMPDIR:-/tmp}/pr11324-eng.$$"
  sha256sum "$ENGINE_A" "$ENGINE_B" > "$H/ENGINES.sha256" || die "ENGINES.sha256"
  ( cd "$JARS_A" && sha256sum $(others) ) > "$H/CLASSPATH-OTHERS.sha256" || die "CLASSPATH-OTHERS.sha256"
  { echo "# MANIFEST-pr11324.txt, written $(date -Is) by identity.sh make (script output, not typed). Study: README.md of this folder."
    echo "upstream PR ArcadeData/arcadedb#11324 (merged 74536eb676ea65f8a1d976b0446fdffcd613e6f8, head bd19cc6c0b9ff5ac6f964e412754b0ae7415741e), issue #11323"
    echo "A (merge's first parent = merge of #11319; arms old of ab and aa): commit $FULL_A; jars dir $JARS_A; BUILD-INFO commit $(sed -n 's/^commit: //p' "$JARS_A/../BUILD-INFO.txt"); jars $(sed -n 's/^jars: //p' "$JARS_A/../BUILD-INFO.txt")"
    echo "B (merge commit; arm new of ab; arm new of aa uses the A dir): commit $FULL_B; jars dir $JARS_B; BUILD-INFO commit $(sed -n 's/^commit: //p' "$JARS_B/../BUILD-INFO.txt"); jars $(sed -n 's/^jars: //p' "$JARS_B/../BUILD-INFO.txt")"
    echo "engine jar sha256 (the ONLY jar that differs between the dirs; all others were compared byte for byte with cmp):"; cat "$H/ENGINES.sha256"
    echo "changed engine classes (CRC-32 in A / in B, must differ):"; for c in $CHANGED_CLASSES; do echo "  $c $(crc_of "$ENGINE_A" "$c") $(crc_of "$ENGINE_B" "$c")"; done
    echo "classpath jars shared by every arm (sha256, A dir, equal in the B dir; no class of the engine jar is in any of them, no ha-raft jar in either dir):"; cat "$H/CLASSPATH-OTHERS.sha256"
  } > "$H/MANIFEST-pr11324.txt" || die "MANIFEST-pr11324.txt"
  cat "$H/MANIFEST-pr11324.txt"; echo "IDENTITY make ok"; exit 0
fi
[ "$MODE" = check ] || die "mode $MODE"
[ "$KIND" = ab ] || [ "$KIND" = aa ] || die "kind $KIND (ab or aa)"
[ -s "$H/ENGINES.sha256" ] && [ -s "$H/CLASSPATH-OTHERS.sha256" ] || die "no ENGINES.sha256 / CLASSPATH-OTHERS.sha256 (run identity.sh make once both jar dirs exist)"
sha256sum -c --quiet --strict "$H/ENGINES.sha256" || die "an engine jar differs from ENGINES.sha256"
( cd "$JARS_A" && sha256sum -c --quiet --strict "$H/CLASSPATH-OTHERS.sha256" ) || die "a classpath jar of the A dir differs from CLASSPATH-OTHERS.sha256"
( cd "$JARS_B" && sha256sum -c --quiet --strict "$H/CLASSPATH-OTHERS.sha256" ) || die "a classpath jar of the B dir differs from CLASSPATH-OTHERS.sha256"
if [ "$KIND" = ab ]; then
  [ "$(sha256sum < "$ENGINE_A")" != "$(sha256sum < "$ENGINE_B")" ] || die "ab: the two engine jars are identical"
  for c in $CHANGED_CLASSES; do [ "$(crc_of "$ENGINE_A" "$c")" != "$(crc_of "$ENGINE_B" "$c")" ] || die "ab: changed class $c is the same in A and B"; done
  echo "identity ab: engine jars A $(sha256sum < "$ENGINE_A" | cut -c1-16) B $(sha256sum < "$ENGINE_B" | cut -c1-16) verified against ENGINES.sha256; every other jar of both dirs verified against CLASSPATH-OTHERS.sha256; PR-changed classes differ by CRC"
else
  echo "identity aa: both arms run the A dir: engine jar A $(sha256sum < "$ENGINE_A" | cut -c1-16) verified against ENGINES.sha256; every other jar verified against CLASSPATH-OTHERS.sha256"
fi
