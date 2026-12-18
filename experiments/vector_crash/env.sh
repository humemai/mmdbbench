# Sourced by prep.sh and run_all.sh: the pins, paths and sizes of the vector crash and concurrency study (README.md).
H=${H:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}
BASE=${BASE:-${XDG_CACHE_HOME:-$HOME/.cache}/mmdbbench-vector-crash}   # templates, class dirs, per-run database copies, markers: a disk path, not a RAM disk
# ENGINE PIN (the three values below change together at a re-pin; a re-pin is declared in README.md before any run): the released jars of the arcadedb-jvm wheel of ENGINE_VERSION, see fetch_jars.sh. The build stamp in SQL version() must start with ENGINE_BUILD (engineCheck in Common.java, CHECK FAIL ENGINE otherwise).
ENGINE_VERSION=${ENGINE_VERSION:-26.12.1}
ENGINE_JAR_SHA=${ENGINE_JAR_SHA:-6753b6aba1ed6b7db65a2a33504b9eabc40a92e141dcafe987ca8a400ccfb541}
ENGINE_BUILD=${ENGINE_BUILD:-c55540759ba455cde88f8232567779a6142e9984}
JARS=${JARS:-$BASE/jars}
ENGINE_JAR=$JARS/arcadedb-engine-$ENGINE_VERSION.jar
# JDKs 21 and 25: two JDK trees (Temurin), JDKBASE/jdk21 and JDKBASE/jdk25 (JDK 21.0.12 and 25.0.5 were used for the smoke).
JDKBASE=${JDKBASE:-$HOME/jdks}   # laptop: JDKBASE=$HOME/build-scratch/jdks
JDKS=${JDKS:-"25 21"}
CPUS=${CPUS:-$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)}   # untimed study: every java process of a stage is pinned to these cpus by taskset (default: the cpus this shell may use)
jdkdir() { echo "$JDKBASE/jdk$1"; }
# class path: the engine jar first, then every other non-shaded jar of the release lib directory (the shaded bolt, postgresw and redisw jars are not needed and are left out)
cp_of() { { echo "$ENGINE_JAR"; ls "$JARS"/*.jar | grep -v -e shaded -e 'arcadedb-engine-'; } | paste -sd: -; }
# JVM flags: the same set on both JDKs plus, on 25, (compact object headers, the unsafe-access flag that exists from JDK 23). G1 forced (a small cpuset would pick Serial).
jflags_of() { # jflags_of JDK HEAP
  local f="--add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Djava.awt.headless=true --add-opens=java.base/java.util.concurrent.atomic=ALL-UNNAMED --add-opens=java.base/java.nio.channels.spi=ALL-UNNAMED --add-opens=java.base/java.lang=ALL-UNNAMED -Darcadedb.polyglotEngineEnabled=false -XX:+UseG1GC -Xmx$2"
  [ "$1" = 25 ] && f="$f --sun-misc-unsafe-memory-access=allow -XX:+UseCompactObjectHeaders"
  echo "$f"
}
# study sizes (README): A = one template of N0 rows (dim 128); B = templates per size
A_N0=${A_N0:-5000}
B_SIZES=${B_SIZES:-"500 999 1000 1500 5000 20000 100000"}
LIGHT_SIZES=${LIGHT_SIZES:-"500 1000 20000"}
MANY_M=${MANY_M:-"1 4 16 64"}
A_KPS=${A_KPS:-"control insert aftercommit rebuild swap graphwrite reopen"}
A_ITERS=${A_ITERS:-20}
A_CONTROL_ITERS=${A_CONTROL_ITERS:-40}   # amendment A5: 40 control runs per JDK in the counted study A (the smoke sets its own); score.py reads the same default
B_REPS=${B_REPS:-3}
B_SECS=${B_SECS:-90}
B_CONTROL_SAMPLES=${B_CONTROL_SAMPLES:-1000}   # amendment A8: self-queries of the no-writer control per size and JDK (the cells sample up to 1,000 ids)
MANY_SECS=${MANY_SECS:-75}
HEAP_A=${HEAP_A:-1g}
HEAP_B=${HEAP_B:-2g}

# GATE: every stage (prep dry a b) ends with exactly ONE marker in $MK, <stage>.OK or <stage>.FAILED, whatever happens (a failed check, a refusal because the stage before it did not pass, a signal, an unexpected exit): a job runner that waits on `after=any:<stage>.OK,<stage>.FAILED`, so a stage that can write neither would stall the whole queue below it (what vcc-dry did on 2026-11-09: it refused with exit 3 and wrote nothing). gate_begin STAGE also deletes the markers of that stage and of every later stage (they belong to an older run).
MK=${MK:-$BASE/markers}; STAGES="prep dry a b"; gate_stage=""
gate_begin() {
  gate_stage=$1; mkdir -p "$MK"; local s seen=0
  for s in $STAGES; do [ "$s" = "$1" ] && seen=1; [ $seen = 1 ] && rm -f "$MK/$s.OK" "$MK/$s.FAILED"; done
  trap 'gate_exit $?' EXIT; trap 'exit 143' TERM INT HUP
}
gate_ok()   { rm -f "$MK/$gate_stage.FAILED"; echo "$gate_stage ok $(date -Is)${1:+ $1}" > "$MK/$gate_stage.OK"; }
gate_fail() { rm -f "$MK/$gate_stage.OK"; echo "$gate_stage FAILED: $1 $(date -Is)" > "$MK/$gate_stage.FAILED"; }
gate_exit() { [ -e "$MK/$gate_stage.OK" ] || [ -e "$MK/$gate_stage.FAILED" ] || gate_fail "exited with code $1 before writing a verdict"; }
