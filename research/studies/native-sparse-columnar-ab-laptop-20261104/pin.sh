#!/usr/bin/env bash
# REMOVE WHEN: the native-sparse-columnar-ab-laptop-20261104 study is finished. pin.sh WHEEL_A MAIN_SHA RUN_A WHEEL_B PR_HEAD RUN_B: the one step that stands between this folder and its dry run. WHEEL_A = the main CI native wheel (artifact native-wheel-linux-x86_64 of run RUN_A) and WHEEL_B = the PR's (run RUN_B), each downloaded to its own folder under $BASE/dl-*/
# (gh run download RUN -R ArcadeData/arcadedb-python -n native-wheel-linux-x86_64 -D <folder>). MAIN_SHA / PR_HEAD = the commits those runs built (40 characters). It (1) checks that MAIN_SHA is the sha on the `repo` line of PINS and PR_HEAD the head on the `pr` line and in env.sh, that each wheel's arcadedb/_build_info.py SOURCE_COMMIT is its commit, and that
# each wheel's arcadedb/_native/*.py (except __init__.py: the backend line) are byte-identical to the source at that commit (checkout: $REPO, default ~/build-scratch/wt-sparse-col, which holds both commits), (2) checks that the two libarcadedb.so differ, that B's has the entry arcadedb_n_colp_lists and A's has not, (3) writes wheel.env ONCE (refuses to overwrite), (4) appends both wheels to SHA256SUMS and
# a `path` line each to PINS, (5) builds the two trees and pins their hashes (PIN=1 TREES_ONLY=1 prep.sh -> pinned.env). Untimed, a few seconds; no workload.
set -eu
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
WA=${1:?wheel A path (main)}; M=${2:?main sha (40 chars)}; RA=${3:?CI run id of A}; WB=${4:?wheel B path (PR)}; P=${5:?PR head sha (40 chars)}; RB=${6:?CI run id of B}; REPO=${REPO:-$HOME/build-scratch/wt-sparse-col}
[ -s "$H/wheel.env" ] && { echo "wheel.env exists: refusing to pin again (delete it on purpose to re-pin)"; exit 1; }
[ ${#M} = 40 ] && [ ${#P} = 40 ] || { echo "MAIN_SHA and PR_HEAD must be the full 40-character sha"; exit 1; }
[ "$P" = "$PR_HEAD" ] || { echo "PR_HEAD $P is not the head pinned in env.sh ($PR_HEAD): re-pin env.sh, PINS and SHA256SUMS first"; exit 1; }
grep -q "^repo ArcadeData/arcadedb-python $M native src/arcadedb/_native\$" "$H/PINS" || { echo "PINS has no 'repo ArcadeData/arcadedb-python $M native src/arcadedb/_native' line: re-pin PINS (and check that PR 232 still applies on that main) first"; exit 1; }
grep -q "^pr ArcadeData/arcadedb-python#232 open $P\$" "$H/PINS" || { echo "PINS has no 'pr ArcadeData/arcadedb-python#232 open $P' line: stop"; exit 1; }
mkdir -p "$BASE"; T=$(mktemp -d "$BASE/pin.XXXXXX") && trap 'rm -rf "${T:?}"' EXIT
unzip -q "$WA" -d "$T/a"; unzip -q "$WB" -d "$T/b"
for x in a:$M b:$P; do
  d=${x%%:*}; c=${x#*:}
  grep -qx "SOURCE_COMMIT = \"$c\"  # .*" "$T/$d/arcadedb/_build_info.py" || { echo "wheel $d: _build_info.py SOURCE_COMMIT is not $c: stop (not the wheel of that commit)"; exit 1; }
  n=0
  # the native wheel build rewrites `import jpype` lines and the default backend in the other modules, so byte equality is checked on src/arcadedb/_native/*.py except __init__.py
  for f in $(git -C "$REPO" ls-tree -r --name-only "$c" src/arcadedb/_native | grep '\.py$' | grep -v '/__init__\.py$'); do
    rel=${f#src/}
    [ "$(git -C "$REPO" show "$c:$f" | sha256sum | cut -d' ' -f1)" = "$(sha256sum "$T/$d/$rel" 2> /dev/null | cut -d' ' -f1)" ] || { echo "wheel $d: file $rel differs from the source at $c: stop (not the wheel of that commit)"; exit 1; }
    n=$((n + 1))
  done
  echo "wheel $d built from $c (_build_info), $n _native python files byte-identical"
done
SA=$(sha256sum "$T/a/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1); SB=$(sha256sum "$T/b/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1)
[ "$SA" != "$SB" ] || { echo "libarcadedb.so is the same file in A and B: stop (B lacks the Java change)"; exit 1; }
grep -a -q 'arcadedb_n_colp_lists' "$T/b/arcadedb/_native/libarcadedb.so" || { echo "B's libarcadedb.so has no arcadedb_n_colp_lists: stop"; exit 1; }
grep -a -q 'arcadedb_n_colp_lists' "$T/a/arcadedb/_native/libarcadedb.so" && { echo "A's libarcadedb.so has arcadedb_n_colp_lists: stop (A is not main)"; exit 1; }
SWA=$(sha256sum "$WA" | cut -d' ' -f1); SWB=$(sha256sum "$WB" | cut -d' ' -f1)
printf 'MAIN_SHA=%s\nCI_RUN_A=%s\nWHEEL_A=%s\nSHA_WHEEL_A=%s\nSO_SHA_A=%s   # libarcadedb.so of A\nCI_RUN_B=%s\nWHEEL_B=%s\nSHA_WHEEL_B=%s\nSO_SHA_B=%s   # libarcadedb.so of B (has arcadedb_n_colp_lists)\n' "$M" "$RA" "$(readlink -f "$WA")" "$SWA" "$SA" "$RB" "$(readlink -f "$WB")" "$SWB" "$SB" > "$H/wheel.env.new"
mv -n "$H/wheel.env.new" "$H/wheel.env"; . "$H/wheel.env"
printf '%s  %s\n%s  %s\n' "$SWA" "$WHEEL_A" "$SWB" "$WHEEL_B" >> "$H/SHA256SUMS"
printf 'path %s\npath %s\n' "$WHEEL_A" "$WHEEL_B" >> "$H/PINS"
PIN=1 TREES_ONLY=1 bash "$H/prep.sh"
echo "pinned: $(tr '\n' ' ' < "$H/wheel.env") $(tr '\n' ' ' < "$H/pinned.env")"
