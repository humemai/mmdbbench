# Sourced by smoke2.sh and run2.sh (2026-11-12). Extension of the verification of ArcadeData/arcadedb#11367, see ADDENDUM-20261112.md.
# Sources common.sh (shas, jars, JDKs, need_libs, jflags; unchanged since run 1) and adds the compile and the JVM launch for ExportProbe.java.
# Needs HERE set by the caller. The scratch directory is the one of run 1 (W), the classes go to $W/cls2 so that $W/cls (Probe) stays as it was.
. "$HERE/common.sh"

compile_export() {
  local CP
  CP=$(ls "$LIB_pre"/*.jar | paste -sd:)
  mkdir -p "$W/cls2"
  "$JDK25/bin/java" -m jdk.compiler/com.sun.tools.javac.Main -source 21 -target 21 -Xlint:-options -nowarn -cp "$CP" -d "$W/cls2" "$HERE/ExportProbe.java"
}

# one JVM of the export probe: export_jvm ARM JDK NAME OUTDIR EXTRA_ARGS... ; empty scratch and working directory each time (the export writes below the cwd)
export_jvm() {
  local arm=$1 jdk=$2 name=$3 outdir=$4 home scratch rc=0
  shift 4
  home=$(jhome_of "$jdk"); jflags "$home" "jdk$jdk" 1g
  scratch="$W/e-$name"
  rm -rf "${scratch:?}"; mkdir -p "$scratch/cwd/exports" "$scratch/db"
  ( cd "$scratch/cwd" && timeout 600 nice -n 19 taskset -c "$CPUS" "$home/bin/java" "${FL[@]}" -cp "$(lib_of "$arm")/*:$W/cls2" ExportProbe \
      --label "$name" --dir "$scratch/db" --out "$outdir/$name.cases" "$@" > "$outdir/$name.out" 2> "$outdir/$name.err" ) || rc=$?
  rm -rf "${scratch:?}"
  return "$rc"
}
