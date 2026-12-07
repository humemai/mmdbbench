# Sourced by run.sh, smoke.sh and jars_ci.sh (2026-11-12). Not run on its own. Verification of ArcadeData/arcadedb#11367 on the merge commit of PR 11441, see README.md.
# Needs HERE (the folder of the calling script) set by the caller.
B=$HOME/build-scratch
W=${W:-$B/import-quoted-settings}                    # scratch: databases, classes (regenerable); results go to the folder of the scripts
# The ONLY place the two shas are written (besides PINS and README.md).
FIX10=4dc44565cf
PRE10=6b40050f7d
FIX_FULL=4dc44565cfcad130e962265e536b157efe8ef157    # fix(#11367) (#11441), the squash merge commit on main, 2026-11-11 19:30:36Z: the verified commit
PRE_FULL=6b40050f7d3b7dd14944f0a0a560a76b4c30a370    # its parent on main: the control, the same tree without the PR
LIB_fix=$B/jars-$FIX10/arcadedb-lib
LIB_pre=$B/jars-$PRE10/arcadedb-lib
JDK25=/usr/lib/jvm/java-25-openjdk-amd64             # Ubuntu OpenJDK, the laptop default
JDK21=$B/adb-ddl/jdk21                               # Eclipse Temurin 21, extracted from the eclipse-temurin:21-jre image for ddl-floor-26111
UV=${UV:-~/.local/bin/uv}

# every library must be the one of its commit (BUILD-INFO.txt names it), with the engine and the integration jar in it
need_libs() {
  local arm full s10
  for arm in fix pre; do
    if [ "$arm" = fix ]; then s10=$FIX10; full=$FIX_FULL; else s10=$PRE10; full=$PRE_FULL; fi
    [ -d "$B/jars-$s10/arcadedb-lib" ] || { echo "no library for $arm ($s10): run jars_ci.sh first" >&2; return 2; }
    grep -q "$full" "$B/jars-$s10/BUILD-INFO.txt" 2> /dev/null || { echo "BUILD-INFO of $arm does not name $full" >&2; return 2; }
    ls "$B/jars-$s10/arcadedb-lib"/arcadedb-engine-*.jar > /dev/null 2>&1 || { echo "no engine jar for $arm" >&2; return 2; }
    ls "$B/jars-$s10/arcadedb-lib"/arcadedb-integration-*.jar > /dev/null 2>&1 || { echo "no integration jar for $arm" >&2; return 2; }
  done
  test -x "$JDK25/bin/java" || { echo "JDK 25 missing" >&2; return 2; }
  test -x "$JDK21/bin/java" || { echo "JDK 21 missing" >&2; return 2; }
}

# the Java compiler, started as a module main class, does not expand a lib/* wildcard: list the jars; bytecode level 21 so both JDKs run the same class
# (the probe uses only API that both arms have, so it is compiled once, against the control's jars)
compile_all() {
  local CP
  CP=$(ls "$LIB_pre"/*.jar | paste -sd:)
  mkdir -p "$W/cls"
  "$JDK25/bin/java" -m jdk.compiler/com.sun.tools.javac.Main -source 21 -target 21 -Xlint:-options -nowarn -cp "$CP" -d "$W/cls" "$HERE/Probe.java"
}

# jflags JDK_HOME LABEL XMX -> the array FL
FL=()
jflags() {
  local home=$1 label=$2 xmx=${3:-1g} mods
  FL=("-Xmx$xmx" "-Djava.io.tmpdir=$W/tmp" --enable-native-access=ALL-UNNAMED)
  mods=$("$home/bin/java" --list-modules)
  case "$mods" in *jdk.incubator.vector*) FL+=(--add-modules=jdk.incubator.vector) ;; esac
  case "$label" in jdk25) FL+=(-XX:+UseCompactObjectHeaders) ;; esac
  return 0
}

jhome_of() { if [ "$1" = 21 ]; then printf '%s' "$JDK21"; else printf '%s' "$JDK25"; fi; }
lib_of() { if [ "$1" = fix ]; then printf '%s' "$LIB_fix"; else printf '%s' "$LIB_pre"; fi; }

# one JVM of the probe: probe_jvm ARM JDK NAME OUTDIR EXTRA_ARGS... ; empty scratch and working directory each time (EXPORT and BACKUP write below the cwd)
probe_jvm() {
  local arm=$1 jdk=$2 name=$3 outdir=$4 home scratch rc=0
  shift 4
  home=$(jhome_of "$jdk"); jflags "$home" "jdk$jdk" 1g
  scratch="$W/s-$name"
  rm -rf "${scratch:?}"; mkdir -p "$scratch/cwd/exports" "$scratch/cwd/backups" "$scratch/db"
  ( cd "$scratch/cwd" && timeout 600 nice -n 19 taskset -c "$CPUS" "$home/bin/java" "${FL[@]}" "-Darcadedb.server.backupDirectory=$scratch/cwd/backups" -cp "$(lib_of "$arm")/*:$W/cls" Probe \
      --label "$name" --dir "$scratch/db" --out "$outdir/$name.cases" "$@" > "$outdir/$name.out" 2> "$outdir/$name.err" ) || rc=$?
  rm -rf "${scratch:?}"
  return "$rc"
}
