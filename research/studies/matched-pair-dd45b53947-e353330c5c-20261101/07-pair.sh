#!/usr/bin/env bash
# Step 7: assemble the matched pair directory $P that every study's prep.sh copies from: native/, jvm/ (and jvm-e353330c5c/, the same file again: the older prep.sh scripts look in one or
# the other), SHA256SUMS, SOURCE.txt with the tree hashes (th(): find . -type f, no .pyc, sort, sha256sum, sha256sum, as tools/repin_native_pair.sh). Refuses unless 04.done (native) and
# 06.done (JVM) hold for these exact files. Writes $P/07.done. Queue: MEASURE 0, NEED_GB 1, JOB_MEM_GB 1. Refuses to start when $P/07.done exists.
set -euo pipefail
. $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/matched-pair-dd45b53947-e353330c5c-20261101/common.sh
[ ! -e "$P/07.done" ] || { echo "$P/07.done exists: this step already ran" >&2; exit 1; }
[ -f "$N/04.done" ] && grep -q "^VERIFY OK: $WHEEL_N engine $WANT_ENGINE bindings $WANT_PY " "$N/04.done" || { echo "native verify marker missing or wrong: $(cat "$N/04.done" 2> /dev/null)" >&2; exit 1; }
[ -f "$P/06.done" ] && grep -q "^VERIFY OK: $WHEEL_J engine $WANT_ENGINE bindings $WANT_PY " "$P/06.done" || { echo "JVM verify marker missing or wrong: $(cat "$P/06.done" 2> /dev/null)" >&2; exit 1; }
NW=$N/dist/$WHEEL_N; JW=$P/jvm/$WHEEL_J
[ -s "$NW" ] && [ -s "$JW" ] || { echo "a wheel is missing" >&2; exit 1; }
[ ! "$NW" -nt "$N/04.done" ] || { echo "the native wheel is newer than its verify marker" >&2; exit 1; }
[ ! "$JW" -nt "$P/06.done" ] || { echo "the JVM wheel is newer than its verify marker" >&2; exit 1; }
sha() { sha256sum "$1" | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }
NS=$(sha "$NW"); JS=$(sha "$JW")
grep -q "^$NS " "$N/record/wheel.sha256" || { echo "sha256 of the native wheel ($NS) is not the one 03-wheel.sh recorded" >&2; exit 1; }
grep -q "^$JS " "$P/logs/05-wheel.sha256" || { echo "sha256 of the JVM wheel ($JS) is not the one 05-jvm-build.sh recorded" >&2; exit 1; }
mkdir -p "$P/native" "$P/jvm-e353330c5c"
rm -f "$P/native/$WHEEL_N.new" && cp "$NW" "$P/native/$WHEEL_N.new" && mv "$P/native/$WHEEL_N.new" "$P/native/$WHEEL_N"
[ -e "$P/jvm-e353330c5c/$WHEEL_J" ] || ln "$JW" "$P/jvm-e353330c5c/$WHEEL_J" 2> /dev/null || cp "$JW" "$P/jvm-e353330c5c/$WHEEL_J"
[ "$(sha "$P/native/$WHEEL_N")" = "$NS" ] && [ "$(sha "$P/jvm-e353330c5c/$WHEEL_J")" = "$JS" ] || { echo "pair directory copies do not match their hashes" >&2; exit 1; }
T=$(mktemp -d "$P/tree.XXXXXX"); trap 'rm -rf "$T"' EXIT
mkdir -p "$T/native" "$T/jvm" && unzip -q "$NW" -d "$T/native" && unzip -q "$JW" -d "$T/jvm"
NT=$(th "$T/native"); JT=$(th "$T/jvm")
{ echo "$NS  native/$WHEEL_N"; echo "$JS  jvm/$WHEEL_J"; echo "$JS  jvm-e353330c5c/$WHEEL_J"; } > "$P/SHA256SUMS.new" && mv "$P/SHA256SUMS.new" "$P/SHA256SUMS"
{ echo "matched dev pair for the laptop native-vs-JVM studies, assembled $(date +%F) by $D/07-pair.sh (DECISIONS #226 item 5)"
  echo "bindings: ArcadeData/arcadedb-python $WANT_PY_FULL (git archive); engine: ArcadeData/arcadedb $WANT_ENGINE ($ENGINE_VER)"
  echo "native/ = $NW (built by $D/0[1-4]-*.sh in $N, verify marker: $(cat "$N/04.done"))"
  echo "jvm/ and jvm-e353330c5c/ = $JW (the same file; built by $D/05-jvm-build.sh, verify marker: $(cat "$P/06.done"))"
  echo "tree hashes (find . -type f, no .pyc, sort, sha256sum, sha256sum): native $NT, jvm $JT"; } > "$P/SOURCE.txt.new" && mv "$P/SOURCE.txt.new" "$P/SOURCE.txt"
cat "$P/SHA256SUMS" "$P/SOURCE.txt"
echo "pair directory ready: $P" | tee "$P/07.done"
