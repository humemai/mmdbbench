#!/usr/bin/env bash
# The vector read-your-writes race (ArcadeData/arcadedb-python#409) on the head of ArcadeData/arcadedb#12087 and on its merge base on main.
# The laptop's Worker runs `bash ./run_ab.sh` on one compare lane with OUT=<label>; output in night.log. Not a timed study.
#   smoke   build both engines, compile the programs, one short block per cell
#   main    PhaseSplit and PhaseWindow repros, then 10 interleaved blocks of 50 scenarios of Repro per build and JDK
# Resumes: a block whose totals file exists is skipped. Exit: 0 done, 2 usage or a changed kit, 4 build or identity failed, 5 not on a lane, 6 a run failed.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export PATH="$HOME/.local/bin:$PATH"
set -a
# shellcheck source=config.env
. "$HERE/config.env"
set +a
OUT="${OUT:-}"
case "$OUT" in
smoke) BLOCKS=1 SCEN=2 ;;
main) BLOCKS=10 SCEN=50 ;;
*)
    echo "OUT must be smoke or main (got '$OUT')" >&2
    exit 2
    ;;
esac
O="$HERE/$OUT"
mkdir -p "$O" "$WORK/dbwork"
sha256sum --quiet -c SHA256SUMS || {
    echo "the files differ from SHA256SUMS" >&2
    exit 2
}
allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
lane="${HUMEM_HOST_LANE:-}"
if [ "$(nproc)" != 2 ] || [[ "$lane" != compare[12] && "$lane" != timed ]]; then
    printf 'refused: Cpus_allowed_list=%s HUMEM_HOST_LANE=%s nproc=%s; this study needs the two cores of one compare lane\n' "$allowed" "$lane" "$(nproc)" | tee "$O/REFUSED.txt" >&2
    exit 5
fi
{
    printf 'started %s\nhost %s\nkernel %s\nlabel %s\nkit %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$(sha256sum SHA256SUMS | cut -d' ' -f1)"
    printf 'nproc %s Cpus_allowed_list %s lane %s nice %s\n' "$(nproc)" "$allowed" "$lane" "$(nice)"
    grep -E 'MemTotal|MemAvailable' /proc/meminfo
    printf 'head %s\nbase %s\n' "$HEAD_SHA" "$BASE_SHA"
    "$JDK21/bin/java" -version 2>&1 | head -n 3
    "$JDK25/bin/java" -version 2>&1 | head -n 3
} >>"$O/env.txt"

# 1. build the engine of both commits (once; reused while the jar's sha256 is the recorded one)
build() {
    local name=$1 sha=$2
    local src="$WORK/src-$name" jar="$WORK/jars/$name/engine.jar"
    [ "$(git -C "$src" rev-parse HEAD)" = "$sha" ] || {
        echo "$src is not at $sha" >&2
        return 4
    }
    [ -z "$(git -C "$src" status --porcelain --untracked-files=no)" ] || {
        echo "$src has local changes" >&2
        return 4
    }
    if [ -f "$jar" ] && [ -f "$jar.sha256" ] && [ "$(sha256sum "$jar" | cut -d' ' -f1)" = "$(cat "$jar.sha256")" ] && [ -s "$WORK/cp-$name.txt" ]; then
        echo "reusing $name engine jar $(cat "$jar.sha256")"
        return 0
    fi
    mkdir -p "$WORK/jars/$name"
    local try rc=1
    for try in 1 2 3; do
        echo "building $name ($sha), try $try, $(date -Is)"
        rc=0
        (cd "$src" && JAVA_HOME="$JDK21" MAVEN_OPTS="-Xmx2g" timeout 2400 ./mvnw -B -ntp -pl engine -am -Dmaven.test.skip=true \
            package dependency:build-classpath -Dmdep.includeScope=runtime -Dmdep.outputFile="$WORK/cp-$name.txt") >"$O/build-$name-$try.log" 2>&1 || rc=$?
        if [ "$rc" = 0 ]; then break; fi
        tail -n 30 "$O/build-$name-$try.log"
    done
    [ "$rc" = 0 ] || return 4
    local built
    built="$(ls "$src"/engine/target/arcadedb-engine-*-SNAPSHOT.jar)"
    cp "$built" "$jar"
    sha256sum "$jar" | cut -d' ' -f1 >"$jar.sha256"
    echo "built $name: $(cat "$jar.sha256") $(date -Is)"
}
build head "$HEAD_SHA" || exit 4
build base "$BASE_SHA" || exit 4

