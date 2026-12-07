# env-spread.sh: the arm-set VARIANT "spread" of the native-update-bisect study (README amendment 6). REMOVE WHEN: the study is finished.
# Selected by NUB_ENV_VARIANT=env-spread.sh: env.sh sources this file as its last line (run_spread.sh and mini_env.sh for MINI_VARIANT=spread set the variable). The registered arms of env.sh and the variant "rebuild" are untouched when it is unset.
# Eight arms, one wheel file each (single letters: run_spread.sh walks the arm string). All native, all x86_64 manylinux_2_28, unit n_crudcell:
#   A and Z = 26.11.1 published (the fast baseline; Z is the A/A control)
#   P       = 26.11.1.post3 PUBLISHED on PyPI (commit 55b427a; the wheel of arm C of amendment 5)
#   B       = 26.11.1.post3 CI-BUILT, run 43520464492 (commit 55b427a; arm B of amendment 5) = R0
#   E F G H = four more CI builds of the SAME commit 55b427a (R1 to R4; dispatch runs listed in spread-builds.tsv, built 2026-11-15), wheel version string 26.12.1.dev0
# The letters never collide with another meaning: B means the same wheel as in amendment 5, P is the wheel that was C there, E to H are new; C and D are not used.
# The variant has its own BASE (wheels/, x/, work/ under variant-spread/); the wheel files are shared under $SRC; the four new ones sit in $SRC/ci-post3-spread-run<run id>/.
SPREAD_FILE=arcadedb-26.12.1.dev0-py3-none-manylinux_2_28_x86_64.whl
SPREAD_LOCAL=${SPREAD_LOCAL:-$HOME/build-scratch/post3-build-spread-20261115}   # laptop only: where the four wheels were downloaded (<run id>/<file>); fetch-spread.sh copies them into $SRC
# the four new builds: run id, wheel sha256 and tree hash (find . -type f without .pyc, sorted, sha256sum | sha256sum, under LC_ALL=en_US.UTF-8; the method reproduces the pin of arm B, checked)
SPREAD_RUN_E=43608193215; SPREAD_SHA_E=83fc818f91d1d63a53cbbbdd9dda276712ffdaa05789f0e4119123b62df9fd66; TREE_SHA_E=9caeca5e451b7e7468433aad507edfb1f0acc579cfa5dcbd366dbeae75abd4a3   # lib sha256 bf29ff9f5a8f3cacdc329a179989b3426eb04e9c7ac360209796397beb60d6ff, 168233376 bytes (spread-builds.tsv)
SPREAD_RUN_F=43615069156; SPREAD_SHA_F=879b480cbf36a40ed88cd01ea8e9fbf67ebe73459f5336ae73be797dc06a1cd8; TREE_SHA_F=8fd6225e2c8db7d4975ee844391b314a0fd4ac0005449a12a6b7acce27e81757   # lib sha256 91546beba839068a07af0f7ba2143f7fe819184d5abc966ad50eef0137ffc992, 168233376 bytes (spread-builds.tsv)
SPREAD_RUN_G=43621985829; SPREAD_SHA_G=87250be1b2197efa71e072f6d149cb21a41e6f5a24a793fe02c17f4bb5b1fd9c; TREE_SHA_G=e3ddf1f3d4236e7659dfe935c52ebe55d67b0cba6f21ebae0e47a5d07d84d579   # lib sha256 4c46877fd3f35b459d8cf2c86d23f478706e134d79e4a308bc248a9bf305f320, 168167840 bytes (spread-builds.tsv)
SPREAD_RUN_H=43628914957; SPREAD_SHA_H=fdde70078706863e88b6a4eed16a82944d2810184cac6148917a063de5c60d8a; TREE_SHA_H=6e5edc3e93e68ca5bca32ec2fc73bc6e0b43b32d61a6b36915b4ea93f90af8fd   # lib sha256 4691a6fce618e8497b373d558cd801ee1701a1e143913ad88d530821c66d87fe, 168233376 bytes (spread-builds.tsv)
TREE_SHA_P=$TREE_SHA_D
TREE_SHA_B=$TREE_SHA_P3CI   # env.sh pinned the post1 stand-in under this name; the variant means the CI-built post3 wheel of run 43520464492
ARMS_ALL="A Z P B E F G H"
SPREAD_NEW="E F G H"        # the arms whose wheel is new in this study (deployed by mini_deploy.sh increment)
SPREAD_TREE_ARMS="A P B E F G H"   # one unpacked tree per wheel (Z uses the tree of A)
spread_dir() { echo "$SRC/ci-post3-spread-run$(eval echo \$SPREAD_RUN_$1)"; }
nub_whl() { case $1 in A|Z) echo "$SRC_DIR_A/$FILE_A";; P) echo "$SRC_DIR_P3/$FILE_P3";; B) echo "$SRC_DIR_P3CI/$FILE_P3CI";; E|F|G|H) echo "$(spread_dir "$1")/$SPREAD_FILE";; esac; }
nub_sha() { case $1 in A|Z) echo "$SHA_A";; P) echo "$SHA_P3";; B) echo "$SHA_P3CI";; E|F|G|H) eval echo \$SPREAD_SHA_$1;; esac; }
nub_ver() { case $1 in A|Z) echo "26.11.1 published";; P) echo "26.11.1.post3 PUBLISHED (PyPI)";; B) echo "26.11.1.post3 CI-BUILT R0 (run 43520464492)";; E) echo "26.11.1.post3 CI-BUILT R1 (run $SPREAD_RUN_E)";; F) echo "26.11.1.post3 CI-BUILT R2 (run $SPREAD_RUN_F)";; G) echo "26.11.1.post3 CI-BUILT R3 (run $SPREAD_RUN_G)";; H) echo "26.11.1.post3 CI-BUILT R4 (run $SPREAD_RUN_H)";; esac; }
nub_spread_new_wheels() { local a; for a in $SPREAD_NEW; do echo "$(nub_whl "$a") $(nub_sha "$a")"; done; }   # for mini_deploy.sh: path and sha256 of the four wheels that are new in this study
BASE=$BASE/variant-spread
WORK=$BASE/work
# The registered ROUND ORDER (README amendment 6). Round k is one fresh process per arm in the order spread_perm k prints. j = ((k+1)/2) mod 7 picks a cyclic shift of the zigzag 0 1 6 2 5 3 4 over the seven non-A arms Z P B E F G H;
# an odd round runs A first and then those seven; an even round (round 0 included) runs them in REVERSE and A last. So rounds (2j-1, 2j) are a palindrome (A s0..s6 | s6..s0 A): A bookends every pair of rounds, and A, in each round, is
# the reference of the six builds and of Z at equal distance before them (odd round) and after them (even round): first-order drift cancels in the median of the per-round ratios. Over one period of 14 rounds (rounds 1 to 14, round 0 is the
# dropped warm-up and the reverse of pair 0) every non-A arm stands once in each of the seven slots in the forward direction and once in each in the reverse direction, and every ordered pair of adjacent non-A arms occurs exactly twice.
spread_perm() { local k=$1 j zz=(0 1 6 2 5 3 4) o=ZPBEFGH s= i; j=$(( ((k + 1) / 2) % 7 ))
  for i in 0 1 2 3 4 5 6; do s+=${o:$(( (zz[i] + j) % 7 )):1}; done
  if [ $((k % 2)) = 0 ]; then printf '%s' "$s" | rev | tr -d '\n'; echo A; else echo "A$s"; fi; }
# NUB_SPREAD_FAKE=<dir> (dry runs only: dry_spread.sh): the wheels, pins and the worker are the FAKE ones of that directory; run_spread.sh, run_one_spread.sh and mini_deploy.sh refuse it on the timed threads and for the real host
[ -z "${NUB_SPREAD_FAKE:-}" ] || . "$NUB_SPREAD_FAKE/fake-pins.sh"
