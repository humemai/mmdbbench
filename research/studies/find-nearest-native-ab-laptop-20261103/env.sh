# sourced by run_ab.sh / run_one.sh / prep.sh / dry.sh / pin_wheels.sh. REMOVE WHEN: the find-nearest-native-ab-laptop-20261103 study (README in this folder) is finished and its verdicts are on ArcadeData/arcadedb-python#203 and #204 (or the PRs are closed).
# ONE native library. Both PRs change Python files only, so the arms are NOT three separately built wheels (a native image is built per CI run and is not known to be reproducible): arm A = the unzipped CI native wheel of main (ONE wheel, engine 26.11.1,
# arcadedb, GraalVM image, linux x86_64, py3-none manylinux_2_28; built by ./dispatch.sh on main, or taken from main's nightly once the workflow's default engine is 26.11.1), arm Z = tree A again, arm B of a sub-study = a copy of tree A with ONLY that PR's changed src files overlaid
# (git show <PR head>:src/arcadedb/<file>, extracted by pin_wheels.sh into $BASE/src/<study>/, sha256-pinned in OVERLAYS below; the heads are the pr lines of PINS). Pattern of ../native-save-token-ab-laptop-20261101 (env2.sh, prep2.sh, run_one2.sh).
# Trees: A = $TREE_A, B of nd = $TREE_ND, B of lz = $TREE_LZ; their hashes are written once into pinned.env by `PIN=1 TREES_ONLY=1 bash prep.sh` (refuses to overwrite). Runs use PYTHONPATH=<tree> in one uv environment that holds only numpy
# (`uv run --no-project --offline --python 3.12 --with numpy==2.5.4`); never pip, never uv pip, never the system python.
# The sub-study comes from OUT: the last "-" suffix of its folder name (ab-nd, ab-lz, dry-nd, dry-lz) is the STUDY (nd or lz); a run_ab.sh without an OUT of that form refuses.
# The repo line of PINS pins main at 7e64c5e5de (the commit of the wheel, its _build_info.py SOURCE_COMMIT); prep.sh proves the wheel's three files are the ones pinned in MAINFILES (else: re-merge the PR branches, re-pin).
BASE=$HOME/build-scratch/find-nearest-native-ab
WHEEL_A=$(ls "$BASE"/wheels/main/*.whl 2> /dev/null | head -1)
# WHEEL PINS: until pin_wheels.sh writes them these are the placeholder below; prep.sh, dry.sh and run_ab.sh refuse to run on a placeholder (wheels_pinned). Never type a hash here.
SHA_WHEEL_A=874d778e0181ce646525067182f93c28644c06d2f1e5b1fec8455c58b9e0ab05
SO_SHA=e96dbc9b189b9ba59a12f6760a6ca6e55e4dd1415cf9bed7de443a73383d0fd1                   # libarcadedb.so of the wheel: the same file in every tree
WHEELS_NOTE="the ONE main CI wheel (arm A and Z), run id in README.md; B = that tree with the PR's files overlaid (OVERLAYS)"
wheels_pinned() { local n v ok=0; for n in SHA_WHEEL_A SO_SHA; do eval "v=\$$n"; [[ $v =~ ^[0-9a-f]{64}$ ]] || { echo "$n is not a sha256 yet ($v): run pin_wheels.sh after the main CI wheel is downloaded (README Release plan)" >&2; ok=1; }; done; return $ok; }
# the wheel's copies of the three overlaid files, = main's src files after the wheel build's jpype-stub rewrite (wheelize.py; main 7e64c5e5de: schema_objects.py and records.py are byte-equal to src, vector.py differs in its two `import jpype` lines only; pin_wheels.sh proves wheelize(git show <PINS repo sha>:src/arcadedb/<file>) == the wheel's file). prep.sh checks tree A against them. Format: <file relative to arcadedb/> <sha256>
MAINFILES="_native/schema_objects.py d56e6c66093e8439b0bebf3b4e9c71107b2fee73a7bd392c221936e522386431
_native/records.py 68b90cac9fa5e2b3ca7da10044cea92d8aa6056a92a5888d6fc0dedc32070ed5
vector.py bde2db1a818fc0bdaf67285576060d2740ab20fa3cf89c34aa40f607088b703b"
# OVERLAYS: <study> <file relative to arcadedb/> <sha256 of the PR head's copy AFTER wheelize.py (the same rewrite the wheel build applies; without it vector.py would import jpype, which the native wheel does not have)>; nd = PR #203 head 02103b58fa, lz = PR #204 head 9e0c9310f2 (PINS). The files are $BASE/src/<study>/<file>.
OVERLAYS="nd _native/schema_objects.py 58d757332c28cb0928a19ef51a4fc16c6fc4ec6a3d498765a06f3fe768a1a422
lz _native/records.py 585bd583efbae89112dffe7301f0ec4dda2d9935684d343467f71c2a40b6320d
lz _native/schema_objects.py a6acb42b770a91bad36f87962d1a3bf4a77bc22a6dc3daf78ae41248258faa6e
lz vector.py 57a32a3861becb88c659eba535e23a8654a4f7089f1eedf5e69b2911b7848ee8"
[ -s "$(dirname "${BASH_SOURCE[0]}")/pinned.env" ] && . "$(dirname "${BASH_SOURCE[0]}")/pinned.env"   # TREE_SHA_A, TREE_SHA_ND, TREE_SHA_LZ (find . -type f (no .pyc) | sort | xargs sha256sum | sha256sum)
TREE_A=$BASE/x/armA; TREE_ND=$BASE/x/armB-nd; TREE_LZ=$BASE/x/armB-lz
# DATA: the vector-quant screen's cells (the files ARE the first 100,000 rows, q.npy = 1000 held-out queries); pinned by data.sha256 (copy of vecparam-107's).
FNN_DATA=$HOME/build-scratch/vector-quant-screen/data; export FNN_DATA
DIMS="1536 256"
# DATABASES: the native ones vecparam-107 built once, untimed, with its native base wheel; opened READ-ONLY here. db.pins = their signatures (file names and sizes), copied from that study's db.pins.
DBDIR=$HOME/build-scratch/vecparam-107-ab/db
# STUDY and its forms. nd: #203 (query as one float32 array); lz: #204 (hits without the indexed vector). The control of each is the untouched statement path.
ND_FORMS="fn_f32 fn_f64 fn_list32 fn_list64 sql_f32"
LZ_FORMS="hit_none hit_id hit_vec sql_id"
if [ -z "${STUDY:-}" ] && [ -n "${OUT:-}" ]; then
  case "$(basename "$OUT")" in *-nd) STUDY=nd;; *-lz) STUDY=lz;; *) STUDY=;; esac
fi
UNITS=""
case "${STUDY:-}" in
  nd) FORMS=$ND_FORMS; TREE_B=$TREE_ND; TREE_SHA_B=${TREE_SHA_ND:-};;
  lz) FORMS=$LZ_FORMS; TREE_B=$TREE_LZ; TREE_SHA_B=${TREE_SHA_LZ:-};;
  *) FORMS=""; TREE_B=""; TREE_SHA_B="";;
esac
for d in $DIMS; do for f in $FORMS; do UNITS="$UNITS $d-$f"; done; done
export STUDY
# HEAP: the wheel's default 50% of RAM written as the equal explicit -Xmx (as vecparam-107). Dry runs: equal explicit EXTRA_NATIVE.
NATIVE_XMX_MIB=$(awk '/MemTotal/{print int($2*0.5/1024)}' /proc/meminfo)
HEAP_NOTE="native: wheel default 50% of RAM written as the equal explicit -Xmx${NATIVE_XMX_MIB}m"
PYV=3.12
NP_=2.5.4
PROG=$H/fnn.py
WORK=${WORK:-$BASE/work}
