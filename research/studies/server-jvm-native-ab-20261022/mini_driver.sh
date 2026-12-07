#!/usr/bin/env bash
# REMOVE WHEN: the server-jvm-native-ab study is finished. mini_driver.sh: the JVM-server-image vs native-server-image study on a mini lane (README.md). Entry for lane_queue.sh (jobs.conf row in the README); not started by anything else.
# Phases: wait for the lanes calibration DONE (sleep loop) -> start rule (lane and lane 1 passed, else NOSTART) -> wait for a free lane / no stage at its alone gate -> images present + digests (pull on helper cores if missing; untimed)
# -> arms.txt (effective JVM flags of the image defaults) -> request-body cache -> ABBA rounds (A JVM defaults, B native, C JVM matched heap; round 0 dropped, ROUNDS 12, +2 until every figure has >= 10 clean pairs, cap MAXR 24)
# -> insub rounds (the IN / NOT IN statements over 30,000 rows, A/B only, cap INSUB_CAP_S, INSUB_ROUNDS+1 rounds) -> to_jsonl.py + score.py (tools/ab.py --noise). Markers in ~/ab-2610/out/<study>/: NOSTART or DONE (`rc=N date note`); driver.log, driver.pid, A|B|C.K.txt|.meta, fig-*.jsonl, figC-*.jsonl, ab.txt, abC.txt, summary.txt, noise-slice.jsonl.
# Cancel: `touch ~/ab-2610/conf/skip-$TAG` (before the start: NOSTART; running: stops after the current run) or `touch $OUT/abort`. Never edit this file while a driver runs (bash reads it as it goes).
set -u
. "$(dirname "$0")/mini_env.sh"
lane_begin                                            # waits; may exit (NOSTART)
export SRVAB_OWNER=$$
dk() { taskset -c "$AB_HELPERS" nice -n 10 docker "$@"; }
img_ok() { # img_ok REF DIGEST: present (else pulled on the helper cores) and its RepoDigests carry DIGEST
  dk image inspect "$1" > /dev/null 2>&1 || dk pull "$1" >> "$OUT/pull.log" 2>&1 || return 1
  [ -z "${2:-}" ] || dk image inspect -f '{{json .RepoDigests}}' "$1" 2> /dev/null | grep -q "${2#sha256:}"; }
img_ok "$REF_JVM" "${DIGEST_JVM:-}" && img_ok "$REF_NATIVE" "${DIGEST_NATIVE:-}" || { END_NOTE="image missing or its digest differs from version.conf (pull.log, arms.txt)"; exit 1; }
{ echo "study $STUDY tag $TAG version $VER lane $LANE CPUs $CPUS siblings ${SIBS:-none} helpers $AB_HELPERS; memory cap $MEM (+ --memory-swap); rounds $ROUNDS cap $MAXR; arm C $WITH_C; $(uname -r); $(grep -m1 'model name' /proc/cpuinfo)"
  echo "A JVM image  $REF_JVM   id $(dk image inspect -f '{{.Id}}' "$REF_JVM")   digests $(dk image inspect -f '{{json .RepoDigests}}' "$REF_JVM")"
  echo "B native img $REF_NATIVE   id $(dk image inspect -f '{{.Id}}' "$REF_NATIVE")   digests $(dk image inspect -f '{{json .RepoDigests}}' "$REF_NATIVE")"
  echo "docker: $(dk version -f '{{.Server.Version}}' 2>&1) storage $(dk info -f '{{.Driver}} cgroup {{.CgroupVersion}}' 2>&1)"
  echo "== JVM image defaults as the container sees them (container -m $MEM, cpuset $CPUS; the image's own ARCADEDB_OPTS_GC / ARCADEDB_OPTS_MEMORY)"
  docker run --rm --cpuset-cpus "$CPUS" -m "$MEM" --memory-swap "$MEM" --entrypoint sh "$REF_JVM" -c 'echo "ARCADEDB_OPTS_GC=$ARCADEDB_OPTS_GC ARCADEDB_OPTS_MEMORY=$ARCADEDB_OPTS_MEMORY"; java $ARCADEDB_OPTS_GC $ARCADEDB_OPTS_MEMORY -XX:+PrintFlagsFinal -version 2>&1 | grep -E " (MaxHeapSize|InitialHeapSize|ConcGCThreads|ParallelGCThreads|ActiveProcessorCount|UseZGC|UseG1GC|CICompilerCount) "' 2>&1
  echo "== native image: no heap flag is passed (image default); srvrun.py prints any heap line of the server log as INFO server_log:"; } > "$OUT/arms.txt" 2>&1
taskset -c "$AB_HELPERS" nice -n 10 python3 -I "$H/srvrun.py" --build-cache >> "$OUT/driver.log" 2>&1 || { END_NOTE="request-body cache build failed (driver.log)"; exit 1; }
set_cxmx() { # arm C's heap = the native arm's peak RSS of its first good run (ceil to 32 MiB), written once to $OUT/c_xmx_mb
  [ "${WITH_C:-1}" = 1 ] && [ ! -s "$OUT/c_xmx_mb" ] || return 0
  local f p; for f in "$OUT"/B.*.txt; do [ -e "$f" ] || continue; p=$(awk '/^RESULT peak_rss_mib/{print $3}' "$f"); [ -n "$p" ] && break; done
  [ -n "${p:-}" ] && python3 -I -c 'import math,sys; print(int(math.ceil(float(sys.argv[1]) / 32) * 32))' "$p" > "$OUT/c_xmx_mb" && echo "$(date -Is) arm C: -Xmx$(cat "$OUT/c_xmx_mb")m (native peak RSS $p MiB)" >> "$OUT/driver.log"; return 0; }
cpair() { [ "${WITH_C:-1}" = 1 ] || return 0; set_cxmx; [ -s "$OUT/c_xmx_mb" ] && lane_one C C "$1"; return 0; }
round0_ok() { local l; for l in A B C; do [ "$l" = C ] && [ ! -s "$OUT/C.0.txt" ] && continue; [ "$(grep -a -c 'CHECK ok' "$OUT/$l.0.txt" 2>/dev/null)" = "$N_CHECKS" ] || return 1; done; }
pair() { local k=$1; if [ $((k % 2)) = 0 ]; then lane_one A A "$k"; lane_one B B "$k"; cpair "$k"; else cpair "$k"; lane_one B B "$k"; lane_one A A "$k"; fi; }   # A B C | C B A: B in the middle, A-B and C-B each ABBA
insub_pair() { local k=$1; if [ $((k % 2)) = 0 ]; then lane_one X A:insub "$k"; lane_one Y B:insub "$k"; else lane_one Y B:insub "$k"; lane_one X A:insub "$k"; fi; }   # separate rounds, A/B only: X = JVM defaults, Y = native
lane_rounds pair; rc=$?
if [ "$rc" = 0 ] && [ -z "${STOP:-}" ] && [ "${INSUB_ROUNDS:-9}" -ge 1 ]; then   # the two IN / NOT IN statements (README "insub"): own rounds, so a capped statement cannot lengthen or disturb a main run
  for k in $(seq 0 "$INSUB_ROUNDS"); do insub_pair "$k"; [ -n "${STOP:-}" ] && break; done
  END_NOTE="$END_NOTE; insub rounds 0..$INSUB_ROUNDS (cap ${INSUB_CAP_S} s)"; lane_analyse
fi
exit $rc
