# mini_env.sh: sourced ON THE MINI by mini_run.sh, mini_dry.sh and after_oltp_then_study.sh. REMOVE WHEN: the native-update-bisect study (../README.md amendment 4) is finished.
# Everything the mini variant fixes, in one place. It refuses on any host but the mini, so the study files can never time on the laptop through this path.
[ "$(hostname)" = "${MINI_EXPECT_HOST:-mini}" ] || { echo "mini_env.sh: this host is '$(hostname)', not the mini: refusing" >&2; return 1 2> /dev/null || exit 1; }
MINI_REL=studies/native-update-bisect-20261114                    # relative to the mini's home; mini_deploy.sh (laptop side) writes the same path
MINI_ROOT=$HOME/$MINI_REL
STUDY=$MINI_ROOT/repros/native-update-bisect-20261114              # the study folder, same relative layout as in the notes repo (run_ab.sh reaches ../../tools and ../laptop-night-queue-20261022)
MINI_DIR=$STUDY/mini
MINI_KIT=$MINI_ROOT/kit                                           # lanes.py: a copy of research/mini-ab-lanes-20261114/lanes.py (the guard and the ADMIT lease), sha256 pinned by mini_deploy.sh
MINI_JOB=native-update-bisect                                     # the solo lease name
export LANE_ROOT=${LANE_ROOT:-$HOME/ab-lanes}                     # the lane kit's root: leases (solo/), the kill switch (STOP) and conf/docker_ok.txt live there
export NUB_BASE=$MINI_ROOT/base                                   # env.sh: wheels src/, wheels/, x/ (unzipped trees)
export NUB_WORK=$MINI_ROOT/work                                   # the study's database folders (fresh per run, on the mini's ext4 disk; /tmp there is tmpfs)
export UV_CACHE_DIR=$MINI_ROOT/uv-cache                           # study-local: nothing in ~/.cache/uv is touched (the lane kit's rule)
export UV_PYTHON=3.12 UV_PYTHON_DOWNLOADS=never                   # the managed cpython 3.12 that is already there; never a download
export LC_ALL=en_US.UTF-8                                         # the tree pins of env.sh were hashed on the laptop under en_US.UTF-8; the C locale sorts the paths differently (checked: other hash)
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}     # systemd-run --user --scope from a nohup shell needs it
export PATH=$MINI_DIR/bin:$HOME/.local/bin:$PATH                  # mini/bin/unzip first: the mini has no unzip package; uv is in ~/.local/bin
export MINI_ROOT MINI_JOB MINI_KIT
MINI_CPUS=${MINI_CPUS:-4,6}               # two P-core threads of two different physical cores (2 and 3); their SMT siblings 5 and 7 stay idle: mini/README.md section 1
MINI_HARNESS_CPUS=${MINI_HARNESS_CPUS:-18,19}   # E cores for everything that is not a timed arm (watcher, guard calls); the lane kit's harness cores
MINI_NOISE_SRC=${MINI_NOISE_SRC:-$HOME/ab-2610/scratch/mini_noise.jsonl}   # the mini's own noise sampler (mini_noise.py, running since 2026-10-22); mini_watch.py slices it for score.py
MINI_CAP_GB=${MINI_CAP_GB:-16}            # the cell's container cap at tpch1 (README section 11: 16g, to be confirmed on a row); the scope enforces it when systemd-run works
MINI_HEADROOM_GB=${MINI_HEADROOM_GB:-8}   # the lane kit's rule: MemAvailable >= cap + 8 GiB at start
MINI_MAX_HOURS=${MINI_MAX_HOURS:-14}      # the lane kit's cap on the dead-man deadline
MINI_DMA_US=${MINI_DMA_US:-10}            # the cell's BENCH_CPU_DMA_LATENCY_US (qQN01.sh:13): held by mini_watch.py through /dev/cpu_dma_latency; 0 = off
MINI_EXPECT_GOV=${MINI_EXPECT_GOV:-powersave}
MINI_EXPECT_EPP=${MINI_EXPECT_EPP:-balance_performance}
# MINI_VARIANT (default unset): rebuild = the arm-set variant of README amendment 5 (env-rebuild.sh, OUT mini-ab2); one OUT per arm set, a second run of one arm set is a new study
case ${MINI_VARIANT:-} in
  "") MINI_OUT=mini-ab1; unset NUB_ENV_VARIANT ;;
  rebuild) MINI_OUT=mini-ab2; export NUB_ENV_VARIANT=env-rebuild.sh ;;
  spread) MINI_OUT=mini-ab3; export NUB_ENV_VARIANT=env-spread.sh ;;
  *) echo "mini_env.sh: unknown MINI_VARIANT '${MINI_VARIANT}' (empty, rebuild or spread)" >&2; return 1 2> /dev/null || exit 1 ;;
esac
MINI_DRY_MARK=MINI-DRY-OK${MINI_VARIANT:+-$MINI_VARIANT}   # the dry-run marker of this arm set (dry/ under the mini root)
# the scripts and the arms of this arm set (README amendment 6: spread = eight arms, its own runner, prep and worker wrapper; the others run_ab.sh with five arms)
case ${MINI_VARIANT:-} in
  spread) MINI_RUNNER=run_spread.sh; MINI_PREP=prep_spread.sh; MINI_ONE=run_one_spread.sh; MINI_ARMS=AZPBEFGH; MINI_ESTIMATE=$STUDY/estimate_spread.py ;;
  *) MINI_RUNNER=run_ab.sh; MINI_PREP=prep.sh; MINI_ONE=run_one.sh; MINI_ARMS=ABCDZ; MINI_ESTIMATE=$MINI_DIR/estimate_mini.py ;;
esac
[ -z "${NUB_SPREAD_FAKE:-}" ] || { echo "mini_env.sh: NUB_SPREAD_FAKE (fake wheels of dry_spread.sh) is set: never on the mini" >&2; return 1 2> /dev/null || exit 1; }
