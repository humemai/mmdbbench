# env-rebuild.sh: the arm-set VARIANT "rebuild" of the native-update-bisect study (README amendment 5). REMOVE WHEN: the study is finished.
# Selected by NUB_ENV_VARIANT=env-rebuild.sh: env.sh sources this file as its last line (mini_env.sh sets the variable for MINI_VARIANT=rebuild). The registered arms of env.sh are untouched when the variable is unset.
# The arm LETTERS stay (so run_ab.sh, run_one.sh, prep.sh, bisect_ab.py and score.py need no logic change); the wheel behind B, C and D changes, by swapping the _P1, _P2, _P3 families of env.sh:
#   A and Z = 26.11.1 published (unchanged, the fast baseline)
#   B = 26.11.1.post3 CI-BUILT (GitHub run 43520464492 of ArcadeData/arcadedb-python, workflow 'Test native (arcadedb)', commit 55b427a, artifact native-wheel-linux-x86_64)
#   C = 26.11.1.post3 PUBLISHED (PyPI)        D = 26.11.1.post2 PUBLISHED (PyPI)
# So the adjacent-arm lines of score.py read: B vs A (CI-built post3 against 26.11.1), C vs B (published post3 against the CI build of the SAME commit: the build test), D vs C (post2 against post3, both published).
# The variant has its own BASE (wheels/, x/, work/ under variant-rebuild/): the trees of the registered study are never touched; the wheel files are shared under $SRC.
_o2d=$SRC_DIR_P2; _o2f=$FILE_P2; _o2s=$SHA_P2; _o2t=$TREE_SHA_C
_o3d=$SRC_DIR_P3; _o3f=$FILE_P3; _o3s=$SHA_P3; _o3t=$TREE_SHA_D
SRC_DIR_P1=$SRC_DIR_P3CI; FILE_P1=$FILE_P3CI; SHA_P1=$SHA_P3CI; TREE_SHA_B=$TREE_SHA_P3CI
SRC_DIR_P2=$_o3d; FILE_P2=$_o3f; SHA_P2=$_o3s; TREE_SHA_C=$_o3t
SRC_DIR_P3=$_o2d; FILE_P3=$_o2f; SHA_P3=$_o2s; TREE_SHA_D=$_o2t
BASE=$BASE/variant-rebuild
WORK=$BASE/work
nub_ver() { case $1 in A|Z) echo "26.11.1 published";; B) echo "26.11.1.post3 CI-BUILT (run 43520464492, commit 55b427a)";; C) echo "26.11.1.post3 PUBLISHED";; D) echo "26.11.1.post2 published";; esac; }
