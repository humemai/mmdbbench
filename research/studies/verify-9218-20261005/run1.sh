#!/usr/bin/env bash
# run1.sh CLASS LIBTAG JDK OUT [args...]: one JVM of src/CLASS.java on E cores 4-5 (container -m 4g --memory-swap 4g,
# -Xms2g -Xmx2g), LIBTAG before (CI jars of 422a5f6e9c) or after (CI jars of the #9218 merge 1addb51950), JDK 25 (with
# -XX:+UseCompactObjectHeaders) or 21. EXTRA_JOPT is appended to the JVM flags (DmlPlan: -Darcadedb.txWalFlush=0, as filed).
# The first program argument is the database path /db/<name> on a real filesystem (~/hunt-work/verify-9218/db, ext4), then
# the given args. Writes the whole program output to OUT plus, per run:
#   GATE    memgate.py 4 before the container (MemAvailable - 4 GiB >= 8 GiB, and minus running containers' headroom >= 4 GiB)
#   COND    before/after: power profile, cpuinfo_avg_freq of cpu4/cpu5, load, package temp, throttle counters, host memory
#           pressure (some total us), pswpin, MemAvailable, CLOCK_BOOTTIME - CLOCK_MONOTONIC (sleep detector)
#   FOREIGN every other running container and its cpuset, at the start and the end
#   FREQ    cpu4/cpu5 cpuinfo_avg_freq sampled every second while the container runs (mean/min/max), package temp max
#   CGMEM   the container's own memory.pressure before and after the JVM
#   VERDICT ok / void (sleep > 1 s) / dirty (container memory stall, host swap-in > 1000 pages, profile not balanced)
#           / failed (non-zero exit)
set -uo pipefail
H=$(dirname "$(readlink -f "$0")"); W=~/hunt-work/verify-9218
CLASS=$1; LT=$2; JDK=$3; OUT=$4; shift 4
case $LT in
  before) LD=~/hunt-work/drafts-rerun/lib-422a5f6e9c ;;
  after) LD=$BUILD_SCRATCH/lib-1addb51950 ;;
  *) echo "bad LIBTAG $LT"; exit 2 ;;
esac
ls "$LD" | grep -q ha-raft && { echo "REFUSING: ha-raft jar in $LD"; exit 2; }
mkdir -p "$W/db" "$W/cls-$CLASS-$LT" "$(dirname "$OUT")"
gate() {
  local t0; t0=$(date +%s)
  while ! G=$(python3 "$H/memgate.py" 4); do
    echo "GATE-WAIT $(date -u +%FT%TZ) $G" >> "$H/out/gate.log"
    [ $(( $(date +%s) - t0 )) -ge 2700 ] && { echo "GATE gave up after 45 min: $G"; return 1; }
    sleep 60
  done
  echo "GATE $(date -u +%FT%TZ) $G"
}
if [ ! -f "$W/cls-$CLASS-$LT/$CLASS.class" ] || [ "$H/src/$CLASS.java" -nt "$W/cls-$CLASS-$LT/$CLASS.class" ]; then
  gate > /dev/null || exit 3
  docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 4-5 -m 1g --memory-swap 1g -e HOME=/w -v "$H/src":/src:ro \
    -v "$LD":/alib:ro -v "$W/cls-$CLASS-$LT":/cls eclipse-temurin:21-jdk \
    javac -nowarn -cp '/alib/*' -d /cls /src/$CLASS.java 2>&1 | grep -v '^Note' || true
