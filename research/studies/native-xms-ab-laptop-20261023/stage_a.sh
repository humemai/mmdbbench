#!/usr/bin/env bash
# REMOVE WHEN: the native-xms-ab-laptop study (README in this folder) is finished.
# stage_a.sh: STAGE A, UNTIMED, narrows the heap grid before the timed stage B (README: selection rule, written before any run). One run per (arm, workload), workloads cold oltp sql graph large (the five of stage B), each with GC logging.
# Run it through quiet_build (NEED_GB=14 JOB_MEM_GB=16 HEAVY_CPUS=4,5,8-15 ../../tools/quiet_build.sh ./stage_a.sh), never beside a timed round: chain.sh does, after the timed savepoint study. Cores CPUS (default 14,15: two cores like the timed runs).
# Arms (name: isolate args). M50 = 50% of MemTotal in MiB (explicit -Xmx, to match the JVM wheel's -XX:MaxRAMPercentage=50). Native default max heap = 80% of RAM (no -Xmx).
#   d80 (the default, written as -Xmx M80 = 80% of RAM), n256m80 / n512m80 / n1g80 / n2g80 (-Xmx M80 + -Xms);  d50 (-Xmx M50), n256m50 / n512m50 / n1g50 / n2g50 (-Xmx M50 + -Xms), nmax50 (-Xmx M50 -Xms M50).
#   Added 2026-10-23 before stage A ran (young generation fixed with -Xmn, no -Xms, so the old generation is not committed up front): y256m50 / y512m50 / y1024m50 (-Xmx M50 + -Xmn 256m / 512m / 1g), y512x512m50 (-Xmx M50 -Xmn512m -Xms512m).
#   NOT run: Xms = max at 80% (24 GB committed young generation: over the job's 16 GB hard cap).  JVM wheel (BACKEND=jvm, G1): jdef (its defaults), jmax50 (-Xmx M50 -Xms M50). GC logging: native -XX:+PrintGC -XX:+VerboseGC, JVM -Xlog:gc.
# Output: stage-a/<arm>.<workload>.txt (RESULT/CHECK/INFO lines + `GCSUM {...}`), stage-a/arms.tsv, logs in $WORK0/side-logs/stage-a. Resumable (a finished file has its GCSUM line). Then `python3 select.py stage-a` writes table.md and candidates.txt.
# Env: CPUS, LARGE_ND/NV/NE (smoke runs), ARMS_RUN (space-separated names; default all), WORKLOADS_RUN.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; CPUS=${CPUS:-14,15}; D=${STAGE_A_DIR:-$H/stage-a}; mkdir -p "$D" "$WORK0/side-logs/stage-a"
[ "$(sha256sum "$WHEEL" | cut -d' ' -f1)" = "$WANT_SHA" ] || { echo "wheel hash differs: stop"; exit 1; }
( cd "$H" && sha256sum -c --quiet SHA256SUMS ) || { echo "pinned file changed: stop"; exit 1; }
[ -d "$NAT/arcadedb_native" ] || { mkdir -p "$NAT"; unzip -q -o "$WHEEL" -d "$NAT" || exit 1; }
M50=$(awk '/MemTotal/{print int($2/2048)}' /proc/meminfo); M80=$(awk '/MemTotal/{print int($2*0.8/1024)}' /proc/meminfo); MS64=$(awk '/MemTotal/{print int($2/65536)}' /proc/meminfo)
# quiet_build runs the job in a systemd scope with MemoryMax 16G, which GraalVM and the JVM read as the machine's RAM (smoke: native default max_heap 13.7e9 = 80% of 16 GiB, not 80% of 31 GB). So the "default" arms get the sizes an unconstrained laptop gives them as explicit flags:
# native default max = 80% of RAM (M80), JVM default max = 50% (M50) and initial heap = 1/64 of RAM (MS64); only the max/initial that the defaults would compute are written down, nothing else is added.
LOCAL_JVM_WHEEL=$HOME/repos/humemai/arcadedb-embedded-python/benchmarks/experiments/docker-wheels/arcadedb_embedded-26.10.2-cp312-cp312-manylinux_2_34_x86_64.whl
# JVM wheel warm-up WITH the network (untimed): 26.10.2.post1 from PyPI, else the local 26.10.2 wheel (the table says which)
if ! UV_OFFLINE=0 uv run --no-project --python 3.12 --with numpy==2.5.0 --with JPype1==1.7.1 --with "$JVM_PKG" python -c "import arcadedb_embedded" > "$D/jvm-warmup.txt" 2>&1; then
  echo "JVM_PKG $JVM_PKG not installable: falling back to $LOCAL_JVM_WHEEL" >> "$D/jvm-warmup.txt"; JVM_PKG=$LOCAL_JVM_WHEEL
  UV_OFFLINE=0 uv run --no-project --python 3.12 --with numpy==2.5.0 --with JPype1==1.7.1 --with "$JVM_PKG" python -c "import arcadedb_embedded" >> "$D/jvm-warmup.txt" 2>&1 || { echo "JVM wheel warm-up failed"; exit 1; }
