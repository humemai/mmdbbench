#!/usr/bin/env bash
# REMOVE WHEN: the insert-many-temporal-ab-laptop study is finished. prep.sh: (1) both wheels match their pinned sha256 and are unzipped once into $BASE/x/<kind>-A (tree hashes pinned in env.sh), (2) the B trees = A + patches/ (+ the
# DocumentBatcher bridge class compiled with $JAVAC and put into a copy of the bridge jar), pinned too, (3) the stored-value DIFFERENTIAL (kinds_probe.py, untimed, cores 14,15): the records stored by arm B must equal the records stored by arm A
# in both types of both wheels, and B must have used the bulk path (JVM: no Document.new_document; native: arcadedb_n_insert_rows, no arcadedb_n_exec_many) while A used the per-row path; a stamp file remembers a pass for these hashes.
# Prints "trees ok" or exits 1: the study REFUSES to run on a failed differential. PIN=1 prints the tree hashes (to paste into env.sh).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
[ "$(sha "$WHEEL_JVM")" = "$SHA_JVM" ] || { echo "jvm wheel does not match its pinned hash: stop"; exit 1; }
[ "$(sha "$WHEEL_NATIVE")" = "$SHA_NATIVE" ] || { echo "native wheel does not match its pinned hash: stop"; exit 1; }
mkdir -p "$BASE/x" "$WORK"
for K in jvm native; do
  A=$(tree_of $K A); B=$(tree_of $K B); case $K in jvm) WH=$WHEEL_JVM; WA=$WANT_TREE_JVM_A; WB=$WANT_TREE_JVM_B;; native) WH=$WHEEL_NATIVE; WA=$WANT_TREE_NATIVE_A; WB=$WANT_TREE_NATIVE_B;; esac
  if [ -z "${PIN:-}" ] && [ "$(th "$A" 2> /dev/null)" != "$WA" ]; then rm -rf "$A"; mkdir -p "$A"; unzip -q "$WH" -d "$A" || exit 1; fi
  [ -z "${PIN:-}" ] && [ "$(th "$A")" != "$WA" ] && { echo "tree $K-A does not match the pinned hash: stop"; exit 1; }
  if [ -z "${PIN:-}" ] && [ "$(th "$B" 2> /dev/null)" = "$WB" ]; then continue; fi
  rm -rf "$B"; cp -a "$A" "$B"; cp -a "$H/patches/$K/." "$B/" || exit 1
  if [ $K = jvm ]; then
    J=$B/arcadedb_embedded/jars; C=$BASE/jbuild; rm -rf "$C"; mkdir -p "$C/classes"
    "$JAVAC" --release 25 -nowarn -cp "$(ls "$A"/arcadedb_embedded/jars/*.jar | tr '\n' ':')" -d "$C/classes" "$H/patches/java/DocumentBatcher.java" || { echo "javac failed: stop"; exit 1; }
    rm -f "$J/arcadedb-python-bridge.jar"; cp "$A/arcadedb_embedded/jars/arcadedb-python-bridge.jar" "$J/arcadedb-python-bridge.jar"
    ( cd "$C/classes" && "$JARTOOL" --update --file "$J/arcadedb-python-bridge.jar" --date=2026-10-25T00:00:00Z com/arcadedb/python/DocumentBatcher*.class ) || { echo "jar update failed: stop"; exit 1; }
  fi
  [ -z "${PIN:-}" ] && [ "$(th "$B")" != "$WB" ] && { echo "tree $K-B does not match the pinned hash ($(th "$B")): stop"; exit 1; }
done
if [ -n "${PIN:-}" ]; then for K in jvm native; do echo "$K A $(th "$(tree_of $K A)") B $(th "$(tree_of $K B)")"; done; exit 0; fi
STAMP=$BASE/differential.ok; WANT="$(cat "$H/kinds_probe.py" "$H/patches/java/DocumentBatcher.java" | sha256sum | cut -d' ' -f1) $WANT_TREE_JVM_B $WANT_TREE_NATIVE_B"
if [ "$(cat "$STAMP" 2> /dev/null)" != "$WANT" ]; then
  for K in jvm native; do for ARM in A B; do
    if [ $K = jvm ]; then E="ARCADEDB_JVM_ARGS=-Xmx1g"; W="--with jpype1==$JPYPE"; else E="ARCADEDB_BACKEND=native ARCADEDB_NATIVE_ISOLATE_ARGS=-Xmx1g"; W=""; fi
    mkdir -p "$WORK/kinds.$K.$ARM"
    env -u PYTHONPATH $E PYTHONPATH="$(tree_of $K $ARM)" BENCH_WORK="$WORK/kinds.$K.$ARM" taskset -c 14,15 nice -n 10 uv run --no-project --offline --python "$PYV" --with "numpy==$NP" $W python "$H/kinds_probe.py" $K 2>&1 < /dev/null \
      | grep -a '^DIFF ' | sed 's/^DIFF //' > "$WORK/kinds.$K.$ARM.json"
    [ -s "$WORK/kinds.$K.$ARM.json" ] || { echo "differential: no output for $K $ARM: stop"; exit 1; }
  done; done
  python3 -I - "$WORK" <<'PY' || { echo "stored-value differential FAILED: the study refuses to run"; exit 1; }
import json, sys
w = sys.argv[1]; bad = 0
for k in ("jvm", "native"):
    a = json.load(open(f"{w}/kinds.{k}.A.json")); b = json.load(open(f"{w}/kinds.{k}.B.json"))
    for t in ("T1", "T2"):
        if a[t]["records"] != b[t]["records"]:
            bad += 1; print(f"{k} {t}: stored records differ")
            for x, y in zip(a[t]["records"], b[t]["records"]):
                if x != y: print("   A", x, "\n   B", y)
        pa, pb = a[t]["path"], b[t]["path"]
        if k == "jvm": good = pa.get("new_document", 0) >= 12 and pb.get("new_document", 0) == 0
        else: good = pa.get("arcadedb_n_exec_many", 0) >= 1 and pb.get("arcadedb_n_exec_many", 0) == 0 and pb.get("arcadedb_n_insert_rows", 0) >= 1
        if not good: bad += 1; print(f"{k} {t}: path counters wrong: A {pa} B {pb}")
        print(f"{k} {t}: A path {pa}, B path {pb}, {len(a[t]['records'])} records compared")
sys.exit(1 if bad else 0)
PY
  echo "$WANT" > "$STAMP"
fi
echo "trees ok (differential passed)"
