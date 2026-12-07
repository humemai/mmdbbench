#!/usr/bin/env bash
# buildmem.sh FIRST LAST: the build-memory phase. For rep FIRST..LAST: the four ArcadeDB arms (NONE INT8 BINARY PRODUCT) are built from the same 1M SIFT records on the same machine, one build at a time, UNTIMED (no pairing, no timing claim),
# in a memory-capped container (BM_CAP 16g, heap BM_HEAP 4g, cores BM_CPUS 2,4,6,8, the build settings of build_index.py), then the two jvector-DIRECT arms (PQ, NVQ: JvBuildMem.java, same cap/heap/cores, same vectors and graph parameters).
# Order rotates by rep (ArcadeDB arms: cyclic shift by rep-1; jvector arms: PQ first on odd reps). Each build is watched by memwatch.py (RSS of the process tree and the cgroup every second, memory.peak) and the JVM writes a GC log (-Xlog:gc, uptime);
# build_index.py / JvBuildMem print PHASE lines (epoch + JVM uptime) so score_buildmem.py can cut the windows. Resumable per run ($OUTD/ARM.REP.done). The databases are deleted after each run (the matrix uses pq-speed's NONE/PRODUCT and build-extra's INT8/BINARY).
# Exit 75 when a stop is requested (abort file, skip file, deadline), so the driver ends cleanly.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
FIRST=${1:?}; LAST=${2:?}; OUTD=$RES/BUILDMEM; JARS=$SC/jars; BM_CPUS=${BM_CPUS:-2,4,6,8}; BM_CAP=${BM_CAP:-16g}; BM_HEAP=${BM_HEAP:-4g}
mkdir -p "$OUTD" "$JARS" "$RUNS"
JCP=; for j in jvector-4.0.1 agrona-1.20.0 slf4j-api-2.0.20 slf4j-jdk14-2.0.20 commons-math3-3.6.1 lz4-java-1.12.0; do JCP="$JCP:/jars/$j.jar"; done; JCP=${JCP#:}
if [ ! -e "$JARS/jvector-4.0.1.jar" ]; then   # the engine's own jars, from the wheel under test
  python3 -I -c 'import sys,zipfile,os; z=zipfile.ZipFile(sys.argv[1])
for n in z.namelist():
    b=os.path.basename(n)
    if "/jars/" in n and b.endswith(".jar") and b.split("-")[0] in ("jvector","agrona","slf4j","commons","lz4"): open(os.path.join(sys.argv[2],b),"wb").write(z.read(n))' "$WHEEL" "$JARS" || exit 1
fi
cont() { CAP=$BM_CAP HEAP=$BM_HEAP CPUS=$BM_CPUS NAME=$NMP-bm-$$ DBDIR=$W QDIR=$QDIR DATA=$DATA OUTD=$OUTD JARS=$JARS "$H/pycb.sh" "$@"; }
if [ ! -e "$OUTD/classes/JvBuildMem.class" ]; then
  PYC_RAW=1 CAP=2g HEAP=512m CPUS=$BM_CPUS NAME=$NMP-bm-javac-$$ DBDIR=$RUNS QDIR=$QDIR DATA=$DATA OUTD=$OUTD JARS=$JARS "$H/pycb.sh" javac -nowarn -cp "$JCP" -d /out/classes /src/JvBuildMem.java || exit 1
fi
one() { local arm=$1 r=$2 F=$OUTD/$1.$2 rc=0
  [ -e "$F.done" ] && return 0
  stop_requested && return 75
  pq_pre; W=$RUNS/bm-$arm-$r; rm -rf "$W"; mkdir -p "$W"; rm -f "$F".*
  case $arm in
    PQ|NVQ) ARCADEDB_JVM_ARGS= cont memwatch.py "/out/$arm.$r" -- java -Xmx$BM_HEAP -Xlog:gc:file=/out/$arm.$r.gc.log:uptime -cp "/out/classes:$JCP" JvBuildMem \
        --arm "$arm" --n "$N" --nq "$NQ" --data /data --q /q --gt /q/gt.npy --work /db 2>&1 | grep -a -E '^(PHASE|INFO|SIZE|RES|JV ok|MEMSUM)|Exception|Error' > "$F.log"; rc=${PIPESTATUS[0]} ;;
    *) PYC_RAW=0 ARCADEDB_JVM_ARGS="-Xlog:gc:file=/out/$arm.$r.gc.log:uptime" cont memwatch.py "/out/$arm.$r" -- python build_index.py --arm "$arm" --n "$N" --data /data --out /db/db 2>&1 \
        | grep -a -E '^(PHASE|INFO|FILES|BUILD ok|MEMSUM)|Traceback|Error|Exception' > "$F.log"; rc=${PIPESTATUS[0]} ;;
  esac
  rm -rf "$W"
  if [ $rc = 0 ] && grep -q -a -E '^(BUILD ok|JV ok)' "$F.log" && grep -q -a '^MEMSUM' "$F.log"; then date -u +%FT%TZ > "$F.done"; else echo "$(date +%T) build-mem $arm rep $r FAILED rc=$rc, see $F.log" >> "$RES/driver.log"; return 1; fi
  echo "$(date +%T) build-mem $arm rep $r: $(grep -a '^MEMSUM' "$F.log" | cut -c1-160)" >> "$RES/driver.log"; }
A4=(NONE INT8 BINARY PRODUCT)
for r in $(seq "$FIRST" "$LAST"); do
  for i in 0 1 2 3; do one "${A4[$(( (i + r - 1) % 4 ))]}" "$r"; rc=$?; [ $rc = 75 ] && exit 75; [ $rc = 0 ] || exit 1; done
  if [ $((r % 2)) = 1 ]; then J=(PQ NVQ); else J=(NVQ PQ); fi
  for a in "${J[@]}"; do one "$a" "$r"; rc=$?; [ $rc = 75 ] && exit 75; [ $rc = 0 ] || exit 1; done
done
python3 -I "$H/score_buildmem.py" "$RES" > "$RES/build-memory-on-mini.txt" 2>&1
exit 0