fi
export JVM_PKG LARGE_ND LARGE_NV LARGE_NE
NATIVE_FLAGS="-XX:+PrintGC -XX:+VerboseGC"; JVM_FLAGS="-Xlog:gc"
{ printf 'name\tbackend\txms_mb\tmax\targs\txmn_mb\n'
  printf 'd80\tnative\t0\t80pct\t-Xmx%sm\t0\n' "$M80"
  for x in 256 512 1024 2048; do printf 'n%sm80\tnative\t%s\t80pct\t-Xmx%sm -Xms%sm\t0\n' "$x" "$x" "$M80" "$x"; done
  printf 'd50\tnative\t0\t50pct\t-Xmx%sm\t0\n' "$M50"
  for x in 256 512 1024 2048; do printf 'n%sm50\tnative\t%s\t50pct\t-Xmx%sm -Xms%sm\t0\n' "$x" "$x" "$M50" "$x"; done
  printf 'nmax50\tnative\t%s\t50pct\t-Xmx%sm -Xms%sm\t0\n' "$M50" "$M50" "$M50"
  # 2026-10-24: the y* (-Xmn) arms were removed before stage A ran: -Xmn has no effect on the native eden (check in
  #   ~/build-scratch/xmn-check: 200k inserts, eden 48 MB and 158 GCs with defaults AND with -Xmn512m, 192 MB and 44 GCs with -Xms512m).
  printf 'jdef\tjvm\t%s\t50pct\t-Xmx%sm -Xms%sm\t0\n' "$MS64" "$M50" "$MS64"
  printf 'jmax50\tjvm\t%s\t50pct\t-Xmx%sm -Xms%sm\t0\n' "$M50" "$M50" "$M50"; } > "$D/arms.tsv"
echo "M50 ${M50}m; JVM_PKG $JVM_PKG; cpus $CPUS; $(uname -r); $(grep -m1 'model name' /proc/cpuinfo); large $LARGE_ND/$LARGE_NV/$LARGE_NE; started $(date '+%F %T')" > "$D/run-info.txt"
tail -n +2 "$D/arms.tsv" | while IFS=$'\t' read -r name be xms mx args xmn; do
  case " ${ARMS_RUN:-$name} " in *" $name "*) ;; *) continue;; esac
  fl=$NATIVE_FLAGS; [ "$be" = jvm ] && fl=$JVM_FLAGS
  for wl in ${WORKLOADS_RUN:-$WORKLOADS}; do
    f=$D/$name.$wl.txt; grep -a -q '^GCSUM ' "$f" 2> /dev/null && continue
    echo "$(date +%T) stage A: $name $wl"
    ISOLATE_OVERRIDE="$args" BACKEND=$([ "$be" = jvm ] && echo jvm || echo native) SIDE_FLAGS="$fl" SIDE_LOG="$WORK0/side-logs/stage-a/$name.$wl.log" CPUS=$CPUS GATE=0 "$H/run_one.sh" "$name" "$wl" side > "$f.tmp" 2>&1 < /dev/null
    mv "$f.tmp" "$f"
  done
done
echo "$(date '+%F %T') stage A runs finished" >> "$D/run-info.txt"; echo STAGE-A-DONE
