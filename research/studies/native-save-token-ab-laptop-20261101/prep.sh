#!/usr/bin/env bash
# REMOVE WHEN: the native-save-token-ab-laptop study (README in this folder) is finished and its verdict is posted on the ArcadeData/arcadedb-python issue and PR of the save() lost-update fix and folded into DECISIONS.
# prep.sh: check both wheels against their pinned sha256, unzip each once ($TREE_A = main dd45b53947, $TREE_B = 8e11677; tree hashes pinned), make sure the three databases exist ($DBS/{docs_small,docs_medium,graph}.ok; built by
# build-dbs.sh, a MEASURE-QUEUE line, BEFORE the queue reaches this study) and are unchanged (file names + sizes, manifest in $DBS/manifest.sha). Prints "trees ok" or exits 1.
# PIN=1 bash prep.sh: the first call, after the native wheel of 8e11677 passed build/04-verify.sh ($N/04.done): writes pinned.env (SHA_WHEEL_B, TREE_SHA_A, TREE_SHA_B) ONCE and adds the wheel B line to SHA256SUMS. Refuses to overwrite pinned.env.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
NB=$BUILD_SCRATCH/native-save-token-8e11677
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
unz() { rm -rf "$2"; mkdir -p "$2" && unzip -q "$1" -d "$2"; }
manifest() { ( cd "$DBS" && find docs_small docs_medium graph -type f -printf '%s %P\n' | sort | sha256sum | cut -d' ' -f1 ); }
[ "$(sha "$WHEEL_A")" = "$SHA_WHEEL_A" ] || { echo "wheel $WHEEL_A does not match $SHA_WHEEL_A: stop"; exit 1; }
[ -s "$WHEEL_B" ] || { echo "no wheel $WHEEL_B (build/01..04 did not finish): stop"; exit 1; }
if [ -s "$H/pinned.env" ]; then
  [ -z "${PIN:-}" ] || { echo "pinned.env exists: refusing to pin again (delete it on purpose to re-pin)"; exit 1; }
  [ "$(sha "$WHEEL_B")" = "$SHA_WHEEL_B" ] || { echo "wheel $WHEEL_B does not match the pinned $SHA_WHEEL_B: stop"; exit 1; }
  for arm in A B; do
    t=TREE_$arm; w=WHEEL_$arm; ts=TREE_SHA_$arm
    if [ "$(th "${!t}" 2> /dev/null)" != "${!ts}" ]; then
      unz "${!w}" "${!t}" || exit 1
      [ "$(th "${!t}")" = "${!ts}" ] || { echo "tree $arm does not match the pinned hash ${!ts}: stop"; exit 1; }
    fi
  done
else
  [ "${PIN:-}" = 1 ] || { echo "no pinned.env: run PIN=1 bash prep.sh once the native wheel passed build/04-verify.sh"; exit 1; }
  [ -s "$NB/04.done" ] || { echo "$NB/04.done missing: the wheel is not verified: stop"; exit 1; }
  unz "$WHEEL_A" "$TREE_A" && unz "$WHEEL_B" "$TREE_B" || exit 1
  [ -s "$DBS/manifest.sha" ] || { echo "no $DBS/manifest.sha (databases not built yet; run build-dbs.sh first): stop"; exit 1; }
  printf 'SHA_WHEEL_B=%s\nTREE_SHA_A=%s\nTREE_SHA_B=%s\n' "$(sha "$WHEEL_B")" "$(th "$TREE_A")" "$(th "$TREE_B")" > "$H/pinned.env.new" && mv -n "$H/pinned.env.new" "$H/pinned.env" || exit 1
  printf '%s  %s\n' "$(sha "$WHEEL_B")" "$WHEEL_B" >> "$H/SHA256SUMS"
  . "$H/pinned.env"   # 2026-11-01: load what was just pinned (the first PIN=1 run stopped on TREE_SHA_A unbound below)
  echo "pinned: $(tr '\n' ' ' < "$H/pinned.env")"
fi
for d in docs_small docs_medium graph; do [ -s "$DBS/$d.ok" ] || { echo "no $DBS/$d.ok (run build-dbs.sh through quiet_build first): stop"; exit 1; }; done
[ -s "$DBS/manifest.sha" ] || { echo "no $DBS/manifest.sha: stop"; exit 1; }
[ "$(manifest)" = "$(cat "$DBS/manifest.sha")" ] || { echo "a database changed (file names + sizes differ from $DBS/manifest.sha): stop"; exit 1; }
echo "trees ok (A $TREE_SHA_A, B $TREE_SHA_B; databases $(cat "$DBS/docs_small.ok" "$DBS/docs_medium.ok" "$DBS/graph.ok" | tr '\n' ' '))"
