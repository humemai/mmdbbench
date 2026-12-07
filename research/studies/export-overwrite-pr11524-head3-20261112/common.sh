# Sourced by run.sh, smoke.sh and jars_ci.sh (2026-11-12). Not run on its own. RE-VERIFICATION of ArcadeData/arcadedb PR 11524 (fixes #11523) at its third head (446b031c85), see README.md.
# Copy of repros/export-overwrite-pr11524-head2-20261112 (finished, untouched): same base, new head (set_head.sh), scratch dir W separate so its smoke.OK is not this study's.
# Needs HERE (the folder of the calling script) set by the caller.
B=$HOME/build-scratch
W=${W:-$B/export-overwrite-pr11524-head3}                  # scratch: databases, classes (regenerable); results go to the folder of the scripts
# The ONLY place the shas are written (besides PINS and README.md); set_head.sh edits HEAD10 and HEAD_FULL. Head history 2026-11-12: first read 340f8d4a24, then ced88da027 (lvca: a recognized option in a value position fails with Missing value, command-line parsing), read again at 05:44 KST before queueing.
HEAD10=446b031c85
BASE10=7008b6663e
HEAD_FULL=446b031c85848b4e7f997b2f0f8c8e5adb45186e   # the PR head (branch fix/11523-export-overwrite-false of ArcadeData/arcadedb)
BASE_FULL=7008b6663ea0e96ece481b4d6865f88876be10f8   # the base of the PR on main: the same tree without the PR, the control
LIB_head=$B/jars-$HEAD10/arcadedb-lib
LIB_base=$B/jars-$BASE10/arcadedb-lib
JDK25=/usr/lib/jvm/java-25-openjdk-amd64             # Ubuntu OpenJDK, the laptop default
JDK21=$B/adb-ddl/jdk21                               # Eclipse Temurin 21, extracted from the eclipse-temurin:21-jre image for ddl-floor-26111
UV=${UV:-~/.local/bin/uv}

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
  test -x "$JDK25/bin/java" || { echo "JDK 25 missing" >&2; return 2; }
  test -x "$JDK21/bin/java" || { echo "JDK 21 missing" >&2; return 2; }
}

# the Java compiler, started as a module main class, does not expand a lib/* wildcard: list the jars; bytecode level 21 so both JDKs run the same class
# (the probe uses only API that both arms have, so it is compiled once, against the base jars)
compile_all() {
  local CP
  CP=$(ls "$LIB_base"/*.jar | paste -sd:)
  mkdir -p "$W/cls"
  "$JDK25/bin/java" -m jdk.compiler/com.sun.tools.javac.Main -source 21 -target 21 -Xlint:-options -nowarn -cp "$CP" -d "$W/cls" "$HERE/ExportProbe.java"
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
lib_of() { if [ "$1" = head ]; then printf '%s' "$LIB_head"; else printf '%s' "$LIB_base"; fi; }

# one JVM of the probe: export_jvm ARM JDK NAME OUTDIR EXTRA_ARGS... ; empty scratch and working directory each time (the export writes below the cwd)
export_jvm() {
  local arm=$1 jdk=$2 name=$3 outdir=$4 home scratch rc=0
  shift 4
  home=$(jhome_of "$jdk"); jflags "$home" "jdk$jdk" 1g
  scratch="$W/s-$name"
  rm -rf "${scratch:?}"; mkdir -p "$scratch/cwd/exports" "$scratch/db"
  ( cd "$scratch/cwd" && timeout 900 nice -n 19 taskset -c "$CPUS" "$home/bin/java" "${FL[@]}" -cp "$(lib_of "$arm")/*:$W/cls" ExportProbe \
      --label "$name" --dir "$scratch/db" --out "$outdir/$name.cases" "$@" > "$outdir/$name.out" 2> "$outdir/$name.err" ) || rc=$?
  rm -rf "${scratch:?}"
  return "$rc"
}
