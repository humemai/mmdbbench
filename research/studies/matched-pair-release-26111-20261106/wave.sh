#!/usr/bin/env bash
# wave.sh --dry|--apply STUDY|all (2026-11-06): the re-pin of the tier-1 laptop studies to the RELEASED 26.11.1 pair, one repin-release.sh call per study with the arguments
# decided from the dry runs of that day (OPEN-ITEMS 113). --apply refuses (repin_pair.sh) until 04.done, 06.done, 07.done of the release pair verify these exact wheels.
# STATE: 4d = study folder is on the 4d012f3114 pair now, dd = on the dd45b53947 pair. Amendments: repin-amend/<study>.md (gen_amend.py).
set -euo pipefail
D=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/matched-pair-release-26111-20261106
MODE=${1:?--dry or --apply}; WHICH=${2:?study folder name or all}
A=$D/repin-amend
run() { # STATE STUDY args...
  local st=$1 s=$2; shift 2
  { [ "$WHICH" = all ] || [ "$WHICH" = "$s" ]; } || return 0
  echo "=== $MODE $s"; bash "$D/repin-release.sh" "$MODE" "$st" "$s" --amend-file "$A/$s.md" "$@"
}
BS=/build-scratch
run dd exact-vs-graph-agent-memory-20261101 --files "env.sh prep.sh run_ab.sh score.py dry.sh release.sh" --sub "engine_build e353330c5c=engine_build a3a5d12457" --sub "$BS/exact-vs-graph-20261101=$BS/exact-vs-graph-20261106-rel"
run 4d wrapper-vs-dsl-load-ab-laptop-20261026 --sub jvm-e353330c5c=jvm --sub "$BS/wrapper-vs-dsl-load-ab=$BS/wrapper-vs-dsl-load-ab-pair-release-26.11.1" --sub "main 4d012f3114=release tag 26.11.1 (2f28a328be)" --archive-dry
run 4d concurrency-oltp-ab-laptop-20261026 --sub jvm-e353330c5c=jvm --sub "$BS/concurrency-oltp-ab=$BS/concurrency-oltp-ab-pair-release-26.11.1" --sub "arcadedb 26.11.1, e60a748617=arcadedb 26.11.1, bindings 2f28a328be + engine a3a5d12457" --archive-dry
run dd result-transport-ab-laptop-20261026 --sub "$BS/result-transport-ab-pair-dd45b53947=$BS/result-transport-ab-pair-release-26.11.1" --archive-dry
run 4d reopen-first-query-ab-laptop-20261026 --sub jvm-e353330c5c=jvm --sub "$BS/reopen-first-query-ab=$BS/reopen-first-query-ab-pair-release-26.11.1" --sub "(merged wheels e60a748617, 26.11.1)=(release wheels 26.11.1, bindings 2f28a328be + engine a3a5d12457)" --archive-dry
run dd vector-wheels-ab-laptop-20261026 --sub "$BS/vector-wheels-ab-pair-dd45b53947=$BS/vector-wheels-ab-pair-release-26.11.1" --sub "matched dev pair=released pair" --archive-dry
run 4d cypher-vs-sql-ab-laptop-20261026 --sub jvm-e353330c5c=jvm --sub "$BS/cypher-vs-sql-ab=$BS/cypher-vs-sql-ab-pair-release-26.11.1" --sub "native and jvm 4d012f3114/e353330c5c)=native and jvm bindings 2f28a328be, engine a3a5d12457)" --archive-dry
