#!/usr/bin/env bash
# identity.sh make|check: arm identity of the pr11319 study (DECISIONS #240 point 1). Both modes read the two jar dirs (fetch-jars.sh layout, ~/build-scratch/jars-<sha10>/arcadedb-lib + BUILD-INFO.txt).
#   make  (untimed, once, before prep): writes ENGINES.sha256 (the base and head engine jars, absolute paths), CLASSPATH-OTHERS.sha256 (every other jar of the BASE dir that the classpath uses: network jar and third-party jars,
#         relative names) and MANIFEST-pr11319.txt (the human record: both BUILD-INFO commits, hashes, the class-list proof), and refuses unless: BUILD-INFO commits are the two full SHAs, the ha-raft shaded jar is absent from both
#         dirs, every non-arcadedb jar is byte-identical between the two dirs, the two engine jars differ, the head engine has com/arcadedb/index/vector/StoredVectorReader.class and the base engine has not.
#   check (run at the start of the timed script and of the dry run): sha256sum -c of the two files above and the class-list proof again; exit 1 on any failure.
set -u; H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
MODE=${1:?make|check}
die() { echo "identity.sh $MODE FAILED: $*" >&2; exit 1; }
has_reader() { unzip -Z1 "$1" 2> /dev/null | grep -qx 'com/arcadedb/index/vector/StoredVectorReader.class'; }
[ -n "$ENGINE_A" ] && [ -n "$ENGINE_B" ] || die "no engine jar in $JARS_A or $JARS_B (run repros/fetch-jars.sh 41964853736 41964849575)"
others() { ( cd "$JARS_A" && for j in *.jar; do case $j in arcadedb-engine-*) ;; arcadedb-network-*) echo "$j";; arcadedb-*) ;; *) echo "$j";; esac; done ); }
if [ "$MODE" = make ]; then
  for pair in "$JARS_A:$FULL_A" "$JARS_B:$FULL_B"; do d=${pair%%:*}; full=${pair##*:}; bc=$(sed -n 's/^commit: //p' "$d/../BUILD-INFO.txt" 2> /dev/null)
    [ "$bc" = "$full" ] || die "BUILD-INFO.txt of $d names commit '$bc', expected $full"
    ls "$d" | grep -q 'ha-raft' && die "a ha-raft jar is in $d (it bundles engine classes and shadows the swap)"; done
  for j in $(others); do case $j in arcadedb-*) continue;; esac; [ -f "$JARS_B/$j" ] && cmp -s "$JARS_A/$j" "$JARS_B/$j" || die "third-party jar $j differs or is missing between the two dirs"; done
  [ "$(sha256sum < "$ENGINE_A")" != "$(sha256sum < "$ENGINE_B")" ] || die "the two engine jars are byte-identical"
  has_reader "$ENGINE_B" || die "head engine has no StoredVectorReader class (not PR 11319's head)"
  ! has_reader "$ENGINE_A" || die "base engine has StoredVectorReader (not the base)"
  sha256sum "$ENGINE_A" "$ENGINE_B" > "$H/ENGINES.sha256" || die "ENGINES.sha256"
  ( cd "$JARS_A" && sha256sum $(others) ) > "$H/CLASSPATH-OTHERS.sha256" || die "CLASSPATH-OTHERS.sha256"
  { echo "# MANIFEST-pr11319.txt, written $(date -Is) by identity.sh make (script output, not typed). Study: README.md of this folder."
    echo "upstream PR ArcadeData/arcadedb#11319, issue #11298"
    echo "A (base = merge first parent; arms ad-BINARY, ad-NONE, jv-BQ, ad-BINARY-aa): commit $FULL_A; jars dir $JARS_A; BUILD-INFO commit $(sed -n 's/^commit: //p' "$JARS_A/../BUILD-INFO.txt"); jars $(sed -n 's/^jars: //p' "$JARS_A/../BUILD-INFO.txt")"
    echo "B (PR head = merge commit; arms ad-BINARY-head, ad-NONE-head, jv-BQ-head): commit $FULL_B; jars dir $JARS_B; BUILD-INFO commit $(sed -n 's/^commit: //p' "$JARS_B/../BUILD-INFO.txt"); jars $(sed -n 's/^jars: //p' "$JARS_B/../BUILD-INFO.txt")"
    echo "engine jar sha256 (the ONLY jar that differs between arms; every arm's classpath takes all other jars from the A dir):"; cat "$H/ENGINES.sha256"
    echo "classpath jars shared by every arm (sha256, A dir; every non-arcadedb jar was also compared byte for byte with the B dir):"; cat "$H/CLASSPATH-OTHERS.sha256"
    echo "proof by class list: com/arcadedb/index/vector/StoredVectorReader.class present in the B engine jar, absent in the A engine jar; no ha-raft jar in either dir"
  } > "$H/MANIFEST-pr11319.txt" || die "MANIFEST-pr11319.txt"
  cat "$H/MANIFEST-pr11319.txt"; echo "IDENTITY make ok"; exit 0
fi
[ "$MODE" = check ] || die "mode $MODE"
[ -s "$H/ENGINES.sha256" ] && [ -s "$H/CLASSPATH-OTHERS.sha256" ] || die "no ENGINES.sha256 / CLASSPATH-OTHERS.sha256 (run identity.sh make)"
sha256sum -c --quiet "$H/ENGINES.sha256" || die "an engine jar differs from ENGINES.sha256"
( cd "$JARS_A" && sha256sum -c --quiet "$H/CLASSPATH-OTHERS.sha256" ) || die "a classpath jar differs from CLASSPATH-OTHERS.sha256"
has_reader "$ENGINE_B" && ! has_reader "$ENGINE_A" || die "class-list proof failed (StoredVectorReader must be in B and not in A)"
echo "identity: engine jars A $(sha256sum < "$ENGINE_A" | cut -c1-16) B $(sha256sum < "$ENGINE_B" | cut -c1-16) verified against ENGINES.sha256; other classpath jars verified against CLASSPATH-OTHERS.sha256; StoredVectorReader in B only"
