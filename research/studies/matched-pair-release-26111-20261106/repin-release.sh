#!/usr/bin/env bash
# repin-release.sh --dry|--apply STATE STUDY [more repin_pair.sh args...] (2026-11-06): tools/repin_pair.sh with the RELEASED 26.11.1 pair as the new pin.
# STATE = which pair the study folder is on NOW: 4d  = the 4d012f3114 + e353330c5c pair (the repin_pair.sh defaults)
#                                                dd  = the dd45b53947 + e353330c5c pair (studies re-pinned on 2026-11-01/02: exact-vs-graph, result-transport, vector-wheels)
# New pair: bindings tag 26.11.1 (2f28a328beb496426a4a23081fa960d83b438648), engine buildNumber a3a5d124572608412aa187f9c4b290e071699473 (read from the wheels by release-pair.sh static),
# wheels arcadedb-26.11.1 / arcadedb_jvm-26.11.1 (PyPI), dirs ~/build-scratch/native-release-26.11.1 and ~/build-scratch/merged-wheels-pair-release-26.11.1.
set -euo pipefail
B=$REPOS/humemai/arcadedb-embedded-python/.notes/bench
MODE=$1; STATE=$2; STUDY=$3; shift 3
NEWP=$BUILD_SCRATCH/merged-wheels-pair-release-26.11.1; NEWN=$BUILD_SCRATCH/native-release-26.11.1
ENG=$(cat "$NEWP/ENGINE-COMMIT.txt"); PYF=$(cat "$NEWP/BINDINGS-COMMIT.txt")
case $STATE in
  4d) OLD=();;
  dd) OLD=(--old-pair-dir $BUILD_SCRATCH/merged-wheels-pair-dd45b53947-e353330c5c --old-native-dir $BUILD_SCRATCH/native-dd45b53947-e353330c5c --old-jvm-dir $BUILD_SCRATCH/merged-wheels-pair-dd45b53947-e353330c5c --old-py dd45b53947);;
  *) echo "STATE must be 4d or dd" >&2; exit 2;;
esac
exec bash "$B/tools/repin_pair.sh" "$MODE" --study "$STUDY" "${OLD[@]}" --pair-dir "$NEWP" --native-dir "$NEWN" --new-py "${PYF:0:10}" --new-py-full "$PYF" --engine "$ENG" --wheel-ver 26.11.1 "$@"
