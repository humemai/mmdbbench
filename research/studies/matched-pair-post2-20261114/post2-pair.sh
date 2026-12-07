#!/usr/bin/env bash
# post2-pair.sh fetch|static|verify (2026-11-14, from release-pair.sh): the 26.11.1.post2 pair (wheels-only release: same engine build a3a5d12457 as 26.11.1, new bindings 14548090045494d8ce1d1595aea813e84ee7fa67)
# [original header of release-pair.sh follows] the RELEASED 26.11.1 pair (PyPI wheels, manylinux_2_28_x86_64) laid out like the dev pair of
# ../matched-pair-dd45b53947-e353330c5c-20261101, so tools/repin_pair.sh can read it (--wheel-ver 26.11.1 --engine <buildNumber> --new-py 2f28a328be ...).
#   native dir  $N = ~/build-scratch/native-release-26.11.1 : dist/<native wheel>, src/ (git archive of the tag), 04.done
#   pair dir    $P = ~/build-scratch/merged-wheels-pair-release-26.11.1 : native/, jvm/, jvm-src/, SHA256SUMS, SOURCE.txt, 06.done, 07.done
# static (no Python beyond the PyPI JSON check, no Java, no docker; light, safe from a session shell): re-checks both wheels against the sha256 PyPI lists, copies them, reads the engine
#   buildNumber from the JVM wheel's engine jar and from the native wheel's libarcadedb.so (no JVM; both must agree), proves the tag commit of the bindings equals the SOURCE_COMMIT of
#   the native wheel, git-archives that tag, writes SHA256SUMS and SOURCE.txt (same format as 07-pair.sh, tree hashes included), and records ENGINE-COMMIT.txt. Writes NO marker.
# verify (runs the wheels: queue through quiet_build, MEASURE 0, light): native_info.py (SOURCE_COMMIT, ENGINE_VERSION, -O3), the repo's own scripts/smoke_wheel.py on the native wheel,
#   wheel_vs_src.py (JVM wheel python files byte-identical to the tag archive), jvm_smoke.py (the JVM reports the same engine build, one SQL and one openCypher query). Only then it
#   writes 04.done, 06.done, 07.done (VERIFY OK lines in the format repin_pair.sh reads). The manylinux container smoke of 04-verify.sh is not repeated: the release workflow and
#   after_tag_verify.sh already ran it on exactly these files (this script re-proves the sha256 against PyPI instead).
set -euo pipefail
V=26.11.1.post2; ENGV=26.11.1   # the engine jar and ENGINE_VERSION keep the engine release name; only the wheel version has .post2
D=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/matched-pair-post2-20261114
H=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/matched-pair-dd45b53947-e353330c5c-20261101
F=$BUILD_SCRATCH/post2-pair-src
L=$BUILD_SCRATCH/post2-smoke-20261110/wheels   # local copies of the PyPI files (sha256 equal to PyPI, checked by fetch)
N=$BUILD_SCRATCH/native-post2
P=$BUILD_SCRATCH/merged-wheels-pair-post2
PYREPO=$REPOS/humemai/arcadedb-python
WN=arcadedb-$V-py3-none-manylinux_2_28_x86_64.whl
WJ=arcadedb_jvm-$V-py3-none-manylinux_2_28_x86_64.whl
sha() { sha256sum "$1" | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }
pypi_sha() { uv run --no-project python -I -c 'import json,sys; d=json.load(open(sys.argv[1])); print(next(u["digests"]["sha256"] for u in d["urls"] if u["filename"]==sys.argv[2]))' "$1" "$2"; }
case "${1:-}" in
fetch)
  # read-only GET of the two PyPI JSON files, local copies of the wheels (no wheel download), sha256 of both against PyPI
  mkdir -p "$F"
  curl -sS -o "$F/arcadedb.json" "https://pypi.org/pypi/arcadedb/$V/json" && curl -sS -o "$F/arcadedb-jvm.json" "https://pypi.org/pypi/arcadedb-jvm/$V/json"
  for w in "$WN" "$WJ"; do [ -e "$F/$w" ] || { cp "$L/$w" "$F/$w.new" && mv "$F/$w.new" "$F/$w"; }; done
  [ "$(sha "$F/$WN")" = "$(pypi_sha "$F/arcadedb.json" "$WN")" ] && [ "$(sha "$F/$WJ")" = "$(pypi_sha "$F/arcadedb-jvm.json" "$WJ")" ] || { echo "a local wheel differs from PyPI" >&2; exit 1; }
  echo "fetch ok: $(sha "$F/$WN") $WN; $(sha "$F/$WJ") $WJ"
  ;;
