# Sourced by run.sh, smoke.sh and jars_ci.sh (2026-11-12). Not run on its own. End-to-end verification of ArcadeData/arcadedb PR 11540 (fixes #11539), see README.md.
# Needs HERE (the folder of the calling script) set by the caller.
B=$HOME/build-scratch
W=${W:-$B/export-compression-pr11540}                  # scratch: databases, classes, kept export files (regenerable, deleted per cell); results go to the folder of the scripts
# The ONLY place the shas are written (besides PINS and README.md); set_head.sh edits HEAD10 and HEAD_FULL (and BASE10, BASE_FULL). Head history 2026-11-12: cf84857cf0, 5453abcdfa, 9ae3048cef (flush() review round), then 692de48d1a (a test only).
HEAD10=692de48d1a
BASE10=880f3352ac
HEAD_FULL=692de48d1aca487ea9f74ac5c9baabcf0aabc343   # the PR head (branch fix/11539-export-compression of ArcadeData/arcadedb)
BASE_FULL=880f3352acc49cb2d6ed08594d9f87a69f3c3dcf   # the merge base of the head with main: the same tree without the PR, the control
LIB_head=$B/jars-$HEAD10/arcadedb-lib
LIB_base=$B/jars-$BASE10/arcadedb-lib
JDKBASE=$B/exact-scan-micro-20261106                  # Temurin 21.0.12 and 25.0.5 trees (jdk21, jdk25), the JDKs of export-compression-java-20261112
JDK21=$JDKBASE/jdk21
JDK25=$JDKBASE/jdk25
EARLIER=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/export-compression-java-20261112/results   # projections (rule P) are read from here
UV=${UV:-~/.local/bin/uv}
CPUS=${CPUS:-12-15}
REPS=${REPS:-3}

die() { echo "$(basename "$0"): $*" >&2; exit 3; }

# every library must be the one of its commit (BUILD-INFO.txt names it), with the engine, integration and gremlin jars in it
need_libs() {
  local arm full s10
  for arm in head base; do
    if [ "$arm" = head ]; then s10=$HEAD10; full=$HEAD_FULL; else s10=$BASE10; full=$BASE_FULL; fi
    [ -d "$B/jars-$s10/arcadedb-lib" ] || { echo "no library for $arm ($s10): run jars_ci.sh first" >&2; return 2; }
    grep -q "$full" "$B/jars-$s10/BUILD-INFO.txt" 2> /dev/null || { echo "BUILD-INFO of $arm does not name $full" >&2; return 2; }
    ls "$B/jars-$s10/arcadedb-lib"/arcadedb-engine-*.jar > /dev/null 2>&1 || { echo "no engine jar for $arm" >&2; return 2; }
    ls "$B/jars-$s10/arcadedb-lib"/arcadedb-integration-*.jar > /dev/null 2>&1 || { echo "no integration jar for $arm" >&2; return 2; }
    ls "$B/jars-$s10/arcadedb-lib"/arcadedb-gremlin-*.jar > /dev/null 2>&1 || { echo "no gremlin jar for $arm (graphml and graphson cases need it)" >&2; return 2; }
  done
  unzip -l "$LIB_head"/arcadedb-integration-*.jar | grep -q 'misc/ParallelGzipOutputStream.class' || { echo "the head's integration jar has no ParallelGzipOutputStream" >&2; return 2; }
  if unzip -l "$LIB_base"/arcadedb-integration-*.jar | grep -q 'misc/ParallelGzipOutputStream.class'; then echo "the base's integration jar already has ParallelGzipOutputStream: not the base of the PR" >&2; return 2; fi
  test -x "$JDK25/bin/java" && test -x "$JDK25/bin/javac" || { echo "JDK 25 tree missing" >&2; return 2; }
  test -x "$JDK21/bin/java" && test -x "$JDK21/bin/javac" || { echo "JDK 21 tree missing" >&2; return 2; }
  [ "$(df --output=avail -BG "$B" | tail -1 | tr -dc 0-9)" -ge 15 ] || { echo "less than 15 GB free on $B" >&2; return 2; }
}

jdk_home() { case $1 in 21) printf '%s' "$JDK21" ;; 25) printf '%s' "$JDK25" ;; *) die "no such jdk $1" ;; esac; }
lib_of() { if [ "$1" = head ]; then printf '%s' "$LIB_head"; else printf '%s' "$LIB_base"; fi; }

