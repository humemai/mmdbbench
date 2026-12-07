# sourced by run_ab.sh and verdict.sh. REMOVE WHEN: the broad-case question of #10921 / PR #10957 is answered on #10921 (README in this folder).
SW=$H/../regression-sweep-66e6cadca0-20261021            # the sweeps' run1.sh (docker, javac + java, cores from $CORES) and ab_jsonl.py (A = "old", B = "new")
RUN1=${RW_RUN1:-$SW/run1.sh}; AJ=$SW/ab_jsonl.py          # RW_RUN1: dry runs inside quiet_build only (lookup-bisect-20261024/run1-nowait.sh)
PROG=$H/BroadPrefilterProbe.java
PROG_ARGS=${PROG_ARGS:-"100000 2000 50 5 /data/sift_train.npy /data/sift_test.npy"}   # N M NQ PASSES (M = 2000: the sweep row with the widest broad gap, 1.10 -> 1.44 ms on JDK 25)
export DATADIR=~/bench-data/dense1m                 # run1.sh mounts it read-only at /data
NOISE=$HOME/build-scratch/laptop_noise.jsonl
libdir() { local d="$HOME/build-scratch/jars-$1/arcadedb-lib"; [ -d "$d" ] && { echo "$d"; return 0; }; return 1; }
MAXCI=0.15                                                # a gating CI wider than this (hi - lo) makes the verdict WEAK
HEADKEY='broad where p<N>'                                # the gating figure; selective and unfiltered p50 and the pass means are recorded in ab-verdicts.log
