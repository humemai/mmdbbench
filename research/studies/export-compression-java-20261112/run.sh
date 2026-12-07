#!/usr/bin/env bash
# REMOVE WHEN: the draft issue of this study (ISSUE-DRAFT.md) is posted or dropped and results/ is read.
# usage: run.sh MODE
#   smoke        compile, then one cell at N = 2,000 on JDK 25 and on JDK 21 (1 warm-up + 1 timed run per arm), MinimalRepro at 2,000 on both,
#                then report.py --check --smoke. Gates every cell line.
#   cell N JDK   one cell: N vertices on JDK 21 or 25, 1 warm-up + REPS (3) timed runs per arm, shell checks of every output file
#                (gzip -t, content sha256 against the plain file), MinimalRepro too when N = 20,000 (and --aux arm: 64 KiB deflater buffer).
# Engine: the release 26.11.1 jars of the arcadedb-jvm wheel (build a3a5d12457), embedded, no server, no Python. Every JVM runs under nice -n 19; the
# cpuset (cores 12-15) comes from the queue's quiet_build. Result files: results/nN-jdkJ.jsonl (+ .files.tsv, .shell-verify.txt), logs/nN-jdkJ.log.
# Nothing is posted anywhere. Scratch under ~/build-scratch/export-compression-java-20261112/ (disk, deleted per cell unless KEEP=1).
set -u
H=$(cd "$(dirname "$0")" && pwd)
W=$HOME/build-scratch/export-compression-java-20261112
JARS=$HOME/build-scratch/jars-a3a5d12457/arcadedb-lib
JDKBASE=$HOME/build-scratch/exact-scan-micro-20261106
BUILD=a3a5d12457
LABEL=${HOST_LABEL:-laptop-lpe-cores-12-15}

die() { echo "run.sh: $*" >&2; exit 3; }
jdkdir() { case $1 in 21 | 25) echo "$JDKBASE/jdk$1" ;; *) die "no such jdk $1" ;; esac; }

check_inputs() {
  local v d
  (cd "$H" && grep -v ' README.md$' SHA256SUMS | sha256sum -c --quiet -) || die "SHA256SUMS does not match"
  for v in 21 25; do d=$(jdkdir "$v"); [ -x "$d/bin/java" ] && [ -x "$d/bin/javac" ] || die "no JDK tree at $d"; done
  [ -f "$JARS/arcadedb-engine-26.11.1.jar" ] && [ -f "$JARS/arcadedb-integration-26.11.1.jar" ] || die "no engine jars in $JARS"
  grep -q 'commit: a3a5d124572608412aa187f9c4b290e071699473' "$JARS/../BUILD-INFO.txt" || die "the jars are not the a3a5d12457 pair"
  [ "$(df --output=avail -BG "$HOME/build-scratch" | tail -1 | tr -dc 0-9)" -ge 15 ] || die "less than 15 GB free on ~/build-scratch"
  mkdir -p "$W" "$H/results" "$H/logs"
}

compile() {
  local out=$W/classes
  case $out in "$HOME"/build-scratch/export-compression-java-20261112/classes) ;; *) die "bad class dir $out" ;; esac
  rm -rf "$out" && mkdir -p "$out" || die "cannot make $out"
  "$(jdkdir 21)/bin/javac" --release 21 -nowarn -Xlint:none -d "$out" -cp "$JARS/*" "$H/src/ExportCompressionRepro.java" "$H/src/MinimalRepro.java" || die "compile failed"
}

env_header() {
  local first jd
  jd=$(jdkdir "$1")
  first=$(awk '/^Cpus_allowed_list/{print $2}' /proc/self/status | sed 's/[-,].*//')
  echo "ENV date=$(date -u +%FT%TZ) label=$LABEL study=export-compression-java-20261112 jdk=$1"
  echo "ENV jdk_home=$jd $(grep -E '^(JAVA_VERSION|IMPLEMENTOR)=' "$jd/release" | tr '\n' ' ')"
  echo "ENV engine_jars=$JARS $(grep -E '^(commit|version):' "$JARS/../BUILD-INFO.txt" | tr '\n' ' ')"
  echo "ENV cpu_model=$(awk -F': ' -v c="$first" '/^processor/{p=($2==c)} p&&/^model name/{print $2; exit}' /proc/cpuinfo)"
  echo "ENV cpus_allowed=$(awk '/^Cpus_allowed_list/{print $2}' /proc/self/status) logical_cpus=$(grep -c '^processor' /proc/cpuinfo) nproc=$(nproc)"
  echo "ENV cpu_flags_of_cpu${first}=$(awk -F': ' -v c="$first" '/^processor/{p=($2==c)} p&&/^flags/{print $2; exit}' /proc/cpuinfo)"
  echo "ENV mem_total_kib=$(awk '/^MemTotal/{print $2}' /proc/meminfo) mem_available_kib=$(awk '/^MemAvailable/{print $2}' /proc/meminfo)"
  echo "ENV governor=$(cat /sys/devices/system/cpu/cpu"${first}"/cpufreq/scaling_governor 2> /dev/null || echo unknown) no_turbo=$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2> /dev/null || echo unknown)"
  echo "ENV os=$(uname -sr) arch=$(uname -m) load_before=$(cut -d' ' -f1-3 /proc/loadavg)"
}

