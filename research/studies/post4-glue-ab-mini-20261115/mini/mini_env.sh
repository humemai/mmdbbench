# mini_env.sh: sourced ON THE MINI by mini_run.sh, mini_dry.sh and mini_queue.sh. REMOVE WHEN: the post4-glue-ab-mini study (../README.md) is finished and its verdict is folded into the post4 release record.
# Everything the mini variant fixes, in one place. Modelled on repros/native-update-bisect-20261114/mini/mini_env.sh (same lane-kit conventions); it refuses on any host but the mini.
[ "$(hostname)" = "${MINI_EXPECT_HOST:-mini}" ] || { echo "mini_env.sh: this host is '$(hostname)', not the mini: refusing" >&2; return 1 2> /dev/null || exit 1; }
MINI_REL=studies/post4-glue-ab-20261115                          # relative to the mini's home; mini_deploy.sh (laptop side) writes the same path
MINI_ROOT=$HOME/$MINI_REL
STUDY=$MINI_ROOT/repros/post4-glue-ab-laptop-20261114            # the REGISTERED study folder of the laptop, deployed byte for byte (its SHA256SUMS is checked by run_ab.sh itself); run_ab.sh reaches ../../tools and ../laptop-night-queue-20261022
MINI_DIR=$STUDY/mini                                             # this kit's mini/ folder, deployed beside the study files
MINI_KIT=$MINI_ROOT/kit                                          # lanes.py (the guard and the solo lease), a copy of research/mini-ab-lanes-20261114/lanes.py, pinned by DEPLOY.sha256
MINI_JOB=post4-glue-ab                                           # the solo lease name
export LANE_ROOT=${LANE_ROOT:-$HOME/ab-lanes}                    # leases (solo/), the kill switch (STOP): the root the spread study used; the paused qualification chain has its own ~/ab-lanes-qual
export GLUE_BASE=$MINI_ROOT/base                                 # env.sh: wheels/ and x/ (unzipped trees) under BASE-c<PR> (env.sh appends -c<PR> only to its default, so a GLUE_BASE is shared: trees are per arm and backend, a candidate run replaces x/B-*)
export GLUE_WORK=$MINI_ROOT/work                                 # fresh database folders per run, on the mini's ext4 disk (/tmp there is tmpfs)
export UV_CACHE_DIR=$MINI_ROOT/uv-cache                          # study-local: nothing in ~/.cache/uv is touched
export UV_PYTHON=3.12 UV_PYTHON_DOWNLOADS=never                  # the managed cpython 3.12 that is already there
export LC_ALL=en_US.UTF-8                                        # the tree pins of env.sh were hashed under en_US.UTF-8
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}    # systemd-run --user --scope from a nohup shell needs it
export PATH=$MINI_DIR/bin:$HOME/.local/bin:$PATH                 # mini/bin/unzip first: the mini has no unzip package; uv is in ~/.local/bin
# README amendment 1 (written before any timed run): the same ABSOLUTE heap on both hosts, not the same percentage. env.sh's default is 50 percent of MemTotal (laptop 15539m, mini about twice that); the young generation and the GC
# frequency depend on the maximum heap, so the laptop's recorded value is used on the mini for both families (the JVM arms get it as -Xmx, which replaces the MaxRAMPercentage default).
export GLUE_ISOLATE_ARGS="-Xmx15539m -Darcadedb.txWalFlush=0"
export GLUE_JVM_ARGS="-Darcadedb.txWalFlush=0 -Xmx15539m"
# no JAVA_HOME: the JVM wheel ships its own JRE (arcadedb/jre); the mini has no system JDK and none is installed (README amendment 3)
export MINI_ROOT MINI_JOB MINI_KIT
MINI_CPUS=${MINI_CPUS:-4,6}               # two P-core threads of two different physical cores (2 and 3); their SMT siblings 5 and 7 stay idle (the spread study's pair)
MINI_HARNESS_CPUS=${MINI_HARNESS_CPUS:-18,19}   # E cores for everything that is not a timed arm
MINI_NOISE_SRC=${MINI_NOISE_SRC:-$HOME/ab-2610/scratch/mini_noise.jsonl}
MINI_CAP_GB=${MINI_CAP_GB:-40}            # the scope's MemoryMax: the native isolate heap is 15.2 GiB and the JVM's -Xmx the same, plus native memory and the page cache of the databases
MINI_HEADROOM_GB=${MINI_HEADROOM_GB:-8}
MINI_MAX_HOURS=${MINI_MAX_HOURS:-14}
MINI_DMA_US=${MINI_DMA_US:-10}            # the cells' BENCH_CPU_DMA_LATENCY_US (the mini convention of the spread study): held by mini_watch.py
MINI_EXPECT_GOV=${MINI_EXPECT_GOV:-powersave}
MINI_EXPECT_EPP=${MINI_EXPECT_EPP:-balance_performance}
MINI_DRY_MARK=MINI-DRY-OK
MINI_RUNNER=run_ab.sh; MINI_PREP=prep.sh; MINI_ONE=run_one.sh