# Bytecode level 21 so both JDKs run the same classes. The cell harness and the probe use only API both engines have, so they are compiled once, against the BASE jars
# (the head's setters are called by reflection or through the settings map); StreamDiff needs the head's ParallelGzipOutputStream, so it is compiled against the HEAD jars.
# The jars are listed (a module main class does not expand a lib/* wildcard).
compile_all() {
  local cpb cph jc
  jc="$JDK21/bin/javac"
  cpb=$(ls "$LIB_base"/*.jar | paste -sd:)
  cph=$(ls "$LIB_head"/*.jar | paste -sd:)
  case $W in "$B"/export-compression-pr11540*) ;; *) die "bad scratch dir $W" ;; esac
  rm -rf "${W:?}/cls" "${W:?}/cls-stream" && mkdir -p "$W/cls" "$W/cls-stream" || die "cannot make class dirs"
  nice -n 19 "$jc" --release 21 -nowarn -Xlint:none -cp "$cpb" -d "$W/cls" "$HERE/src/ExportCompression11540.java" "$HERE/src/SettingsProbe.java" || die "compile of the cell harness and the probe failed"
  nice -n 19 "$jc" --release 21 -nowarn -Xlint:none -cp "$cph" -d "$W/cls-stream" "$HERE/src/StreamDiff.java" || die "compile of StreamDiff failed"
}

# jvm_run JDK ENGINE HEAP CLASSDIR MAIN ARGS...: one JVM, niced and pinned to $CPUS (the queue's quiet_build sets the cpuset too); stdout and stderr go where the caller sends them
jvm_run() {
  local jdk=$1 eng=$2 heap=$3 cls=$4 main=$5 home
  shift 5
  home=$(jdk_home "$jdk")
  # JVM_CWD: the working directory of the JVM (the probe needs one: the SQL statement writes below ./exports of it)
  ( cd "${JVM_CWD:-$PWD}" && nice -n 19 taskset -c "$CPUS" "$home/bin/java" -Xms512m -Xmx"$heap" -XX:+UseG1GC --enable-native-access=ALL-UNNAMED -Djava.io.tmpdir="$W/tmp" \
    -cp "$W/$cls:$(lib_of "$eng")/*" "$main" "$@" )
}

# env_header JDK: what ran, for raw/env-jdkJ.txt
env_header() {
  local jd first arm l
  jd=$(jdk_home "$1")
  first=$(awk '/^Cpus_allowed_list/{print $2}' /proc/self/status | sed 's/[-,].*//')
  echo "date: $(date -Is)"
  echo "uname: $(uname -a)"
  echo "cpus_allowed: $(awk '/^Cpus_allowed_list/{print $2}' /proc/self/status) pinned: $CPUS nproc: $(nproc)"
  echo "cpu_model: $(awk -F': ' -v c="$first" '/^processor/{p=($2==c)} p&&/^model name/{print $2; exit}' /proc/cpuinfo)"
  echo "governor: $(cat /sys/devices/system/cpu/cpu"${first}"/cpufreq/scaling_governor 2> /dev/null || echo unknown) no_turbo: $(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2> /dev/null || echo unknown)"
  echo "mem_total_kib: $(awk '/^MemTotal/{print $2}' /proc/meminfo) mem_available_kib: $(awk '/^MemAvailable/{print $2}' /proc/meminfo)"
  echo "jdk$1: $(grep -E '^(JAVA_VERSION|IMPLEMENTOR)=' "$jd/release" | tr '\n' ' ')"
  for arm in head base; do
    l=$(lib_of "$arm")
    echo "arm $arm: $(grep -m1 '^commit' "$(dirname "$l")/BUILD-INFO.txt")"
    echo "arm $arm engine jar sha256: $(sha256sum "$l"/arcadedb-engine-*.jar)"
    echo "arm $arm integration jar sha256: $(sha256sum "$l"/arcadedb-integration-*.jar)"
  done
  echo "load: $(cat /proc/loadavg)"
  echo "sources sha256:"; (cd "$HERE" && sha256sum src/*.java verify_gz.py summarize.py)
}