# shell_verify OUT: gzip -t and the content sha256 of every output file against the plain file's sha256 (the Java run wrote OUT.files.tsv)
shell_verify() {
  local tsv=$1.files.tsv plain_sha arm fp kind sha t rc=0
  [ -f "$tsv" ] || { echo "FAIL no $tsv"; return 1; }
  plain_sha=$(awk -F'\t' '$1=="plain"{print $3}' "$tsv")
  [ -n "$plain_sha" ] || { echo "FAIL no plain line in $tsv"; return 1; }
  while IFS=$'\t' read -r arm fp kind; do
    [ "$arm" = plain ] && continue
    if [ "$kind" = gzip ]; then
      if gzip -t "$fp" 2> /dev/null; then t=ok; else t=FAIL; fi
      sha=$(gzip -dc "$fp" | sha256sum | cut -d' ' -f1)
    else
      t=ok
      sha=$(sha256sum "$fp" | cut -d' ' -f1)
    fi
    if [ "$t" = ok ] && [ "$sha" = "$plain_sha" ]; then
      echo "OK $arm ($kind): gzip -t passes and the content sha256 equals the plain file's"
    else
      echo "FAIL $arm ($kind): gzip_t=$t content_sha=$sha plain_sha=$plain_sha"
      rc=1
    fi
  done < "$tsv"
  return $rc
}

minimal() { # N JDK: the inline reproducer of the issue draft, on its own scratch directory
  local n=$1 jv=$2 d jd rc
  d=$W/min-n$n-jdk$jv
  jd=$(jdkdir "$jv")
  case $d in "$W"/min-n*) ;; *) die "bad dir $d" ;; esac
  rm -rf "$d" && mkdir -p "$d" || die "cannot make $d"
  nice -n 19 "$jd/bin/java" -Xms256m -Xmx2g -XX:+UseG1GC --enable-native-access=ALL-UNNAMED -cp "$W/classes:$JARS/*" MinimalRepro "$n" "$d" > "$H/results/minimal-n$n-jdk$jv.txt" 2>&1
  rc=$?
  echo "MinimalRepro n=$n jdk=$jv rc=$rc" >> "$H/logs/minimal-rc.log"
  rm -rf "$d"
  return $rc
}

cell() { # N JDK REPS
  local n=$1 jv=$2 reps=$3 jd work out log heap aux rc
  jd=$(jdkdir "$jv")
  work=$W/cell-n$n-jdk$jv
  out=$H/results/n$n-jdk$jv.jsonl
  log=$H/logs/n$n-jdk$jv.log
  [ -e "$out" ] && die "$out exists: a finished or partial cell is not overwritten (move it away to rerun)"
  case $work in "$W"/cell-n*) ;; *) die "bad work dir $work" ;; esac
  rm -rf "$work" && mkdir -p "$work" || die "cannot make $work"
  if [ -n "${HEAP:-}" ]; then heap=$HEAP; elif [ "$n" -ge 50000 ]; then heap=3g; else heap=2g; fi
  aux=""
  [ "$n" = 20000 ] && aux="--aux"
  env_header "$jv" > "$log"
  echo "ENV jvm_flags=-Xms512m -Xmx$heap -XX:+UseG1GC --enable-native-access=ALL-UNNAMED reps=$reps aux=${aux:-none}" >> "$log"
  # shellcheck disable=SC2086
  nice -n 19 "$jd/bin/java" -Xms512m -Xmx"$heap" -XX:+UseG1GC --enable-native-access=ALL-UNNAMED -cp "$W/classes:$JARS/*" ExportCompressionRepro \
    --n "$n" --work "$work" --out "$out" --reps "$reps" --expect-build "$BUILD" $aux >> "$log" 2>&1
  rc=$?
  echo "java rc=$rc" >> "$log"
  if [ $rc != 0 ]; then
    [ "${KEEP:-0}" = 1 ] || rm -rf "$work"
    die "cell n=$n jdk=$jv failed rc=$rc (see $log)"
  fi
  shell_verify "$out" > "${out%.jsonl}.shell-verify.txt"
  rc=$?
  cat "${out%.jsonl}.shell-verify.txt" >> "$log"
  [ "${KEEP:-0}" = 1 ] || rm -rf "$work"
  [ $rc = 0 ] || die "shell verification failed for n=$n jdk=$jv (see ${out%.jsonl}.shell-verify.txt)"
  return 0
}

smoke() {
  local jv
  check_inputs
  compile
  rm -f "$H"/results/n2000-jdk*.jsonl* "$H"/results/n2000-jdk*.shell-verify.txt "$H"/results/minimal-n2000-jdk*.txt "$H/logs/minimal-rc.log"
  for jv in 25 21; do
    cell 2000 "$jv" 1
    minimal 2000 "$jv" || die "MinimalRepro failed on jdk $jv (see results/minimal-n2000-jdk$jv.txt)"
  done
  uv run --no-project --python 3.12 python -I "$H/report.py" --check --smoke
}

case "${1:-}" in
  smoke) smoke ;;
  cell)
    n=${2:-}; jv=${3:-}
    [ -n "$n" ] && [ -n "$jv" ] || die "usage: run.sh cell N JDK"
    check_inputs
    compile
    cell "$n" "$jv" "${REPS:-3}"
    [ "$n" = 20000 ] && { minimal "$n" "$jv" || die "MinimalRepro failed on jdk $jv"; }
    echo "run.sh: cell n=$n jdk=$jv done"
    ;;
  *) die "usage: run.sh smoke | run.sh cell N JDK" ;;
esac
