#!/usr/bin/env bash
# wave2.sh --dry|--apply STUDY|all (2026-11-06): tier 3 wheel studies of the re-pin wave to the RELEASED 26.11.1 pair (OPEN-ITEMS 113, 23), same recipe as wave.sh; bindings-ab and
# the non-wheel-tool studies (vector-quant java-layer and layer2, vector-paths, jvm-flags) are handled by tier23.py.
set -euo pipefail
D=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/matched-pair-release-26111-20261106
MODE=${1:?--dry or --apply}; WHICH=${2:?study folder name or all}
A=$D/repin-amend; BS=/build-scratch
run() { local st=$1 s=$2; shift 2
  { [ "$WHICH" = all ] || [ "$WHICH" = "$s" ]; } || return 0
  echo "=== $MODE $s"; bash "$D/repin-release.sh" "$MODE" "$st" "$s" --amend-file "$A/$s.md" "$@"; }
run 4d durability-wal-ab-laptop-20261026 --sub jvm-e353330c5c=jvm --sub "$BS/durability-wal-ab=$BS/durability-wal-ab-pair-release-26.11.1" --sub "native and jvm 4d012f3114/e353330c5c)=native and jvm bindings 2f28a328be, engine a3a5d12457)" --archive-dry
run 4d index-types-read-ab-laptop-20261026 --sub jvm-e353330c5c=jvm --sub "$BS/index-types-read-ab=$BS/index-types-read-ab-pair-release-26.11.1" --archive-dry
run 4d bulk-update-delete-ab-laptop-20261026 --sub jvm-e353330c5c=jvm --sub "$BS/bulk-update-delete-ab=$BS/bulk-update-delete-ab-pair-release-26.11.1" --archive-dry
run 4d ingest-index-matrix-ab-laptop-20261026 --sub jvm-e353330c5c=jvm --sub "$BS/ingest-index-matrix-ab=$BS/ingest-index-matrix-ab-pair-release-26.11.1" --archive-dry
