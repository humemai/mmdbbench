# sourced by fetch.sh, prep.sh, run_one.sh, run_ab.sh, dry.sh. REMOVE WHEN: the native-update-bisect study (README.md here) is finished and its verdict is folded into the post3 record (ArcadeData/arcadedb-python#400).
# Four native x86_64 wheels, pinned by sha256: A (and Z = A again) = PyPI arcadedb 26.11.1; B = the post1 STAND-IN (PyPI has no native post1; the wheel that the CI run of the tag 26.11.1.post1 built, commit dbe1670);
# C = PyPI arcadedb 26.11.1.post2; D = PyPI arcadedb 26.11.1.post3. Every sha256 below was read from the PyPI JSON (https://pypi.org/pypi/arcadedb/json) or, for B, computed on the downloaded CI artifact; fetch.sh and prep.sh stop on a difference.
H_ENV=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
BASE=${NUB_BASE:-$HOME/build-scratch/native-update-bisect-20261114}
SRC=$BASE/src                                  # one NEW directory per wheel below it (fetch.sh)
WORK=${NUB_WORK:-$BASE/work}
PROG=$H_ENV/bisect_ab.py
PYV=3.12; NP=2.5.4   # python and numpy of the post3 glue study (uv cache, run with --offline: a missing version fails in the dry run, not at night)
ARMS_ALL="A B C D Z"                            # Z = A again (the A/A control, run in EVERY round)
PYPI_BASE=https://files.pythonhosted.org/packages
SRC_DIR_A=$SRC/pypi-26.11.1
FILE_A=arcadedb-26.11.1-py3-none-manylinux_2_28_x86_64.whl
URL_A=$PYPI_BASE/fa/8b/b8cf1fb49091d6adce12c1411ca30d5313d8c18f309abb35803abad91f77/$FILE_A
SHA_A=3baccb356e5b48425c7d1c7d6f916b3a646a8429cf82ae595bcecdb9e30c8c54
SRC_DIR_P1=$SRC/ci-post1-tag-run42744219731      # B: CI run 42744219731 (workflow Release native, push of the tag 26.11.1.post1, commit dbe16709dd60cf1b5452e0a4b7667e2cfd180e80), artifact native-wheel-linux-x86_64 (id 13731027735)
FILE_P1=arcadedb-26.11.1.post1-py3-none-manylinux_2_28_x86_64.whl
CI_RUN_P1=42744219731
SHA_P1=07b78977020b169b7f397bbe62f55f8de95f8e136a4101a32db3299b7ce7fefa
SRC_DIR_P2=$SRC/pypi-26.11.1.post2
FILE_P2=arcadedb-26.11.1.post2-py3-none-manylinux_2_28_x86_64.whl
URL_P2=$PYPI_BASE/af/06/e1da3fd267ffa3a8e2eeac9d4aa02587e3c013228f562c11dc6d2d068a52/$FILE_P2
SHA_P2=f0ee610944707bdc51201ef5d7a0efb491265648ac7baf9d7bab5b480ac9d51e
SRC_DIR_P3=$SRC/pypi-26.11.1.post3
FILE_P3=arcadedb-26.11.1.post3-py3-none-manylinux_2_28_x86_64.whl
URL_P3=$PYPI_BASE/f8/07/0fef44fa979c1d9191301498780cc08e8c370973fc866e015e8aa6693d0e/$FILE_P3
SHA_P3=c695bb319c2615d43a93ba23deabf25a4364f8ef3a4dae5498b543b0f8c6d797
# arm -> wheel file, sha256 and the tree hash of the unzipped wheel (find . -type f without .pyc, sorted, sha256sum | sha256sum; filled by prep.sh's first run, then a pin: prep.sh stops on a difference). Z uses the tree of A.
nub_whl() { case $1 in A|Z) echo "$SRC_DIR_A/$FILE_A";; B) echo "$SRC_DIR_P1/$FILE_P1";; C) echo "$SRC_DIR_P2/$FILE_P2";; D) echo "$SRC_DIR_P3/$FILE_P3";; esac; }
nub_sha() { case $1 in A|Z) echo "$SHA_A";; B) echo "$SHA_P1";; C) echo "$SHA_P2";; D) echo "$SHA_P3";; esac; }
nub_ver() { case $1 in A|Z) echo "26.11.1";; B) echo "26.11.1.post1";; C) echo "26.11.1.post2";; D) echo "26.11.1.post3";; esac; }
TREE_SHA_A=501b5235b5f8d5e26a0715ba3cc54fda1fee7748fe2870b784329e02fba74be9
TREE_SHA_B=2be47d882d68b0cfbae2443086f0733d869f875da18c72d49ad8076450113d10
TREE_SHA_C=70d2529fc3093ad6db067ed5b54317837634d66e28163c39de772b0c26327a50
TREE_SHA_D=b0dfb0a00366ae800d4ea2b1f901450fe5e24b581373a580d5f7f61cde0d7e40
# The cell's own engine arguments: the paper cell (benchmarks/experiments/l1_tpc.py ArcadeTPC.connect, ARCADEDB_HEAP default 4g, bench_common.arcade_jvm_args at the relaxed class) passes heap_size 4g and -Darcadedb.txWalFlush=0 EXPLICITLY, and
# _arcadedb_import.apply_native turns them into the isolate arguments below (in this order). This study passes the same string, so heap and durability class are the cell's, not the wheel's default.
ISOLATE_ARGS=${NUB_ISOLATE_ARGS:-"-Xmx4g -Darcadedb.txWalFlush=0"}
# README amendment 2026-11-14: unit n_crudcell only. The mini cell passes ARCADEDB_HEAP = HEAP_BY_SCALE["tpch1"] = 8g (runner.py:297, exported into the container at runner.py:3997), not the 4g default of connect(); the first run's units (n_crud, n_crud1k) kept 4g. NUB_ISOLATE_ARGS_CELL overrides (the 4g test of the README's section 12).
ISOLATE_ARGS_CELL=${NUB_ISOLATE_ARGS_CELL:-"-Xmx8g -Darcadedb.txWalFlush=0"}
nub_tree_sha() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }
nub_pin_check() { # prints one line per tree pin that is still FILL_TREE; returns 1 when there is any (prep.sh --record fills them)
  local bad=0 k v
  for k in A B C D; do v=TREE_SHA_$k; case "${!v}" in FILL_TREE|'') echo "env.sh: $v is not pinned yet"; bad=1;; esac; done
  return $bad
}
# README amendment 5 (2026-11-14): the CI-BUILT native wheel of the post3 commit, arm B of the arm-set variant "rebuild" (env-rebuild.sh). Workflow 'Test native (arcadedb)', run 43520464492 (workflow_dispatch on release/26.11.1.post3, commit 55b427a), artifact native-wheel-linux-x86_64; fetch-rebuild.sh downloads it.
SRC_DIR_P3CI=$SRC/ci-post3-run43520464492
FILE_P3CI=arcadedb-26.11.1.post3-py3-none-manylinux_2_28_x86_64.whl
CI_RUN_P3CI=43520464492
SHA_P3CI=c0ac931747cde1ec58bbc50be27c5fb9b116da2129bd7849cf017c2a60a494f8
TREE_SHA_P3CI=5117dbd849af095537600352d22ca48072abb36de784b4ffc5f93483a027aa23
# NUB_ENV_VARIANT=env-rebuild.sh selects the variant (mini_env.sh sets it for MINI_VARIANT=rebuild). Unset: the registered arms above, nothing changes.
[ -z "${NUB_ENV_VARIANT:-}" ] || . "$H_ENV/$NUB_ENV_VARIANT"
