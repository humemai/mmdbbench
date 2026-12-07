# Sourced by run.sh, smoke.sh and crash_probe.sh (2026-11-12). Not run on its own. PR 11521 pre-verification, see README.md.
B=$HOME/build-scratch
W=${W:-$B/ddl-pr11521}                       # scratch: databases, classes, traces (regenerable); results go to the folder of the scripts
# The ONLY place the PR head sha is written (besides PINS and README.md); set_head.sh edits it. 2026-11-12 02:30 KST: lvca pushed twice
# (af4a15c26c, c93f65b8b2, 3e15726aca); the verification is of 3e15726aca.
HEAD10=064dee386b
BASE10=77dc93d5b3
HEAD_FULL=064dee386b70c1b9a4b87a3d5164bde7ff389d97      # the PR head
BASE_FULL=77dc93d5b3ef595bca172b51274b4b0c3938ca37      # its merge base with main = the parent of the first commit of the PR
LIB_head=$B/jars-$HEAD10/arcadedb-lib
LIB_base=$B/jars-$BASE10/arcadedb-lib
JDK25=/usr/lib/jvm/java-25-openjdk-amd64                 # Ubuntu OpenJDK, the laptop default
JDK21=$B/adb-ddl/jdk21                                   # Eclipse Temurin 21, extracted from the eclipse-temurin:21-jre image for ddl-floor-26111
UV=${UV:-~/.local/bin/uv}

# every library must be the one of its commit (BUILD-INFO.txt names it), with an engine jar in it
need_libs() {
  local arm full s10
  for arm in head base; do
    if [ "$arm" = head ]; then s10=$HEAD10; full=$HEAD_FULL; else s10=$BASE10; full=$BASE_FULL; fi
    [ -d "$B/jars-$s10/arcadedb-lib" ] || { echo "no library for $arm ($s10): run jars_ci.sh first" >&2; return 2; }
    grep -q "$full" "$B/jars-$s10/BUILD-INFO.txt" 2> /dev/null || { echo "BUILD-INFO of $arm does not name $full" >&2; return 2; }
    ls "$B/jars-$s10/arcadedb-lib"/arcadedb-engine-*.jar > /dev/null 2>&1 || { echo "no engine jar for $arm" >&2; return 2; }
  done
  test -x "$JDK25/bin/java" || { echo "JDK 25 missing" >&2; return 2; }
  test -x "$JDK21/bin/java" || { echo "JDK 21 missing" >&2; return 2; }
}

# the Java compiler, started as a module main class, does not expand a lib/* wildcard: list the jars; bytecode level 21 so both JDKs run the same classes
compile_all() {
  local CP
  CP=$(ls "$LIB_base"/*.jar | paste -sd:)
  mkdir -p "$W/cls"
  "$JDK25/bin/java" -m jdk.compiler/com.sun.tools.javac.Main -source 21 -target 21 -Xlint:-options -nowarn -cp "$CP" -d "$W/cls" \
    "$HERE/DdlFloor.java" "$HERE/CrashProbe.java"
}

# jflags JDK_HOME LABEL XMX -> the array FL
FL=()
jflags() {
  local home=$1 label=$2 xmx=${3:-2g} mods
  FL=("-Xmx$xmx" "-Djava.io.tmpdir=$W/tmp" --enable-native-access=ALL-UNNAMED)
  mods=$("$home/bin/java" --list-modules)
  case "$mods" in *jdk.incubator.vector*) FL+=(--add-modules=jdk.incubator.vector) ;; esac
  case "$label" in jdk25) FL+=(-XX:+UseCompactObjectHeaders) ;; esac
  return 0
}

jhome_of() { if [ "$1" = 21 ]; then printf '%s' "$JDK21"; else printf '%s' "$JDK25"; fi; }
lib_of() { if [ "$1" = head ]; then printf '%s' "$LIB_head"; else printf '%s' "$LIB_base"; fi; }
