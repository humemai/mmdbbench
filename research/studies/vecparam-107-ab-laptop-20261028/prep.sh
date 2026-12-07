#!/usr/bin/env bash
# REMOVE WHEN: the vecparam-107-ab-laptop study is finished. prep.sh (untimed, before every start): (1) each of the four wheels matches its pinned sha256 (env.sh) AND the hash in its project's uv.lock, and its project venv is in sync (`uv sync --frozen --offline --check`);
# (2) data.sha256 matches the four .npy files; (3) db.pins matches the four prebuilt databases (file names and sizes); (4) the wheel pairs differ only where expected: per kind, base and head differ in exactly arcadedb/type_conversion.py and arcadedb/_native/codec.py
# (JVM: nothing else, the jars are byte-identical; native also: libarcadedb.so and _build_info.py) and the head has the new code (_boxed_doubles in type_conversion.py, "BL" in codec.py), the base has neither.
# Prints the engine-jar difference (CI built the two JVM wheels on different days; the README says what that means). Prints "wheels ok" or exits 1.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
for k in jvm-base jvm-head native-base native-head; do
  eval "PIN=\$SHA_$(echo "$k" | tr 'a-z-' 'A-Z_')"; W=$(ls "$BASE/wheels/$k"/*.whl 2> /dev/null | head -1)
  [ -n "$W" ] && [ "$(sha "$W")" = "$PIN" ] || { echo "wheel $k does not match its pinned sha256: stop"; exit 1; }
  grep -q "sha256:$PIN" "$PROJ/$k/uv.lock" || { echo "uv.lock of $k does not hold the pinned wheel hash: stop"; exit 1; }
  ( cd "$PROJ/$k" && UV_PROJECT_ENVIRONMENT="$VENV/$k" uv sync --frozen --offline --check > /dev/null 2>&1 ) || ( cd "$PROJ/$k" && UV_PROJECT_ENVIRONMENT="$VENV/$k" uv sync --frozen --offline > /dev/null 2>&1 ) || { echo "uv sync of $k failed: stop"; exit 1; }
done
[ -s "$H/data.sha256" ] && ( cd "$VP_DATA" && sha256sum -c --quiet "$H/data.sha256" ) || { echo "data.sha256 missing or the screen data changed: stop"; exit 1; }
[ -s "$H/db.pins" ] || { echo "db.pins missing: run build_dbs.sh"; exit 1; }
for kind in jvm native; do for d in $DIMS; do U=$kind$d; want=$(grep "^$U " "$H/db.pins" | cut -d' ' -f2)
  got=$( [ -d "$DBDIR/$U" ] && cd "$DBDIR/$U" && find . -type f -printf '%P %s\n' | sort | sha256sum | cut -d' ' -f1 )
  [ -n "$want" ] && [ "$got" = "$want" ] || { echo "database $U missing or changed (db.pins): stop"; exit 1; }
done; done
for kind in jvm native; do
  X=$(mktemp -d "$BASE/tmp.XXXXXX"); mkdir -p "$X/b" "$X/h"; unzip -q "$BASE/wheels/$kind-base"/*.whl -d "$X/b"; unzip -q "$BASE/wheels/$kind-head"/*.whl -d "$X/h"
  GOT=$(diff -rq "$X/b" "$X/h" 2>&1 | grep -v -E 'dist-info|__pycache__|\.pyc' | sed -E 's/^Files (.*) and .* differ$/\1/; s/^Only in (.*): (.*)$/ONLY \1\/\2/' | sed "s|$X/[bh]/||g" | sort)
  case $kind in
    jvm) ALLOWED='arcadedb/_native/codec.py|arcadedb/type_conversion.py';;   # the JVM head is the base wheel plus the head's two Python files: every jar must be byte-identical
    native) ALLOWED='arcadedb/_native/codec.py|arcadedb/type_conversion.py|arcadedb/_native/libarcadedb.so|arcadedb/_build_info.py';;
  esac
  OTHER=$(printf '%s\n' "$GOT" | grep -v -E "$ALLOWED" || true)
  [ -z "$OTHER" ] || { echo "$kind wheels differ outside the expected files:"; echo "$OTHER"; rm -rf "$X"; exit 1; }
  grep -q '_boxed_doubles' "$X/h/arcadedb/type_conversion.py" && ! grep -q '_boxed_doubles' "$X/b/arcadedb/type_conversion.py" && grep -q '"BL"' "$X/h/arcadedb/_native/codec.py" && ! grep -q '"BL"' "$X/b/arcadedb/_native/codec.py" || { echo "$kind: the head does not have the new code, or the base already has it: stop"; rm -rf "$X"; exit 1; }
  echo "$kind: base and head differ in:"; printf '%s\n' "$GOT" | sed 's/^/  /'; rm -rf "$X"
done
echo "wheels ok (pins, uv.lock hashes, venvs, data, databases, wheel differences)"
