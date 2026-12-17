#!/usr/bin/env bash
# Diagnosis of misses of the approximate search (humemai/mmdbbench#107, amendment A8). UNTIMED.
# usage: run.sh JDK N base|cell TAG   (needs prep.sh done: templates and classes in $BASE; Probe.java compiled with the kit classes, see below)
#   base: Probe.main on a copy of the seeded template (no writers): every row queried by its own vector at efSearch 100, k 10; each miss re-queried at efSearch 100/1000/5000, k 20/50/100, an exact scan and a read by id.
#   cell: the heavy cell of study B (4 writers, 4 readers, 90 s) on a copy, then the same Probe scan on every row of the copy (template rows and rows written during the load).
# Compile once: $(jdkdir V)/bin/javac --add-modules jdk.incubator.vector -cp "$(cp_of)" -d "$BASE/probe-classes$V" "$H"/src/*.java "$H"/repro/probe/Probe.java
set -euo pipefail
H=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
source "$H/env.sh"
v=$1; n=$2; mode=$3; tag=$4
OUT=${OUT:-$BASE/probe-out}; mkdir -p "$OUT"
d=$BASE/probe-$v-$n-$tag; rm -rf "$d"; cp -r "$BASE/tmpl/b-n$n" "$d"
J="$(jdkdir "$v")/bin/java $(jflags_of "$v" 2g) -Dvcc.engine.build=$ENGINE_BUILD -cp $(cp_of):$BASE/probe-classes$v"
if [ "$mode" = base ]; then $J Probe "$d" Memory > "$OUT/out-$v-$n-base-$tag.txt" 2>&1
else
  $J ConcStudy cell "$d" 4 4 90 "$n" "probe-$tag" > "$OUT/cell-$v-$n-$tag.txt" 2> "$OUT/err-$v-$n-cell-$tag.txt"
  $J Probe "$d" Memory > "$OUT/out-$v-$n-cell-$tag.txt" 2>&1
fi
echo "done $v $n $mode $tag" >> "$OUT/done.log"
