#!/usr/bin/env bash
# REMOVE WHEN: the oracle-graalvm-eval-laptop study is finished. train.sh: the PGO training run (UNTIMED, no number from it is reported).
# Runs the INSTRUMENTED image ($IMG/I, build/02-oracle-image.sh I) on FIVE workloads (env.sh TRAIN_NAMES), each in its own process and working directory, each with its own profile file, all merged into --pgo of the P and G builds:
#   warm   : opt_ab.py warm,   OPT_SEED=17 (graph pairs, lookup keys, mixed plans, value multiplier 71 instead of 37), 300,000 documents, 30,000 vertices / 150,000 edges, 5,000 lookups, 400 two-hop starts, 5,000 mixed ops per thread, 3 passes after 2 warm-ups
#   ingest : opt_ab.py ingest, OPT_SEED=17, 300,000 mixed documents, 60,000 vertices / 150,000 edges
#   vec128 : vec.py vec128, SCALE=20 (5,000 SIFT vectors, 128-d, 200 timed queries per mode) VEC_SEED=17 (SIFT train rows 170,000.. and query rows 1,700.. instead of rows 0.., provider native = Highway)
#   vec768 : vec.py vec768, SCALE=20 (5,000 clustered 768-d vectors, COSINE) VEC_SEED=17 (generator seed 20261026+17, other centres, other queries; provider native)
#   long   : wb.py long_m, SCALE=2 (50,000 documents; 6 phases of 50,000 lookups + 10,000 SELECTs + 5,000 transactional UPDATEs), WB_SEED=17 (phase keys Random(p + 17000)); the long-running loop
#   (timed studies: OPT_SEED=0 / VEC_SEED=0 / WB_SEED=0 and the default sizes: warm 1,000,000 documents, vec 100,000 vectors, long_m 100,000 documents and 6 x (100,000 + 20,000 + 10,000))
# OPT_TEARDOWN=1 makes every workload call graal_detach_all_threads_and_tear_down_isolate before it exits (the instrumented image writes default.iprof when the isolate is torn down; the timed runs end with os._exit and never do).
# Needs cores 14,15 through quiet_build:  NEED_GB=6 JOB_MEM_GB=8 HEAVY_CPUS=14,15 bash train.sh   (MEASURE 0 is enough: untimed)
# Result: $PGO/<name>.iprof for every name, $PGO/PROFILES.sha256 (pin) and $PGO/train.done. Fails (no train.done) unless EVERY run says CHECK ok, lib_ok=True, 'teardown rc=0' and wrote a non-empty profile.
# TRAIN_ONLY="vec128 long" (a retry of some names after a failure) re-runs only those; train.done is written only when all names have a profile from the same image.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
CPUS=${CPUS:-14,15}; [ "$TRAIN_SEED" != 0 ] || { echo "train seed must differ from the timed seed 0" >&2; exit 1; }
[ -s "$IMG/I/libarcadedb.so" ] && [ -f "$IMG/I/arm.done" ] || { echo "no instrumented image $IMG/I (build/02-oracle-image.sh I)" >&2; exit 1; }
[ "$(sed -n 's/^sha256=//p' "$IMG/I/info.txt")" = "$(sha256sum "$IMG/I/libarcadedb.so" | cut -d' ' -f1)" ] || { echo "instrumented image does not match its info.txt" >&2; exit 1; }
grep -q "^rtinit=io.github.jbellis.jvector.vector.cnative.FfmKernels at run time" "$IMG/I/info.txt" || { echo "instrumented image $IMG/I was not built with run-time FfmKernels init (README amendment 2026-11-01): the profiles would not match the P/G builds; rebuild it" >&2; exit 1; }
grep -q "^glue=patched by build/i_cancel_timer.py" "$IMG/I/info.txt" || { echo "instrumented image $IMG/I lacks the teardown fix (README amendment 2026-11-02): rebuild it with build/02-oracle-image.sh I" >&2; exit 1; }
nice -n 19 bash "$H/prep.sh" --tree-only || exit 1
RUNNAMES=${TRAIN_ONLY:-$TRAIN_NAMES}
for n in $RUNNAMES; do case " $TRAIN_NAMES " in *" $n "*) ;; *) echo "unknown training name $n (known: $TRAIN_NAMES)" >&2; exit 1;; esac; done
rm -rf "${PGO:?}/PROFILES.sha256" "${PGO:?}/train.done"; mkdir -p "$PGO/train"
[ -z "${TRAIN_ONLY:-}" ] && rm -rf "${PGO:?}/train" "${PGO:?}"/*.iprof && mkdir -p "$PGO/train"
IMGSHA=$(sha256sum "$IMG/I/libarcadedb.so" | cut -d' ' -f1)
for wl in $RUNNAMES; do
  rm -rf "${PGO:?}/train/$wl" "${PGO:?}/$wl.iprof"; mkdir -p "$PGO/train/$wl"
  case $wl in
    warm)   E=$TRAIN_WARM_ENV;   U=warm;   RUN="run_one.sh I warm";;
    ingest) E=$TRAIN_INGEST_ENV; U=ingest; RUN="run_one.sh I ingest";;
    vec128|vec768) E=$TRAIN_VEC_ENV; U=$wl; RUN="run_one_x.sh vec I $wl";;
    long)   E=$TRAIN_LONG_ENV;   U=long_m; RUN="run_one_x.sh wb I long_m";;
  esac
  echo "$(date +%T) training $wl: $E ($RUN)"
  # 2026-11-02 04:2x KST: a per-phase deadline (memory waiters-need-a-deadline): the first run hung for hours in the isolate teardown after its
  # workload ended (GlobalConfiguration.TIMER, a daemon java.util.Timer, never exits; README amendment 2026-11-02). GNU timeout signals its own process group (no --foreground), so the whole run goes; KILL 60 s later.
  ( cd "$PGO/train/$wl" && timeout --kill-after=60 "${TRAIN_PHASE_TIMEOUT_S:-5400}" env $E CPUS=$CPUS OPT_TEARDOWN=1 bash "$H/${RUN%% *}" ${RUN#* } > "$PGO/train/$wl.out" 2>&1 )
  grep -a -q -E "^CHECK ok $U *\$" "$PGO/train/$wl.out" && grep -a -q 'lib_ok=True' "$PGO/train/$wl.out" || { echo "training $wl: no CHECK ok / lib_ok (see $PGO/train/$wl.out)" >&2; exit 1; }
  grep -a -q 'cancel_global_timer rc=0' "$PGO/train/$wl.out" || { echo "training $wl: no 'cancel_global_timer rc=0' (see $PGO/train/$wl.out): the instrumented image must carry build/i_cancel_timer.py" >&2; exit 1; }
  grep -a -q -E 'teardown rc=0|pgo_exit via System.exit' "$PGO/train/$wl.out" || { echo "training $wl: no 'teardown rc=0' (see $PGO/train/$wl.out): the profile is written at isolate tear-down" >&2; exit 1; }
  [ -s "$PGO/train/$wl/default.iprof" ] || { echo "training $wl: no default.iprof in $PGO/train/$wl" >&2; exit 1; }
  cp -f "$PGO/train/$wl/default.iprof" "$PGO/$wl.iprof"; echo "$IMGSHA" > "$PGO/train/$wl.image"
done
for n in $TRAIN_NAMES; do [ -s "$PGO/$n.iprof" ] && [ "$(cat "$PGO/train/$n.image" 2> /dev/null)" = "$IMGSHA" ] || { echo "no profile of $n from the current instrumented image yet: train.done not written (re-run with TRAIN_ONLY='$n')" >&2; exit 1; }; done
( cd "$PGO" && for n in $TRAIN_NAMES; do sha256sum "$n.iprof"; done > PROFILES.sha256 ) || exit 1
{ echo "trained $(date -Is) on image $IMGSHA"; echo "seed $TRAIN_SEED; warm: $TRAIN_WARM_ENV; ingest: $TRAIN_INGEST_ENV; vec128/vec768: $TRAIN_VEC_ENV; long: $TRAIN_LONG_ENV"; cat "$PGO/PROFILES.sha256"; } > "$PGO/train.done"
echo "TRAIN-DONE"; cat "$PGO/train.done"