fi
cond() {
  local tz; tz=$(for z in /sys/class/thermal/thermal_zone*; do [ "$(cat $z/type)" = x86_pkg_temp ] && cat $z/temp; done; true)
  echo "COND $1 $(date -u +%FT%TZ) profile=$(powerprofilesctl get) freq4=$(cat /sys/devices/system/cpu/cpu4/cpufreq/cpuinfo_avg_freq) freq5=$(cat /sys/devices/system/cpu/cpu5/cpufreq/cpuinfo_avg_freq) load=$(cut -d' ' -f1-3 /proc/loadavg | tr ' ' ,) pkgC=$((tz/1000)) core_thr4=$(cat /sys/devices/system/cpu/cpu4/thermal_throttle/core_throttle_count) core_thr5=$(cat /sys/devices/system/cpu/cpu5/thermal_throttle/core_throttle_count) pkg_thr4=$(cat /sys/devices/system/cpu/cpu4/thermal_throttle/package_throttle_count) pkg_thr5=$(cat /sys/devices/system/cpu/cpu5/thermal_throttle/package_throttle_count) host_mem_some_us=$(awk '/^some/{split($5,a,"=");print a[2]}' /proc/pressure/memory) pswpin=$(awk '/^pswpin/{print $2}' /proc/vmstat) memavail_mb=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo) sleep_offset=$(python3 -c 'import time;print("%.3f" % (time.clock_gettime(time.CLOCK_BOOTTIME)-time.monotonic()))')"
}
foreign() { for n in $(docker ps --format '{{.Names}}'); do printf "%s@%s " "$n" "$(docker inspect --format '{{.HostConfig.CpusetCpus}}' "$n" 2>/dev/null)"; done; }
JOPT="-Xms2g -Xmx2g --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED ${EXTRA_JOPT:-}"
[ "$JDK" = 25 ] && JOPT="$JOPT -XX:+UseCompactObjectHeaders"
NAME=v9218-$CLASS-$LT-jdk$JDK-$$
{
  gate || exit 3
  echo "== $(date -u +%FT%TZ) $NAME class=$CLASS lib=$LT($LD) engine=$(unzip -p $LD/arcadedb-engine-*.jar com/arcadedb/arcadedb.properties | grep buildNumber | tr -d ' ') jdk=$JDK jopt=[$JOPT] args=[$*] cpuset=4-5 mem=4g"
  echo "FOREIGN start=[$(foreign)]"
  cond before
} > "$OUT" 2>&1 || { cat "$OUT"; exit 3; }
TZP=$(for z in /sys/class/thermal/thermal_zone*; do [ "$(cat $z/type)" = x86_pkg_temp ] && echo $z; done | head -1)
FQ=$(mktemp "$W/freq-XXXXXX")
( while :; do echo "$(cat /sys/devices/system/cpu/cpu4/cpufreq/cpuinfo_avg_freq) $(cat /sys/devices/system/cpu/cpu5/cpufreq/cpuinfo_avg_freq) $(cat $TZP/temp)" >> "$FQ"; sleep 1; done ) &
SP=$!
rm -rf "$W/db/$NAME"
T0=$(date +%s.%N)
docker run --rm --name "$NAME" --user "$(id -u):$(id -g)" --cpuset-cpus 4-5 -m 4g --memory-swap 4g -e HOME=/w -e TZ=UTC -w /db \
  -v "$LD":/alib:ro -v "$W/cls-$CLASS-$LT":/cls:ro -v "$W/db":/db eclipse-temurin:$JDK-jdk \
  sh -c "echo CGMEM before \$(cat /sys/fs/cgroup/memory.pressure | tr '\n' ' '); java $JOPT -cp '/alib/*:/cls' $CLASS /db/$NAME $*; rc=\$?; echo CGMEM after \$(cat /sys/fs/cgroup/memory.pressure | tr '\n' ' '); echo EXIT \$rc" >> "$OUT" 2>&1
T1=$(date +%s.%N)
kill $SP 2>/dev/null; wait $SP 2>/dev/null
{
  awk '{a+=$1; b+=$2; n++; if(n==1||$1<a0)a0=$1; if($1>a1)a1=$1; if(n==1||$2<b0)b0=$2; if($2>b1)b1=$2; if($3>t)t=$3} END{printf "FREQ cpuinfo_avg_freq MHz over %d samples (1 s): cpu4 mean %.0f min %.0f max %.0f, cpu5 mean %.0f min %.0f max %.0f, pair mean %.0f; pkg temp max %.0f C\n", n, a/n/1000, a0/1000, a1/1000, b/n/1000, b0/1000, b1/1000, (a+b)/2/n/1000, t/1000}' "$FQ"
  echo "WALL $(python3 -c "print('%.2f' % ($T1 - $T0))") s"
  cond after
  echo "FOREIGN end=[$(foreign)]"
} >> "$OUT" 2>&1
rm -f "$FQ"; rm -rf "$W/db/$NAME"
python3 - "$OUT" >> "$OUT" <<'EOF'
import re, sys
t = open(sys.argv[1]).read()
c = {k: dict(kv.split("=", 1) for kv in re.search(rf"^COND {k} \S+ (.*)$", t, re.M)[1].split()) for k in ("before", "after")}
why = []
sl = float(c["after"]["sleep_offset"]) - float(c["before"]["sleep_offset"])
if sl > 1.0: why.append(f"sleep {sl:.3f}s")
ex = re.search(r"^EXIT (\d+)", t, re.M)
cg = re.findall(r"^CGMEM (before|after) some avg10=\S+ avg60=\S+ avg300=\S+ total=(\d+)", t, re.M)
cgd = int(cg[1][1]) - int(cg[0][1]) if len(cg) == 2 else None
swp = int(c["after"]["pswpin"]) - int(c["before"]["pswpin"])
hm = int(c["after"]["host_mem_some_us"]) - int(c["before"]["host_mem_some_us"])
wall = float(re.search(r"^WALL ([\d.]+)", t, re.M)[1])
verdict = "ok"
if why: verdict = "void"
elif not ex or ex[1] != "0": verdict = "failed"
else:
    # the material rule of quiet-window-20261004/classify.py (HUNT-PLAN 1b): own stall > 1 ms, host stall > max(1 ms,
    # 0.01% of wall), host swap-in > 1,000 pages, or a power profile other than balanced
    if (cgd or 0) > 1000: why.append(f"own_stall_us={cgd}")
    if hm > max(1000, wall * 1e6 * 1e-4): why.append(f"host_stall_us={hm}")
    if swp > 1000: why.append(f"pswpin={swp}")
    if c["before"]["profile"] != "balanced" or c["after"]["profile"] != "balanced": why.append("profile")
    if why: verdict = "dirty"
print(f"VERDICT {verdict} sleep_delta={sl:.3f} container_mem_stall_us={cgd} host_mem_stall_us={hm} pswpin={swp} exit={ex[1] if ex else None} {' '.join(why)}")
EOF
tail -1 "$OUT"
