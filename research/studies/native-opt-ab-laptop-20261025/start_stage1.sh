#!/usr/bin/env bash
# start_stage1.sh: stage 1 of the native-opt study = build the new images one at a time and smoke-test them, once the laptop timed queue has finished the two studies that decide what ships (native-columnar-ab, then
# native-commitsize-ab): the builds are heavy (quiet_build would pause their timed rounds). Gives up after 72 h without the second marker. Builds, in this order: B (-O3 compat), then D (-O3 v3) unless B is a NOOP, C (-O2 v3),
# Z (the local rebuild of the shipped recipe = the A/A control). Each build: quiet_build NEED_GB=13 JOB_MEM_GB=14 HEAVY_CPUS=8-15 (build_arm.sh: build + smoke). A finished arm (img/<ARM>/build.done) is skipped, so a rerun resumes.
# Last step (only when every needed image is built and smoked): prep.sh (unzips the shipped wheel, pins every image's sha256 in img/IMAGES.sha256, writes img/READY) and REMOVES the queue's skip file, which is what lets the night queue
# start the timed study (queue line `native-opt-ab-laptop-20261025 OUT=ab`, appended with the skip file already in place).
# Launch: setsid nohup bash start_stage1.sh > start-stage1.out 2>&1 < /dev/null &   Ends with STAGE1-DONE rc=N in start-stage1.out (rc 0 = the skip file is gone).
# REMOVE WHEN: the native-opt-ab-laptop study is finished.
A=$(cd "$(dirname "$0")" && pwd); H=$A; . "$A/env.sh" || exit 1; Q=$A/../laptop-night-queue-20261022; STATE=$Q/state
end=$(( $(date +%s) + 72*3600 ))
for m in native-columnar-ab-laptop-20261025@ab.DONE native-commitsize-ab-laptop-20261025@ab.DONE; do
  until [ -e "$STATE/$m" ]; do
    [ "$(date +%s)" -lt "$end" ] || { echo "$(date -Is) gave up waiting for $m"; echo "$(date -Is) STAGE1-DONE rc=1"; exit 1; }
    sleep 300
  done
  echo "$(date -Is) $m present"
done
cd "$A" || exit 1; mkdir -p "$IMG"; rc=0
for arm in B D C Z; do
  if [ "$arm" = D ] && [ -e "$IMG/B/NOOP" ]; then echo "$(date -Is) D skipped: -O3 is a no-op on this toolchain (B/NOOP), D would equal C"; echo "same as C" > "$IMG/D/NOOP" 2> /dev/null || { mkdir -p "$IMG/D"; echo "same as C" > "$IMG/D/NOOP"; }; continue; fi
  [ -s "$IMG/$arm/build.done" ] && { echo "$(date -Is) $arm already built"; continue; }
  echo "$(date -Is) building $arm ($(arm_flags "$arm"))"
  NEED_GB=13 JOB_MEM_GB=14 HEAVY_CPUS=8-15 bash ../../tools/quiet_build.sh bash "$A/build_arm.sh" "$arm" >> "$A/build-$arm.out" 2>&1 < /dev/null; r=$?
  echo "$(date -Is) $arm rc=$r: $(tail -n 1 "$A/build-$arm.out")"; [ $r = 0 ] || rc=1
done
if [ $rc = 0 ]; then
  bash "$A/prep.sh" && touch "$IMG/READY" && rm -f "$Q/skip/native-opt-ab-laptop-20261025@ab" && echo "$(date -Is) images ready, skip file removed: the night queue may start the timed study" || rc=1
fi
{ printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' arm flags build_s size_bytes sha256 opt_level smoke
  for arm in A B C D Z; do f=$IMG/$arm/info.txt; [ -s "$f" ] || { [ -e "$IMG/$arm/NOOP" ] && printf '%s\tNOOP\n' "$arm"; continue; }
    g() { sed -n "s/^$1=//p" "$f" | head -1; }; printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$arm" "$(g flags)" "$(g build_s)" "$(g size_bytes)" "$(g sha256)" "$(g opt_level)" "$(g smoke | cut -c1-60)"; done; } > "$A/stage1-builds.tsv"
cat "$A/stage1-builds.tsv"
echo "$(date -Is) STAGE1-DONE rc=$rc"