static)
  [ ! -e "$N/04.done" ] && [ ! -e "$P/07.done" ] || { echo "markers exist: already verified, nothing to redo" >&2; exit 1; }
  [ -s "$F/$WN" ] && [ -s "$F/$WJ" ] || { echo "wheels missing in $F" >&2; exit 1; }
  [ "$(sha "$F/$WN")" = "$(pypi_sha "$F/arcadedb.json" "$WN")" ] || { echo "native wheel sha256 differs from PyPI" >&2; exit 1; }
  [ "$(sha "$F/$WJ")" = "$(pypi_sha "$F/arcadedb-jvm.json" "$WJ")" ] || { echo "JVM wheel sha256 differs from PyPI" >&2; exit 1; }
  mkdir -p "$N/dist" "$P/native" "$P/jvm" "$P/logs"
  for pair in "$F/$WN:$N/dist/$WN" "$F/$WN:$P/native/$WN" "$F/$WJ:$P/jvm/$WJ"; do
    s=${pair%%:*}; d=${pair#*:}; [ -e "$d" ] || { cp "$s" "$d.new" && mv "$d.new" "$d"; }
    [ "$(sha "$s")" = "$(sha "$d")" ] || { echo "copy $d differs" >&2; exit 1; }
  done
  NS=$(sha "$N/dist/$WN"); JS=$(sha "$P/jvm/$WJ")
  X=$P/verify-unzip; rm -rf "$X" && mkdir -p "$X/n" "$X/j"
  unzip -q "$N/dist/$WN" 'arcadedb/_native/libarcadedb.so' 'arcadedb/_build_info.py' -d "$X/n"
  unzip -q "$P/jvm/$WJ" 'arcadedb/jars/arcadedb-engine-*.jar' -d "$X/j"
  LIBBN=$(grep -a -o 'buildNumber = [0-9a-fA-F]*' "$X/n/arcadedb/_native/libarcadedb.so" | sort -u)
  [ "$(printf '%s\n' "$LIBBN" | wc -l)" = 1 ] || { echo "libarcadedb.so carries not exactly one buildNumber: $LIBBN" >&2; exit 1; }
  LIBBN=${LIBBN#buildNumber = }
  JARBN=$(unzip -p "$X"/j/arcadedb/jars/arcadedb-engine-$ENGV.jar com/arcadedb/arcadedb.properties | sed -n 's/^buildNumber *= *//p' | tr -d ' \r')
  [ -n "$LIBBN" ] && [ "$LIBBN" = "$JARBN" ] || { echo "engine build differs: native $LIBBN, JVM jar $JARBN" >&2; exit 1; }
  PYSRC=$(sed -n 's/^SOURCE_COMMIT = "\([0-9a-f]*\)".*/\1/p' "$X/n/arcadedb/_build_info.py")
  [ "${#PYSRC}" = 40 ] || { echo "no 40-char SOURCE_COMMIT in the native wheel" >&2; exit 1; }
  TAGC=$(git -C "$PYREPO" rev-parse --verify "$V^{commit}")
  [ "$TAGC" = "$PYSRC" ] || { echo "tag $V ($TAGC) is not the wheel SOURCE_COMMIT ($PYSRC)" >&2; exit 1; }
  rm -rf "$P/jvm-src" "$N/src" && mkdir -p "$P/jvm-src" "$N/src" && git -C "$PYREPO" archive "$TAGC" | tar -x -C "$P/jvm-src" && git -C "$PYREPO" archive "$TAGC" | tar -x -C "$N/src"
  T=$(mktemp -d "$P/tree.XXXXXX"); trap 'rm -rf "$T"' EXIT
  mkdir -p "$T/native" "$T/jvm" && unzip -q "$N/dist/$WN" -d "$T/native" && unzip -q "$P/jvm/$WJ" -d "$T/jvm"
  NT=$(th "$T/native"); JT=$(th "$T/jvm")
  { echo "$NS  native/$WN"; echo "$JS  jvm/$WJ"; } > "$P/SHA256SUMS.new" && mv "$P/SHA256SUMS.new" "$P/SHA256SUMS"
  { echo "POST2 pair 26.11.1.post2 for the laptop native-vs-JVM studies, assembled $(date +%F) by $D/post2-pair.sh from the PyPI wheels (sha256 re-checked against the PyPI JSON of $F)"
    echo "bindings: ArcadeData/arcadedb-python $TAGC (tag $V; SOURCE_COMMIT of the native wheel, git archive in jvm-src); engine: ArcadeData/arcadedb buildNumber $LIBBN (read from libarcadedb.so and from the JVM wheel's engine jar, equal)"
    echo "native/ = $N/dist/$WN (PyPI project arcadedb); jvm/ = $P/jvm/$WJ (PyPI project arcadedb-jvm); no jvm-e353330c5c dir (use repin_pair.sh --sub jvm-e353330c5c=jvm)"
    echo "tree hashes (find . -type f, no .pyc, sort, sha256sum, sha256sum): native $NT, jvm $JT"; } > "$P/SOURCE.txt.new" && mv "$P/SOURCE.txt.new" "$P/SOURCE.txt"
  printf '%s\n' "$LIBBN" > "$P/ENGINE-COMMIT.txt"; printf '%s\n' "$TAGC" > "$P/BINDINGS-COMMIT.txt"
  cat "$P/SHA256SUMS" "$P/SOURCE.txt"; echo "ENGINE $LIBBN"; echo "BINDINGS $TAGC"
  echo "static part done; the verify part (queue it through quiet_build) writes the markers (04.done in $N, 06.done and 07.done in $P)"
  ;;
verify)
  [ -s "$P/ENGINE-COMMIT.txt" ] && [ -s "$P/SOURCE.txt" ] || { echo "run 'static' first" >&2; exit 1; }
  [ ! -e "$N/04.done" ] && [ ! -e "$P/06.done" ] && [ ! -e "$P/07.done" ] || { echo "markers exist" >&2; exit 1; }
  ENG=$(cat "$P/ENGINE-COMMIT.txt"); TAGC=$(cat "$P/BINDINGS-COMMIT.txt"); NW=$N/dist/$WN; JW=$P/jvm/$WJ
  [ "$(sha "$NW")" = "$(pypi_sha "$F/arcadedb.json" "$WN")" ] && [ "$(sha "$JW")" = "$(pypi_sha "$F/arcadedb-jvm.json" "$WJ")" ] || { echo "a wheel differs from PyPI" >&2; exit 1; }
  grep -q "^$(sha "$NW")  native/$WN\$" "$P/SHA256SUMS" && grep -q "^$(sha "$JW")  jvm/$WJ\$" "$P/SHA256SUMS" || { echo "SHA256SUMS does not match the wheels" >&2; exit 1; }
  cd "$N"
  uv run --no-project --python 3.12 --with "$NW" python -I "$H/native_info.py" "$TAGC" "$ENGV" "$V"
  uv run --no-project --python 3.12 --with "$NW" python -I "$N/src/scripts/smoke_wheel.py"
  echo "VERIFY OK: $WN engine $ENG bindings ${TAGC:0:10} -O3" > "$N/04.done.new" && mv "$N/04.done.new" "$N/04.done"
  uv run --no-project --python 3.12 python -I "$H/wheel_vs_src.py" "$JW" "$P/jvm-src"
  cd "$P"
  uv run --no-project --python 3.12 --with "$JW" python -I "$H/jvm_smoke.py" "$ENG" "$V"
  echo "VERIFY OK: $WJ engine $ENG bindings ${TAGC:0:10} (python files byte-identical to the archive)" > "$P/06.done.new" && mv "$P/06.done.new" "$P/06.done"
  echo "pair directory ready: $P" > "$P/07.done.new" && mv "$P/07.done.new" "$P/07.done"
  cat "$N/04.done" "$P/06.done" "$P/07.done"
  ;;
*) echo "usage: post2-pair.sh fetch|static|verify" >&2; exit 2;;
esac
