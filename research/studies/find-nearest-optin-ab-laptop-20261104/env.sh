# sourced by run_ab.sh / run_one.sh / prep.sh / dry.sh / pin_overlays.sh / release.sh. REMOVE WHEN: the find-nearest-optin-ab-laptop-20261104 study (README in this folder) is finished and its verdict is on ArcadeData/arcadedb-python#204.
# ONE native library, Python files only (as ../find-nearest-native-ab-laptop-20261103): the wheel is the CI native wheel of main 7e64c5e5de (run 41659112491, engine 26.10.2 inside), the same file the 20261103 study unzipped (read from its wheels dir, never copied or changed).
# Trees (built once by prep.sh, hashes in pinned.env): W = the unzipped wheel; A = W + overlay `a` (PR #203's _native/schema_objects.py: the head 02103b58fa, which is what the default path of PR #204's new head must equal); B = A + overlay `b` (PR #204's NEW head c91a8287d6: _native/records.py, _native/schema_objects.py, vector.py); Z = tree A again (the A/A arm of DECISIONS #240).
# Overlay files are `git show <head>:src/arcadedb/<file>` passed through wheelize.py (the wheel build's jpype-stub rewrite), compiled, sha256-pinned below, extracted by pin_overlays.sh into $BASE/src/<overlay>/.
# Runs use PYTHONPATH=<tree> in one uv environment that holds only numpy (`uv run --no-project --offline --python 3.12 --with numpy==2.5.4`); never pip, never uv pip, never the system python, and plain `python`, never `python -I` (isolated mode ignores PYTHONPATH).
BASE=$HOME/build-scratch/find-nearest-optin-ab
WHEELBASE=$HOME/build-scratch/find-nearest-native-ab
WHEEL_A=$(ls "$WHEELBASE"/wheels/main/*.whl 2> /dev/null | head -1)
SHA_WHEEL_A=874d778e0181ce646525067182f93c28644c06d2f1e5b1fec8455c58b9e0ab05
SO_SHA=e96dbc9b189b9ba59a12f6760a6ca6e55e4dd1415cf9bed7de443a73383d0fd1                   # libarcadedb.so of the wheel: the same file in every tree
WHEELS_NOTE="the ONE main CI wheel (run 41659112491, main 7e64c5e5de); A = it + PR #203's file, B = A + PR #204's new-head files (OVERLAYS)"
wheels_pinned() { local n v ok=0; for n in SHA_WHEEL_A SO_SHA; do eval "v=\$$n"; [[ $v =~ ^[0-9a-f]{64}$ ]] || { echo "$n is not a sha256 yet ($v)" >&2; ok=1; }; done; return $ok; }
# the wheel's own copies of the three files PR #204 touches (= main's src files after the wheel build's jpype-stub rewrite; pin_overlays.sh proves wheelize(main's file at the PINS repo commit) == the wheel's). Format: <file relative to arcadedb/> <sha256>
MAINFILES="_native/schema_objects.py d56e6c66093e8439b0bebf3b4e9c71107b2fee73a7bd392c221936e522386431
_native/records.py 68b90cac9fa5e2b3ca7da10044cea92d8aa6056a92a5888d6fc0dedc32070ed5
vector.py bde2db1a818fc0bdaf67285576060d2740ab20fa3cf89c34aa40f607088b703b"
# OVERLAYS: <overlay> <file relative to arcadedb/> <sha256 of the head's copy AFTER wheelize.py>; a = PR #203 head 02103b58fa (PINS), b = PR #204 head c91a8287d6 (PINS). The files are $BASE/src/<overlay>/<file>.
OVERLAYS="a _native/schema_objects.py 58d757332c28cb0928a19ef51a4fc16c6fc4ec6a3d498765a06f3fe768a1a422
b _native/records.py 585bd583efbae89112dffe7301f0ec4dda2d9935684d343467f71c2a40b6320d
b _native/schema_objects.py 32fdab0c6065d201646f4ce8a239c7464de5f498aa7f63919060be453b70061e
b vector.py 2a3cfa0e4e24d770d1e12c2fc0380d689e2198db8d8dc71b24bdd4ce88b8172a"
[ -s "$(dirname "${BASH_SOURCE[0]}")/pinned.env" ] && . "$(dirname "${BASH_SOURCE[0]}")/pinned.env"   # TREE_SHA_W, TREE_SHA_A, TREE_SHA_B (find . -type f (no .pyc) | sort | xargs sha256sum | sha256sum)
TREE_W=$BASE/x/wheel; TREE_A=$BASE/x/armA; TREE_B=$BASE/x/armB
# DATA and DATABASES as the 20261103 study: the vector-quant screen's cells (pinned by data.sha256) and the two native databases vecparam-107 built once (db.pins), opened READ-ONLY.
FNN_DATA=$HOME/build-scratch/vector-quant-screen/data; export FNN_DATA
DIMS="1536 256"
DBDIR=$HOME/build-scratch/vecparam-107-ab/db
# Forms (README "Units"): dft_* = the default call find_nearest(q, 10) on EVERY arm; opt_* = A and Z call the default (the only call #203's code has), B calls find_nearest(q, 10, include_vector=False); sql_id = the statement path (control).
# *_none reads no property of the hits, *_id reads id of every hit, *_vec reads id and the vector of every hit.
FORMS="dft_none dft_id dft_vec opt_none opt_id opt_vec sql_id"
UNITS=""
for d in $DIMS; do for f in $FORMS; do UNITS="$UNITS $d-$f"; done; done
SKIP_ID=find-nearest-optin-ab-laptop-20261104@ab
# HEAP: the wheel's default 50% of RAM written as the equal explicit -Xmx (as vecparam-107). Dry runs: equal explicit EXTRA_NATIVE.
NATIVE_XMX_MIB=$(awk '/MemTotal/{print int($2*0.5/1024)}' /proc/meminfo)
HEAP_NOTE="native: wheel default 50% of RAM written as the equal explicit -Xmx${NATIVE_XMX_MIB}m"
PYV=3.12
NP_=2.5.4
PROG=$H/fnn.py
WORK=${WORK:-$BASE/work}