cp_of() { printf '%s:%s' "$WORK/jars/$1/engine.jar" "$(cat "$WORK/cp-$1.txt")"; }
for b in head base; do
    rm -rf "$WORK/classes-$b"
    mkdir -p "$WORK/classes-$b"
    "$JDK21/bin/javac" -nowarn -d "$WORK/classes-$b" -cp "$(cp_of "$b")" "$HERE/Repro.java" "$HERE/PhaseSplitRepro.java" "$HERE/PhaseWindowSearchRepro.java" || exit 4
    {
        echo "engine-$b $(cat "$WORK/jars/$b/engine.jar.sha256")"
        echo "classpath-$b $(tr ':' '\n' <"$WORK/cp-$b.txt" | sed 's!.*/!!' | sort | tr '\n' ' ')"
    } >>"$O/env.txt"
done

run_jvm() { # build jdk class args...
    local b=$1 jdk=$2 cls=$3
    shift 3
    local home flags=()
    if [ "$jdk" = 21 ]; then
        home=$JDK21
    else
        home=$JDK25
        flags+=(--sun-misc-unsafe-memory-access=allow)
    fi
    timeout 3600 "$home/bin/java" -Xmx"$HEAP" --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED "${flags[@]}" \
        -Djava.awt.headless=true -Dfile.encoding=UTF8 --add-opens=java.base/java.util.concurrent.atomic=ALL-UNNAMED \
        -Djava.util.logging.config.file="$HERE/log.properties" -cp "$(cp_of "$b"):$WORK/classes-$b" "$cls" "$@" </dev/null
}

fail=0
# 2. the two deterministic repros
for b in head base; do
    for jdk in 21 25; do
        for cls in PhaseSplitRepro PhaseWindowSearchRepro; do
            f="$O/det-$cls-$b-$jdk.out"
            [ -f "$f.ok" ] && continue
            rc=0
            run_jvm "$b" "$jdk" "$cls" "$WORK/dbwork" >"$f" 2>&1 || rc=$?
            echo "exit $rc" >>"$f"
            # PhaseSplitRepro exits 1 when a round missed: that is a finding, not a failed run
            if grep -q '^TOTALS ' "$f"; then
                touch "$f.ok"
            else
                echo "no TOTALS in $f (exit $rc)" >&2
                fail=1
            fi
        done
    done
done
# 3. the race, in interleaved blocks: the order of the cells rotates from block to block
cells=("head 21" "base 21" "head 25" "base 25")
for ((k = 1; k <= BLOCKS; k++)); do
    for ((i = 0; i < 4; i++)); do
        read -r b jdk <<<"${cells[$(((i + k - 1) % 4))]}"
        f="$O/race-$b-$jdk-b$k"
        [ -f "$f.totals" ] && continue
        echo "block $k $b JDK $jdk start $(date -Is) load $(cut -d' ' -f1-3 /proc/loadavg)" | tee -a "$O/blocks.log"
        rc=0
        run_jvm "$b" "$jdk" Repro "$SCEN" --dir "$WORK/dbwork" --totals "$f.totals" >"$f.out" 2>&1 || rc=$?
        echo "block $k $b JDK $jdk end rc=$rc $(date -Is)" | tee -a "$O/blocks.log"
        if [ "$rc" != 0 ] || [ ! -f "$f.totals" ] || grep -q 'HARNESS ERROR' "$f.out"; then
            fail=1
            rm -f "$f.totals"
        fi
    done
done
rm -rf -- "$WORK/dbwork"
uv run --no-project --python 3.12 python -I "$HERE/summarize.py" "$O" "$HEAD_SHA" "$BASE_SHA" "$BLOCKS" "$SCEN" >"$O/analysis.txt" || fail=1
cat "$O/analysis.txt"
printf 'finished %s fail %s\n' "$(date -Is)" "$fail" >>"$O/env.txt"
[ "$fail" = 0 ] || exit 6
exit 0
